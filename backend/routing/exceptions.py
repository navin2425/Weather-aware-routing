from __future__ import annotations

from typing import Any
from rest_framework import status
from rest_framework.response import Response
from rest_framework.views import exception_handler


class AppAPIError(Exception):
    """Structured domain exception converted to a safe JSON error payload."""

    def __init__(
        self,
        code: str,
        message: str,
        status_code: int = status.HTTP_400_BAD_REQUEST,
    ) -> None:
        super().__init__(message)
        self.code = code
        self.message = message
        self.status_code = status_code


def _extract_validation_message(detail: Any) -> str:
    if isinstance(detail, dict):
        parts: list[str] = []
        for field, err in detail.items():
            msg = _extract_validation_message(err)
            if field == "non_field_errors":
                parts.append(msg)
            else:
                parts.append(f"{field}: {msg}")
        return "; ".join(parts)
    if isinstance(detail, list):
        return "; ".join(_extract_validation_message(item) for item in detail)
    return str(detail)


def custom_exception_handler(exc: Exception, context: dict[str, Any]) -> Response:
    if isinstance(exc, AppAPIError):
        return Response(
            {"error": {"code": exc.code, "message": exc.message}},
            status=exc.status_code,
        )

    response = exception_handler(exc, context)
    if response is not None:
        message = _extract_validation_message(response.data)
        code = "VALIDATION_ERROR" if response.status_code == 400 else "API_ERROR"
        return Response(
            {"error": {"code": code, "message": message}},
            status=response.status_code,
        )

    # Never expose internal stack traces to API callers
    return Response(
        {
            "error": {
                "code": "INTERNAL_SERVER_ERROR",
                "message": "An unexpected server error occurred while analyzing routes.",
            }
        },
        status=status.HTTP_500_INTERNAL_SERVER_ERROR,
    )
