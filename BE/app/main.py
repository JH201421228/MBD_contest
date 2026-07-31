from contextlib import asynccontextmanager

from fastapi import Depends, FastAPI, Request
from fastapi.middleware.cors import CORSMiddleware
from sqlalchemy import text
from sqlalchemy.orm import Session

from app.api.v1 import api_router
from app.core.config import CORS_ORIGINS
from app.core.deps import get_db
from app.core.logging import setup_logging, get_logger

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
    allow_credentials=True,
    allow_methods=["*"],
    allow_headers=["*"],
)

# API 라우터 등록
app.include_router(api_router)


# 요청 로깅 미들웨어
@app.middleware("http")
async def log_requests(request: Request, call_next):
    logger.info(f"Request: {request.method} {request.url.path}")
    response = await call_next(request)
    logger.info(f"Response: {request.method} {request.url.path} - Status: {response.status_code}")
    return response


@app.get("/health")
def health_check():
    return {
        "status": "ok",
    }


@app.get("/health/db")
def health_db(db: Session = Depends(get_db)):
    db.execute(text("SELECT 1"))
    return {"status": "ok", "db": "ok"}
