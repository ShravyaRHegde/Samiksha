"""Typed error hierarchy and consistent API error response formatting."""

from typing import Any, Dict, Optional


class SamikshaError(Exception):
    """Base application error."""

    code: str = "SAMIKSHA_ERROR"
    status_code: int = 500

    def __init__(
        self,
        message: str,
        *,
        code: Optional[str] = None,
        status_code: Optional[int] = None,
        detail: Optional[Dict[str, Any]] = None,
    ) -> None:
        super().__init__(message)
        self.message = message
        if code is not None:
            self.code = code
        if status_code is not None:
            self.status_code = status_code
        self.detail = detail or {}

    def to_dict(self) -> Dict[str, Any]:
        return {
            "error": {
                "code": self.code,
                "message": self.message,
                "detail": self.detail,
            }
        }


class NotFoundError(SamikshaError):
    code = "NOT_FOUND"
    status_code = 404


class InputValidationError(SamikshaError):
    code = "VALIDATION_ERROR"
    status_code = 422


class ProviderError(SamikshaError):
    code = "PROVIDER_ERROR"
    status_code = 502


class ModelUnavailableError(SamikshaError):
    code = "MODEL_UNAVAILABLE"
    status_code = 503


class ExecutionTimeoutError(SamikshaError):
    code = "TIMEOUT"
    status_code = 504


class ResourceLimitError(SamikshaError):
    code = "RESOURCE_LIMIT"
    status_code = 429


class VerificationFailureError(SamikshaError):
    code = "VERIFICATION_ERROR"
    status_code = 500
