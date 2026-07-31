"""04_API_SPEC의 error code에 대응하는 예외."""

from fastapi import HTTPException, status


class AppError(HTTPException):
    """code를 포함한 애플리케이션 예외.

    미들웨어가 {"error": {"code", "message"}, "request_id"} 형태로 직렬화한다.
    """

    def __init__(self, status_code: int, code: str, message: str, details: list | None = None):
        super().__init__(status_code=status_code, detail=message)
        self.code = code
        self.message = message
        self.details = details or []


def not_found(resource: str = "Resource") -> AppError:
    return AppError(status.HTTP_404_NOT_FOUND, "NOT_FOUND", f"{resource} not found.")


def forbidden(message: str = "You do not have access to this resource.") -> AppError:
    return AppError(status.HTTP_403_FORBIDDEN, "FORBIDDEN", message)


def conflict(code: str, message: str) -> AppError:
    return AppError(status.HTTP_409_CONFLICT, code, message)


def unprocessable(code: str, message: str) -> AppError:
    return AppError(status.HTTP_422_UNPROCESSABLE_CONTENT, code, message)


def bad_request(code: str, message: str) -> AppError:
    return AppError(status.HTTP_400_BAD_REQUEST, code, message)


def payload_too_large(message: str) -> AppError:
    return AppError(status.HTTP_413_CONTENT_TOO_LARGE, "FILE_TOO_LARGE", message)


def service_unavailable(code: str, message: str) -> AppError:
    return AppError(status.HTTP_503_SERVICE_UNAVAILABLE, code, message)
