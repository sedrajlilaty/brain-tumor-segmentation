import asyncio
from base64 import urlsafe_b64encode
from dataclasses import dataclass, field
from hashlib import sha256
from time import time
from urllib.parse import parse_qs, urlsplit

from fastapi.testclient import TestClient
import httpx
from joserfc import jwt
from joserfc.jwk import OctKey, RSAKey
from pydantic import ValidationError
import pytest

from backend.app.api.v1.auth import RedactCallbackQuery
from backend.app.auth.contracts import ProviderUnavailable, RejectedLogin, VerifiedIdentity, random_token
from backend.app.auth.oidc import OIDCProvider
from backend.app.auth.settings import AuthSettings
from backend.app.core.settings import Settings
from backend.app.main import create_app


ISSUER = "https://issuer.example.invalid/"


def auth_settings(**overrides):
    return AuthSettings(**{
        "issuer": ISSUER, "client_id": "test-client", "client_secret": "synthetic-only",
        "origin": "https://app.example.invalid", **overrides,
    })


@pytest.fixture(scope="module")
def signing_keys():
    return [RSAKey.generate_key(2048, parameters={"kid": kid}) for kid in ("initial", "rotated", "forged")]


@dataclass
class Issuer:
    keys: list
    published_index: int = 0
    signing_index: int = 0
    jwks_calls: int = 0
    fail_jwks: bool = False
    fail_token: bool = False
    changes: dict = field(default_factory=dict)
    header_changes: dict = field(default_factory=dict)
    token_changes: dict = field(default_factory=dict)
    authorization: dict = field(default_factory=dict)
    metadata_changes: dict = field(default_factory=dict)
    callback_tokens: list = field(default_factory=list)
    omitted_claim: str = ""
    token_response: httpx.Response | None = None

    def capture(self, authorization_url):
        self.authorization = {k: v[0] for k, v in parse_qs(urlsplit(authorization_url).query).items()}

    def handle(self, request):
        if request.url.path == "/.well-known/openid-configuration":
            return httpx.Response(200, json={
                "issuer": ISSUER, "authorization_endpoint": ISSUER + "authorize",
                "token_endpoint": ISSUER + "token", "jwks_uri": ISSUER + "keys",
                **self.metadata_changes,
            })
        if request.url.path == "/keys":
            self.jwks_calls += 1
            if self.fail_jwks:
                return httpx.Response(503)
            return httpx.Response(200, json={"keys": [self.keys[self.published_index].as_dict(private=False)]})
        assert request.url.path == "/token"
        if self.fail_token:
            raise httpx.ReadTimeout("synthetic timeout")
        if self.token_response is not None:
            return self.token_response
        body = {k: v[0] for k, v in parse_qs(request.content.decode()).items()}
        assert request.headers["authorization"].startswith("Basic ")
        assert body["grant_type"] == "authorization_code"
        assert body["redirect_uri"] == self.authorization["redirect_uri"]
        challenge = urlsafe_b64encode(sha256(body["code_verifier"].encode()).digest()).decode().rstrip("=")
        if challenge != self.authorization["code_challenge"] or body["code"] != "synthetic-code":
            return httpx.Response(400, json={"error": "invalid_grant"})
        now = int(time())
        claims = {
            "iss": ISSUER, "sub": "synthetic-subject", "aud": "test-client",
            "nonce": self.authorization["nonce"], "exp": now + 300, "iat": now,
            "email": "same@example.invalid", **self.changes,
        }
        claims.pop(self.omitted_claim, None)
        key = self.keys[self.signing_index]
        header = {"alg": "RS256", "kid": key.kid, **self.header_changes}
        if header["alg"] == "HS256":
            key = OctKey.generate_key(256)
        signed = jwt.encode(header, claims, key)
        token = {
            "access_token": "private-access", "token_type": "Bearer", "id_token": signed,
            "refresh_token": "private-refresh", **self.token_changes,
        }
        self.callback_tokens.append(token)
        return httpx.Response(200, json=token)

    def provider(self, settings=None):
        return OIDCProvider(settings or auth_settings(), transport=httpx.MockTransport(self.handle))


def test_protocol(signing_keys):
    async def run():
        issuer = Issuer(signing_keys)
        provider = issuer.provider()
        state, nonce, verifier = (random_token() for _ in range(3))
        issuer.capture(await provider.authorize(state, nonce, verifier))
        assert issuer.authorization["state"] == state
        assert issuer.authorization["code_challenge_method"] == "S256"
        assert issuer.authorization["response_type"] == "code"
        assert issuer.authorization["scope"] == "openid"
        assert issuer.authorization["redirect_uri"] == auth_settings().callback
        assert verifier not in issuer.authorization.values()
        assert await provider.exchange("synthetic-code", nonce, verifier) == VerifiedIdentity(ISSUER, "synthetic-subject")
        with pytest.raises(RejectedLogin):
            await provider.exchange("synthetic-code", nonce, random_token())
        assert issuer.jwks_calls == 1
        issuer.published_index = issuer.signing_index = 1
        assert await provider.exchange("synthetic-code", nonce, verifier) == VerifiedIdentity(ISSUER, "synthetic-subject")
        assert issuer.jwks_calls == 2

    asyncio.run(run())


@pytest.mark.parametrize("case", [
    "nonce", "issuer", "audience", "multi_audience", "azp", "expired", "future_iat",
    "future_nbf", "signature", "algorithm", "malformed", "purpose", "token_type",
    "jwks_failure", "timeout", "malicious_metadata",
])
def test_protocol_failures(signing_keys, case):
    async def run():
        issuer = Issuer(signing_keys)
        provider = issuer.provider()
        state, nonce, verifier = (random_token() for _ in range(3))
        if case == "malicious_metadata":
            issuer.metadata_changes["jwks_uri"] = "https://untrusted.example.invalid/keys"
            with pytest.raises(ProviderUnavailable):
                await provider.authorize(state, nonce, verifier)
            assert issuer.jwks_calls == 0
            return
        issuer.capture(await provider.authorize(state, nonce, verifier))
        now = int(time())
        claim_cases = {
            "nonce": {"nonce": random_token()}, "issuer": {"iss": "https://wrong.example.invalid/"},
            "audience": {"aud": "other-client"}, "multi_audience": {"aud": ["test-client", "other"]},
            "azp": {"azp": "other-client"}, "expired": {"exp": now - 60, "iat": now - 150},
            "future_iat": {"iat": now + 90}, "future_nbf": {"nbf": now + 90}, "purpose": {"typ": "Bearer"},
        }
        issuer.changes.update(claim_cases.get(case, {}))
        if case == "signature":
            issuer.signing_index = 2
            issuer.header_changes["kid"] = signing_keys[0].kid
        if case == "algorithm":
            issuer.header_changes["alg"] = "HS256"
        if case == "malformed":
            issuer.token_changes["id_token"] = "jwt.invalid"
        if case == "token_type":
            issuer.token_changes["token_type"] = "DPoP"
        if case == "jwks_failure":
            await provider.exchange("synthetic-code", nonce, verifier)
            issuer.signing_index = 1
            issuer.fail_jwks = True
        if case == "timeout":
            issuer.fail_token = True
        expected = ProviderUnavailable if case in {"jwks_failure", "timeout"} else RejectedLogin
        with pytest.raises(expected):
            await provider.exchange("synthetic-code", nonce, verifier)

    asyncio.run(run())


def test_auth_disabled_and_unsafe_redirects():
    with TestClient(create_app(Settings(environment="test"))) as client:
        assert client.get("/api/v1/auth/session").json() == {"status": "unavailable"}
        assert client.get("/api/v1/auth/session", headers={"x-user-id": "admin"}).status_code == 503
        for target in ("https://attacker.invalid", "//attacker.invalid", "/%5C/attacker.invalid"):
            response = client.get("/api/v1/auth/login", params={"next": target})
            assert response.status_code == 400
            assert "location" not in response.headers
        assert client.get("/api/v1/auth/logout").status_code == 405


@pytest.mark.parametrize("claim", ["iss", "sub", "aud", "exp", "iat", "nonce"])
def test_missing_id_token_claim(signing_keys, claim):
    async def run():
        issuer = Issuer(signing_keys, omitted_claim=claim)
        provider = issuer.provider()
        state, nonce, verifier = (random_token() for _ in range(3))
        issuer.capture(await provider.authorize(state, nonce, verifier))
        with pytest.raises(RejectedLogin):
            await provider.exchange("synthetic-code", nonce, verifier)

    asyncio.run(run())


def test_token_response_stream_is_bounded(signing_keys):
    class OversizedStream(httpx.AsyncByteStream):
        async def __aiter__(self):
            yield b" " * 65536
            yield b" "
            pytest.fail("Provider stream was read beyond the response limit")

    async def run():
        issuer = Issuer(signing_keys, token_response=httpx.Response(200, stream=OversizedStream()))
        provider = issuer.provider()
        with pytest.raises(ProviderUnavailable):
            await provider.exchange("synthetic-code", random_token(), random_token())
        assert issuer.jwks_calls == 0

    asyncio.run(run())


def test_concurrent_jwks_misses_share_refresh(signing_keys):
    async def run():
        issuer = Issuer(signing_keys)
        provider = issuer.provider()
        state, nonce, verifier = (random_token() for _ in range(3))
        issuer.capture(await provider.authorize(state, nonce, verifier))
        await provider.exchange("synthetic-code", nonce, verifier)
        issuer.signing_index = 2
        results = await asyncio.gather(
            *(provider.exchange("synthetic-code", nonce, verifier) for _ in range(8)),
            return_exceptions=True,
        )
        assert all(isinstance(result, RejectedLogin) for result in results)
        assert issuer.jwks_calls == 2

    asyncio.run(run())


def test_local_http_requires_explicit_development_configuration(monkeypatch):
    with pytest.raises(ValidationError):
        auth_settings(origin="http://127.0.0.1:8000")
    with pytest.raises(ValidationError):
        auth_settings(origin="http://attacker.invalid", allow_local_http=True)
    configuration = auth_settings(origin="http://127.0.0.1:8000", allow_local_http=True)
    with pytest.raises(ValueError), TestClient(create_app(Settings(environment="production"), auth_settings=configuration)):
        pass
    monkeypatch.setenv("NEUROVISION_AUTH_ENABLED", "1")
    with pytest.raises(ValueError), TestClient(create_app(Settings(environment="production"))):
        pass


def test_callback_query_is_removed_from_server_scope():
    scope = {
        "type": "http", "path": "/api/v1/auth/callback",
        "query_string": b"code=synthetic-code&state=synthetic-state",
    }

    async def route(private_scope, receive, send):
        assert private_scope["query_string"] == b"code=synthetic-code&state=synthetic-state"
        assert scope["query_string"] == b""

    asyncio.run(RedactCallbackQuery(route)(scope, None, None))
