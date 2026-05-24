"""Domain-level errors for Operations Core (mapped to HTTP in route handlers).

TODO: replace FastAPI coupling with a global exception handler + problem+json.
"""


class OperationsError(Exception):
    """Raised by service layer when a use-case cannot complete."""

    def __init__(self, *, status_code: int, code: str, message: str | None = None) -> None:
        self.status_code = status_code
        self.code = code
        self.message = message
        detail: dict = {"error": code}
        if message:
            detail["message"] = message
        self.detail = detail
        super().__init__(code)
