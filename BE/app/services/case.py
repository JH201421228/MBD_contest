"""Case CRUD 및 소유권 판정."""

from __future__ import annotations

from typing import Optional

from sqlalchemy.orm import Session
from sqlalchemy.sql import func

from app.core.enums import CaseStatus, UserRole
from app.core.errors import forbidden, not_found
from app.models.case import Case
from app.models.user import User


def create_case(
    db: Session,
    owner_uid: str,
    title: str,
    view_type: str,
    notes: Optional[str] = None,
) -> Case:
    case = Case(
        owner_uid=owner_uid,
        title=title,
        view_type=view_type,
        notes=notes,
        status=CaseStatus.DRAFT.value,
    )
    db.add(case)
    db.commit()
    db.refresh(case)
    return case


def get_case(db: Session, case_id: str) -> Optional[Case]:
    return (
        db.query(Case)
        .filter(Case.id == case_id, Case.deleted_at.is_(None))
        .first()
    )


def get_case_for_user(db: Session, case_id: str, user: User) -> Case:
    """Case를 조회하고 접근 권한을 확인한다.

    존재하지 않는 Case와 타인의 Case를 구분하지 않기 위해, 소유자가 아니면
    403 대신 404를 반환할지 고민할 수 있다. 여기서는 명세(AC 기준)에 맞춰
    403을 반환한다.
    """
    case = get_case(db, case_id)
    if case is None:
        raise not_found("Case")

    if user.role != UserRole.ADMIN.value and case.owner_uid != user.uid:
        raise forbidden("You do not own this case.")

    return case


def list_cases(
    db: Session,
    user: User,
    *,
    status: Optional[str] = None,
    view_type: Optional[str] = None,
    q: Optional[str] = None,
    page: int = 1,
    size: int = 20,
) -> tuple[list[Case], int]:
    query = db.query(Case).filter(Case.deleted_at.is_(None))

    # ADMIN은 전체를 본다.
    if user.role != UserRole.ADMIN.value:
        query = query.filter(Case.owner_uid == user.uid)

    if status:
        query = query.filter(Case.status == status)
    if view_type:
        query = query.filter(Case.view_type == view_type)
    if q:
        query = query.filter(Case.title.like(f"%{q}%"))

    total = query.count()
    items = (
        query.order_by(Case.created_at.desc())
        .offset((page - 1) * size)
        .limit(size)
        .all()
    )
    return items, total


def update_status(db: Session, case: Case, status: str) -> Case:
    case.status = status
    db.commit()
    db.refresh(case)
    return case


def soft_delete(db: Session, case: Case) -> Case:
    """soft delete. Storage 객체는 보존정책에 따라 비동기로 정리한다."""
    case.deleted_at = func.now()
    db.commit()
    db.refresh(case)
    return case
