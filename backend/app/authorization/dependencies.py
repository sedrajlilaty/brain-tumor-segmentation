"""FastAPI principal dependency backed only by the verified application session."""

from fastapi import Request
from starlette.concurrency import run_in_threadpool

from ..api.v1.auth import services
from ..auth.contracts import StoreUnavailable
from .contracts import Principal
from .errors import AuthorizationUnavailable, Unauthenticated


async def authenticated_principal(request: Request) -> Principal:
    try:
        auth = services(request)
        token = request.cookies.get(auth.cookie("session"))
        resolution = await run_in_threadpool(auth.store.resolve, token)
    except StoreUnavailable:
        raise AuthorizationUnavailable() from None
    if resolution.status != "authenticated" or resolution.user_id is None:
        raise Unauthenticated()
    return Principal(resolution.user_id)
