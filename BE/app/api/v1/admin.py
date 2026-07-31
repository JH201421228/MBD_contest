from fastapi import APIRouter, Depends, Query
from sqlalchemy.orm import Session

from app.core.deps import get_db, require_admin
from app.core.errors import conflict, not_found
from app.models.user import User
from app.schemas.user import RoleUpdateRequest, UserResponse
from app.services import user as user_service

router = APIRouter(prefix="/admin", tags=["Admin"])


@router.get("/users", response_model=list[UserResponse])
def list_users(
    role: str | None = Query(default=None),
    q: str | None = Query(default=None),
    _: User = Depends(require_admin),
    db: Session = Depends(get_db),
):
    return user_service.list_users(db, role=role, q=q)


@router.patch("/users/{uid}/role", response_model=UserResponse)
def change_role(
    uid: str,
    body: RoleUpdateRequest,
    admin: User = Depends(require_admin),
    db: Session = Depends(get_db),
):
    if uid == admin.uid:
        raise conflict(
            "CANNOT_CHANGE_OWN_ROLE",
            "You cannot change your own role.",
        )

    target = user_service.get_user_by_uid(db, uid)
    if target is None:
        raise not_found("User")

    return user_service.set_role(db, target, body.role.value)
