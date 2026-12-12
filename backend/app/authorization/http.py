"""Reusable FastAPI translation without exposing project existence."""

from fastapi import HTTPException

from .errors import AuthorizationDenied, AuthorizationUnavailable, HiddenResource, Unauthenticated


def as_http_exception(error: Exception) -> HTTPException:
    if isinstance(error, Unauthenticated):
        return HTTPException(401, "Authentication required")
    if isinstance(error, HiddenResource):
        return HTTPException(404, "Resource not found")
    if isinstance(error, AuthorizationUnavailable):
        return HTTPException(503, "Authorization unavailable")
    if isinstance(error, AuthorizationDenied):
        return HTTPException(403, "Action not permitted")
    return HTTPException(500, "Internal server error")
