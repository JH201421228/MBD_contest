from fastapi import APIRouter, Depends, Query, Response, status
from sqlalchemy.orm import Session

from app.core.deps import get_current_db_user, get_db
from app.models.user import User
from app.schemas.case import CaseCreate, CaseDetailResponse, CaseResponse
from app.schemas.common import Page, PageMeta
from app.services import case as case_service

router = APIRouter(prefix="/cases", tags=["Cases"])


@router.post("", response_model=CaseResponse, status_code=status.HTTP_201_CREATED)
def create_case(
    body: CaseCreate,
    user: User = Depends(get_current_db_user),
    db: Session = Depends(get_db),
):
    """새 Case를 생성한다. 상태는 DRAFT로 시작한다."""
    case = case_service.create_case(
        db=db,
        owner_uid=user.uid,
        title=body.title,
        view_type=body.view_type.value,
        notes=body.notes,
    )
    return case


@router.get("", response_model=Page[CaseResponse])
def list_cases(
    status_filter: str | None = Query(default=None, alias="status"),
    view_type: str | None = Query(default=None),
    q: str | None = Query(default=None),
    page: int = Query(default=1, ge=1),
    size: int = Query(default=20, ge=1, le=100),
    user: User = Depends(get_current_db_user),
    db: Session = Depends(get_db),
):
    """본인 Case 목록. ADMIN은 전체를 조회한다."""
    items, total = case_service.list_cases(
        db=db,
        user=user,
        status=status_filter,
        view_type=view_type,
        q=q,
        page=page,
        size=size,
    )
    return Page[CaseResponse](
        items=[CaseResponse.model_validate(item) for item in items],
        meta=PageMeta(page=page, size=size, total=total),
    )


@router.get("/{case_id}", response_model=CaseDetailResponse)
def get_case(
    case_id: str,
    user: User = Depends(get_current_db_user),
    db: Session = Depends(get_db),
):
    case = case_service.get_case_for_user(db, case_id, user)
    return case


@router.delete("/{case_id}", status_code=status.HTTP_204_NO_CONTENT)
def delete_case(
    case_id: str,
    user: User = Depends(get_current_db_user),
    db: Session = Depends(get_db),
):
    """soft delete. Storage 객체는 보존정책에 따라 비동기 정리한다."""
    case = case_service.get_case_for_user(db, case_id, user)
    case_service.soft_delete(db, case)
    return Response(status_code=status.HTTP_204_NO_CONTENT)
