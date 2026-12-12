"""Non-disclosing authorization failures."""


class AuthorizationError(RuntimeError):
    pass


class Unauthenticated(AuthorizationError):
    pass


class AuthorizationDenied(AuthorizationError):
    pass


class HiddenResource(AuthorizationError):
    pass


class AuthorizationUnavailable(AuthorizationError):
    pass


class LastOwnerViolation(AuthorizationDenied):
    pass


class InvalidTransition(AuthorizationDenied):
    pass
