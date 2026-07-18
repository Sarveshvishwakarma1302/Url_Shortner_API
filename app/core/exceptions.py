"""Custom exception hierarchy.

Original MERN equivalent:
    - BACKEND/src/utils/errorHandler.js

Direct, name-for-name port of the original AppError hierarchy. Each
exception knows its own HTTP status code, exactly like the original.
These are raised from the service layer and translated into JSON
responses by a global FastAPI exception handler (registered in
main.py, Step 14) — the FastAPI equivalent of Express's
`app.use(errorHandler)`.
"""


class AppError(Exception):
    """Base application exception. Original: `AppError extends Error`."""

    def __init__(self, message: str, status_code: int = 500, is_operational: bool = True) -> None:
        super().__init__(message)
        self.message = message
        self.status_code = status_code
        self.is_operational = is_operational


class NotFoundError(AppError):
    def __init__(self, message: str = "Resource not found") -> None:
        super().__init__(message, status_code=404)


class ConflictError(AppError):
    def __init__(self, message: str = "Conflict occurred") -> None:
        super().__init__(message, status_code=409)


class BadRequestError(AppError):
    def __init__(self, message: str = "Bad request") -> None:
        super().__init__(message, status_code=400)


class UnauthorizedError(AppError):
    def __init__(self, message: str = "Unauthorized") -> None:
        super().__init__(message, status_code=401)


class ForbiddenError(AppError):
    """New: not present in the original app (which had no roles/permissions
    concept beyond "logged in or not"). Reserved for future role-based
    access checks (see UserRole in models/user.py).
    """

    def __init__(self, message: str = "Forbidden") -> None:
        super().__init__(message, status_code=403)
