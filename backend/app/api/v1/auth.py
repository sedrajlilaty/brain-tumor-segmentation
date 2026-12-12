from __future__ import annotations

from dataclasses import dataclass
from datetime import datetime
from secrets import compare_digest
from typing import TYPE_CHECKING, Literal
from urllib.parse import urlsplit
from uuid import UUID

from fastapi import APIRouter, Request, Response
from fastapi.responses import JSONResponse, RedirectResponse
from pydantic import BaseModel
from starlette.concurrency import run_in_threadpool

from ...auth.contracts import (
    Authorization, ProviderUnavailable, RejectedLogin, SessionStatus, StoreUnavailable,
    csrf_token, random_token, valid_token,
)
from ...auth.settings import AuthSettings, CALLBACK_PATH

if TYPE_CHECKING:
    from ...auth.oidc import OIDCProvider
    from ...auth.store import AuthStore


router = APIRouter(prefix="/auth", tags=["authentication"])
PRIVATE_HEADERS = {"Cache-Control": "no-store", "Referrer-Policy": "no-referrer"}


class AuthState(BaseModel):
    status: SessionStatus | Literal["unavailable", "invalid_response", "csrf_rejected", "invalid_request"]
    user_id: UUID | None = None
    expires_at: datetime | None = None
    csrf_token: str | None = None


AUTH_ERRORS = {
    400: {"model": AuthState, "description": "Invalid authentication request or response"},
    401: {"model": AuthState, "description": "No usable session"},
    403: {"model": AuthState, "description": "Account, binding, or CSRF check failed"},
    503: {"model": AuthState, "description": "Authentication unavailable"},
}


@dataclass(frozen=True)
class Services:
    settings: AuthSettings
    provider: OIDCProvider
    store: AuthStore

    def cookie(self, purpose: str) -> str:
        prefix = "__Host-" if self.settings.secure else "dev-"
        return prefix + "neurovision-" + purpose

    def set_cookie(self, response: Response, purpose: str, value: str, age: int) -> None:
        response.set_cookie(
            self.cookie(purpose), value, max_age=age, path="/", httponly=True,
            secure=self.settings.secure, samesite="lax",
        )


def state_response(status: str, code: int = 200, **details) -> JSONResponse:
    return JSONResponse(
        AuthState(status=status, **details).model_dump(mode="json", exclude_none=True),
        status_code=code, headers=PRIVATE_HEADERS,
    )


def services(request: Request) -> Services:
    provider = request.app.state.oidc_provider
    database = request.app.state.database
    if provider is None or database is None:
        raise StoreUnavailable()
    if not provider.settings.secure and (
        request.headers.getlist("host") != [urlsplit(provider.settings.origin).netloc]
        or request.client is None or request.client.host not in {"127.0.0.1", "::1"}
    ):
        raise StoreUnavailable()
    from ...auth.store import AuthStore

    return Services(provider.settings, provider, AuthStore(database, provider.settings))


class RedactCallbackQuery:
    """Keep the original callback query out of ASGI server access logs."""

    def __init__(self, app):
        self.app = app

    async def __call__(self, scope, receive, send):
        if scope["type"] == "http" and scope["path"].rstrip("/") == CALLBACK_PATH:
            original = scope
            scope = dict(scope)
            original["query_string"] = b""
            if scope["path"] != CALLBACK_PATH:
                await state_response("invalid_response", 400)(scope, receive, send)
                return
        await self.app(scope, receive, send)


@router.get("/login", status_code=303, response_class=RedirectResponse, responses={
    303: {"description": "Redirect to issuer"}, 400: AUTH_ERRORS[400], 503: AUTH_ERRORS[503],
})
async def login(request: Request):
    if request.scope["query_string"]:
        return state_response("invalid_request", 400)
    try:
        auth = services(request)
        flow = Authorization(*(random_token() for _ in range(4)))
        location = await auth.provider.authorize(flow.state, flow.nonce, flow.verifier)
        await run_in_threadpool(auth.store.begin, flow)
    except (ProviderUnavailable, StoreUnavailable):
        return state_response("unavailable", 503)
    response = RedirectResponse(location, 303, PRIVATE_HEADERS)
    auth.set_cookie(response, "login-" + flow.state, flow.browser, 300)
    return response


@router.get("/callback", status_code=303, response_class=RedirectResponse, responses={
    303: {"description": "Redirect to application root"},
    400: AUTH_ERRORS[400], 403: AUTH_ERRORS[403], 503: AUTH_ERRORS[503],
})
async def callback(request: Request):
    if len(request.scope["query_string"]) > 8192:
        return state_response("invalid_response", 400)
    query = request.query_params
    if any(len(query.getlist(key)) != 1 for key in query):
        return state_response("invalid_response", 400)
    state = query.get("state", "")
    if not valid_token(state):
        return state_response("invalid_response", 400)
    try:
        auth = services(request)
        login_cookie = "login-" + state
        transaction = await run_in_threadpool(
            auth.store.consume, state, request.cookies.get(auth.cookie(login_cookie), ""),
        )
    except StoreUnavailable:
        return state_response("unavailable", 503)
    if transaction is None:
        return state_response("invalid_response", 400)
    try:
        code = query.get("code", "")
        if (
            "error" in query or not 1 <= len(code) <= 4096
            or not code.isascii() or not code.isprintable()
            or query.get("iss", auth.settings.issuer) != auth.settings.issuer
            or any(key in query for key in ("access_token", "id_token", "token_type", "refresh_token"))
        ):
            raise RejectedLogin()
        identity = await auth.provider.exchange(code, *transaction)
        outcome, token = await run_in_threadpool(
            auth.store.issue, identity, request.cookies.get(auth.cookie("session")),
        )
    except RejectedLogin:
        response = state_response("invalid_response", 400)
    except (ProviderUnavailable, StoreUnavailable):
        response = state_response("unavailable", 503)
    else:
        if token is None:
            response = state_response(outcome.status, 403)
        else:
            response = RedirectResponse("/", 303, PRIVATE_HEADERS)
            auth.set_cookie(response, "session", token, auth.settings.lifetime_seconds)
    auth.set_cookie(response, login_cookie, "", 0)
    return response


@router.get("/session", response_model=AuthState, responses={code: AUTH_ERRORS[code] for code in (401, 403, 503)})
async def session(request: Request):
    try:
        auth = services(request)
        token = request.cookies.get(auth.cookie("session"))
        outcome = await run_in_threadpool(auth.store.resolve, token)
    except StoreUnavailable:
        return state_response("unavailable", 503)
    if outcome.status != "authenticated":
        return state_response(outcome.status, 403 if outcome.status == "disabled" else 401)
    return state_response(
        outcome.status, user_id=outcome.user_id, expires_at=outcome.expires_at, csrf_token=csrf_token(token),
    )


@router.post("/logout", response_model=AuthState, responses={code: AUTH_ERRORS[code] for code in (403, 503)})
async def logout(request: Request):
    try:
        auth = services(request)
        token = request.cookies.get(auth.cookie("session"))
        csrf = request.headers.getlist("x-csrf-token")
        if (
            request.headers.getlist("origin") != [auth.settings.origin]
            or not valid_token(token) or len(csrf) != 1 or len(csrf[0]) != 64
            or not csrf[0].isascii() or not compare_digest(csrf[0], csrf_token(token))
        ):
            return state_response("csrf_rejected", 403)
        await run_in_threadpool(auth.store.resolve, token, revoke=True)
    except StoreUnavailable:
        return state_response("unavailable", 503)
    response = state_response("unauthenticated")
    auth.set_cookie(response, "session", "", 0)
    return response
