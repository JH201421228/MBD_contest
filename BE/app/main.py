import uuid
from contextlib import asynccontextmanager

from fastapi import Depends, FastAPI, Request
from fastapi.exceptions import RequestValidationError
from fastapi.middleware.cors import CORSMiddleware
from fastapi.responses import JSONResponse
from sqlalchemy import text
from sqlalchemy.orm import Session
from starlette.exceptions import HTTPException as StarletteHTTPException

from app.api.v1 import api_router
from app.core.config import CORS_ORIGIN_REGEX, CORS_ORIGINS
from app.core.deps import get_db
from app.core.errors import AppError
from app.core.logging import get_logger, setup_logging

# 로깅 설정
setup_logging(
    log_level="INFO",
    log_to_console=True,
    log_to_file=True,
)

logger = get_logger(__name__)

# Firebase Admin SDK 초기화 (import 시 자동 실행)
import app.core.firebase  # noqa: F401,E402


@asynccontextmanager
async def lifespan(app: FastAPI):
    logger.info("EchoMI Assist API server started")
    yield
    logger.info("EchoMI Assist API server shutting down")


app = FastAPI(
    title="EchoMI Assist API",
    description=(
        "A4C 심장초음파 분석 연구용 프로토타입 API. "
        "임상 진단 또는 치료 결정에 사용할 수 없습니다."
    ),
    version="0.1.0",
    lifespan=lifespan,
)

# CORS 설정
app.add_middleware(
    CORSMiddleware,
    allow_origins=CORS_ORIGINS,
    allow_origin_regex=CORS_ORIGIN_REGEX,
    allow_credentials=True,
    allow_methods=["*"],
    allow_headers=["*"],
)

# API 라우터 등록
app.include_router(api_router)


@app.middleware("http")
async def log_requests(request: Request, call_next):
    request_id = request.headers.get("X-Request-ID") or f"req_{uuid.uuid4().hex[:16]}"
    request.state.request_id = request_id

    logger.info("Request: %s %s [%s]", request.method, request.url.path, request_id)
    response = await call_next(request)
    response.headers["X-Request-ID"] = request_id
    logger.info(
        "Response: %s %s - Status: %s [%s]",
        request.method,
        request.url.path,
        response.status_code,
        request_id,
    )
    return response


def _error_body(request: Request, code: str, message: str, details: list | None = None) -> dict:
    return {
        "error": {"code": code, "message": message, "details": details or []},
        "request_id": getattr(request.state, "request_id", ""),
    }


@app.exception_handler(AppError)
async def app_error_handler(request: Request, exc: AppError):
    return JSONResponse(
        status_code=exc.status_code,
        content=_error_body(request, exc.code, exc.message, exc.details),
    )


@app.exception_handler(StarletteHTTPException)
async def http_exception_handler(request: Request, exc: StarletteHTTPException):
    code = {
        401: "UNAUTHORIZED",
        403: "FORBIDDEN",
        404: "NOT_FOUND",
        405: "METHOD_NOT_ALLOWED",
        409: "CONFLICT",
        413: "FILE_TOO_LARGE",
        429: "RATE_LIMITED",
    }.get(exc.status_code, "HTTP_ERROR")
    return JSONResponse(
        status_code=exc.status_code,
        content=_error_body(request, code, str(exc.detail)),
    )


@app.exception_handler(RequestValidationError)
async def validation_exception_handler(request: Request, exc: RequestValidationError):
    return JSONResponse(
        status_code=422,
        content=_error_body(
            request,
            "VALIDATION_ERROR",
            "Request validation failed.",
            # 내부 예외 객체가 새어나가지 않도록 문자열로 변환한다.
            [
                {"loc": list(err.get("loc", [])), "msg": err.get("msg", "")}
                for err in exc.errors()
            ],
        ),
    )


@app.get("/health/live", tags=["Health"])
@app.get("/health", tags=["Health"])
def health_check():
    return {"status": "ok"}


@app.get("/health/db", tags=["Health"])
def health_db(db: Session = Depends(get_db)):
    db.execute(text("SELECT 1"))
    return {"status": "ok", "db": "ok"}


@app.get("/health/npu", tags=["Health"])
def health_npu():
    from app.services.health import npu_health

    result = npu_health()
    return {
        "status": "ok" if result.healthy else "unavailable",
        "endpoint_alias": result.label,
        "detail": result.detail,
    }


@app.get("/health/vlm", tags=["Health"])
def health_vlm():
    from app.services.health import vlm_health

    result = vlm_health()
    return {
        "status": "ok" if result.healthy else "unavailable",
        "provider": result.label,
        "detail": result.detail,
    }
