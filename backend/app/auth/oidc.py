"""OIDC protocol boundary. Only verified issuer and subject leave this module."""

import asyncio
from dataclasses import dataclass
import json
from time import monotonic, time
from urllib.parse import urlsplit

from authlib.integrations.httpx_client import AsyncOAuth2Client
from authlib.oidc.core import CodeIDToken
import httpx
from joserfc import jwt
from joserfc.errors import JoseError
from joserfc.jwk import KeySet

from .contracts import ProviderUnavailable, RejectedLogin, VerifiedIdentity
from .settings import AuthSettings


@dataclass(frozen=True)
class Metadata:
    authorization: str
    token: str
    jwks: str


class OIDCProvider:
    def __init__(self, settings: AuthSettings, *, transport: httpx.AsyncBaseTransport | None = None):
        self.settings = settings
        self.transport = transport
        self.lock = asyncio.Lock()
        self.metadata: Metadata | None = None
        self.metadata_until = 0.0
        self.keys: KeySet | None = None
        self.keys_uri: str | None = None
        self.keys_until = 0.0
        self.retry_after = 0.0

    def _client_options(self) -> dict:
        return dict(
            timeout=4.0, follow_redirects=False, trust_env=False, transport=self.transport,
            headers={"Accept-Encoding": "identity"},
        )

    def _oauth(self) -> AsyncOAuth2Client:
        return AsyncOAuth2Client(
            self.settings.client_id, self.settings.client_secret.get_secret_value(),
            token_endpoint_auth_method="client_secret_basic",
            scope="openid", redirect_uri=self.settings.callback,
            code_challenge_method="S256", **self._client_options(),
        )

    @staticmethod
    async def _read_json(response: httpx.Response) -> dict:
        if response.headers.get("content-encoding", "identity").lower() != "identity":
            raise ProviderUnavailable()
        payload = bytearray()
        async for chunk in response.aiter_bytes():
            if len(payload) + len(chunk) > 65536:
                raise ProviderUnavailable()
            payload.extend(chunk)
        try:
            value = json.loads(payload)
        except (ValueError, RecursionError):
            raise ProviderUnavailable() from None
        if not isinstance(value, dict):
            raise ProviderUnavailable()
        return value

    async def _get_json(self, url: str) -> dict:
        try:
            async with httpx.AsyncClient(**self._client_options()) as client:
                async with client.stream("GET", url) as response:
                    response.raise_for_status()
                    return await self._read_json(response)
        except (httpx.HTTPError, ValueError, RecursionError):
            raise ProviderUnavailable() from None

    def _trusted_endpoint(self, endpoint: str) -> str:
        if not isinstance(endpoint, str) or any(
            ord(char) <= 32 or ord(char) >= 127 or char in "\\?#" for char in endpoint
        ):
            raise ProviderUnavailable()
        parsed = urlsplit(endpoint)
        issuer = urlsplit(self.settings.issuer)
        if parsed.scheme != "https" or parsed.netloc != issuer.netloc or not parsed.path:
            raise ProviderUnavailable()
        return endpoint

    async def _discovery(self) -> Metadata:
        async with self.lock:
            if self.metadata is not None and monotonic() < self.metadata_until:
                return self.metadata
            data = await self._get_json(self.settings.issuer.rstrip("/") + "/.well-known/openid-configuration")
            try:
                if data["issuer"] != self.settings.issuer:
                    raise ProviderUnavailable()
                self.metadata = Metadata(*(
                    self._trusted_endpoint(data[key])
                    for key in ("authorization_endpoint", "token_endpoint", "jwks_uri")
                ))
            except (KeyError, ValueError):
                raise ProviderUnavailable() from None
            self.metadata_until = monotonic() + 300
            return self.metadata

    async def authorize(self, state: str, nonce: str, verifier: str) -> str:
        try:
            async with asyncio.timeout(8):
                metadata = await self._discovery()
                async with self._oauth() as client:
                    url, _ = client.create_authorization_url(
                        metadata.authorization, state=state, nonce=nonce, code_verifier=verifier,
                    )
                return url
        except TimeoutError:
            raise ProviderUnavailable() from None

    async def _jwks(self, uri: str, rejected: KeySet | None = None) -> KeySet:
        async with self.lock:
            now = monotonic()
            if self.keys_uri != uri:
                self.keys = None
                self.keys_uri = uri
                self.retry_after = 0
            current = self.keys
            fresh = current is not None and now < self.keys_until
            if fresh and (rejected is None or rejected is not current):
                return current
            if now < self.retry_after:
                if fresh:
                    return current
                raise ProviderUnavailable()
            self.retry_after = now + 15
            data = await self._get_json(uri)
            try:
                self.keys = KeySet.import_key_set(data)
            except (JoseError, ValueError, TypeError, KeyError, AttributeError):
                raise ProviderUnavailable() from None
            self.keys_until = monotonic() + 300
            # Allow the first subsequent rotation to refresh immediately.
            if rejected is None:
                self.retry_after = 0
            return self.keys

    async def exchange(self, code: str, nonce: str, verifier: str) -> VerifiedIdentity:
        try:
            async with asyncio.timeout(12):
                metadata = await self._discovery()
                async with self._oauth() as client:
                    async with client.stream(
                        "POST", metadata.token, auth=client.client_auth("client_secret_basic"),
                        data={"grant_type": "authorization_code", "code": code,
                              "redirect_uri": self.settings.callback, "code_verifier": verifier},
                    ) as response:
                        if response.status_code in {400, 401, 403}:
                            error = await self._read_json(response)
                            if error.get("error") in ("server_error", "temporarily_unavailable"):
                                raise ProviderUnavailable()
                            raise RejectedLogin()
                        response.raise_for_status()
                        token = await self._read_json(response)
                if "error" in token:
                    raise ProviderUnavailable()
                return await self._identity(metadata.jwks, token, nonce)
        except (TimeoutError, httpx.TransportError, httpx.HTTPStatusError):
            raise ProviderUnavailable() from None
        except (ValueError, TypeError, AttributeError, RecursionError):
            raise RejectedLogin() from None

    async def _identity(self, jwks_uri: str, token: dict, nonce: str) -> VerifiedIdentity:
        encoded = token.get("id_token")
        access = token.get("access_token")
        token_type = token.get("token_type")
        if (
            not isinstance(encoded, str) or not 1 <= len(encoded) <= 16384
            or not isinstance(access, str) or not access.isascii() or not access
            or not isinstance(token_type, str) or token_type.lower() != "bearer"
        ):
            raise RejectedLogin()
        keys = await self._jwks(jwks_uri)
        try:
            compact = jwt.decode(encoded, keys, algorithms=["RS256"])
        except JoseError as error:
            if error.error not in {"invalid_key_id", "missing_key", "bad_signature"}:
                raise RejectedLogin() from None
            try:
                compact = jwt.decode(encoded, await self._jwks(jwks_uri, keys), algorithms=["RS256"])
            except JoseError:
                raise RejectedLogin() from None
        claims = compact.claims
        subject = claims.get("sub")
        audience = claims.get("aud")
        audiences = [audience] if isinstance(audience, str) else audience
        now = int(time())
        if (
            compact.header.get("typ", "JWT") != "JWT"
            or any(name in compact.header for name in ("jku", "jwk", "x5u", "x5c"))
            or claims.get("typ", "ID") != "ID"
            or claims.get("iss") != self.settings.issuer
            or not isinstance(subject, str) or not 1 <= len(subject) <= 255
            or not subject.isascii() or not subject.isprintable()
            or not isinstance(audiences, list) or not audiences
            or any(aud != self.settings.client_id for aud in audiences)
            or len(audiences) != 1
            or ("azp" in claims and claims["azp"] != self.settings.client_id)
            or any(type(claims.get(name)) is not int for name in ("exp", "iat"))
            or any(name in claims and type(claims[name]) is not int for name in ("nbf", "auth_time"))
            or claims["iat"] > now + 30 or claims["iat"] < now - 330
            or claims["exp"] <= claims["iat"]
            or claims.get("auth_time", claims["iat"]) > claims["iat"] + 30
            or ("at_hash" in claims and not isinstance(claims["at_hash"], str))
        ):
            raise RejectedLogin()
        try:
            CodeIDToken(
                claims, compact.header,
                params={"client_id": self.settings.client_id, "nonce": nonce, "access_token": access},
            ).validate(now=now, leeway=30)
        except JoseError:
            raise RejectedLogin() from None
        return VerifiedIdentity(self.settings.issuer, subject)
