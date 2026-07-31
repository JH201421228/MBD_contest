"""로컬 개발 전용 라우트.

Firebase Storage 없이 업로드·다운로드를 흉내 낸다.
config에서 APP_ENV가 local이 아니면 STORAGE_BACKEND=local 자체가 막히고,
이 라우터도 등록되지 않는다.
"""

from fastapi import APIRouter, Depends, Request, Response
from fastapi.responses import FileResponse
from sqlalchemy.orm import Session

from app.core.config import (
    AUTH_MODE,
    DEV_USER_UID,
    MAX_UPLOAD_BYTES,
    STORAGE_BACKEND,
)
from app.core.deps import get_current_db_user, get_db
from app.core.errors import forbidden, not_found, payload_too_large
from app.models.user import User
from app.services import case as case_service
from app.services import storage

router = APIRouter(prefix="/dev", tags=["Dev"])


@router.get("/config")
def dev_config():
    """FE가 현재 로컬 모드 설정을 확인할 수 있게 노출한다."""
    return {
        "auth_mode": AUTH_MODE,
        "storage_backend": STORAGE_BACKEND,
        "dev_user_uid": DEV_USER_UID,
        "max_upload_bytes": MAX_UPLOAD_BYTES,
    }


@router.put("/storage/{object_key:path}")
async def dev_put_object(
    object_key: str,
    request: Request,
    user: User = Depends(get_current_db_user),
    db: Session = Depends(get_db),
):
    """Firebase Storage 재개 가능 업로드 대신 쓰는 단순 PUT.

    Storage Rules가 하는 검사(경로 선두 uid 일치)를 여기서 동일하게 수행한다.
    """
    prefix = f"users/{user.uid}/"
    if not object_key.startswith(prefix):
        raise forbidden("Object key does not belong to this user.")

    # 경로에 포함된 case_id의 소유권까지 확인한다.
    parts = object_key.split("/")
    if len(parts) >= 4 and parts[2] == "cases":
        case_service.get_case_for_user(db, parts[3], user)

    body = await request.body()
    if len(body) > MAX_UPLOAD_BYTES:
        raise payload_too_large("File exceeds the maximum size.")

    content_type = request.headers.get("content-type", "application/octet-stream")
    storage.upload_bytes(object_key, body, content_type)

    return {"object_key": object_key, "size_bytes": len(body)}


@router.get("/storage/{object_key:path}")
def dev_get_object(object_key: str):
    """로컬 저장소 객체 서빙.

    개발 전용이므로 인증을 요구하지 않는다. video 태그와 img 태그가
    Authorization 헤더를 붙일 수 없기 때문이다.
    """
    backend = storage.get_backend()
    if not isinstance(backend, storage.LocalStorageBackend):
        raise not_found("Object")

    path = backend.local_path(object_key)
    if not path.is_file():
        raise not_found("Object")

    stored = backend.stat(object_key)
    return FileResponse(
        path,
        media_type=stored.content_type or "application/octet-stream",
        headers={"Cache-Control": "no-store"},
    )


@router.head("/storage/{object_key:path}")
def dev_head_object(object_key: str):
    backend = storage.get_backend()
    if not isinstance(backend, storage.LocalStorageBackend):
        raise not_found("Object")
    stored = backend.stat(object_key)
    return Response(
        status_code=200,
        headers={
            "Content-Length": str(stored.size_bytes),
            "Content-Type": stored.content_type or "application/octet-stream",
        },
    )
