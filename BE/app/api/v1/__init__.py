from fastapi import APIRouter

from app.api.v1 import admin, auth, cases, jobs, videos

api_router = APIRouter(prefix="/api")

api_router.include_router(auth.router)
api_router.include_router(cases.router)
api_router.include_router(videos.router)
api_router.include_router(jobs.router)
api_router.include_router(admin.router)
