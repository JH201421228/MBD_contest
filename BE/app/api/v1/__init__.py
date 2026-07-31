from fastapi import APIRouter

from app.api.v1 import admin, auth, cases, jobs, pipeline, videos
from app.core.config import IS_LOCAL, STORAGE_BACKEND

api_router = APIRouter(prefix="/api")

api_router.include_router(auth.router)
api_router.include_router(cases.router)
api_router.include_router(videos.router)
api_router.include_router(pipeline.router)
api_router.include_router(jobs.router)
api_router.include_router(admin.router)

# 개발 전용 라우터. 로컬 + 로컬 저장소일 때만 등록한다.
if IS_LOCAL and STORAGE_BACKEND == "local":
    from app.api.v1 import dev

    api_router.include_router(dev.router)
