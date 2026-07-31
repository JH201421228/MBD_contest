from fastapi import APIRouter, Depends
from sqlalchemy.orm import Session

from app.core.deps import get_current_user, get_db
from app.schemas.user import LoginResponse, UserResponse
from app.services.user import get_or_create_user, touch_last_login

router = APIRouter(prefix="/auth", tags=["Auth"])


@router.post("/login", response_model=LoginResponse)
async def login(
    current_user: dict = Depends(get_current_user),
    db: Session = Depends(get_db),
):
    """
    Firebase ID Token 검증 후 사용자 정보 반환

    - 프론트엔드에서 Firebase 로그인 후 ID Token을 Bearer 토큰으로 전송
    - 백엔드에서 토큰 검증 후 사용자 정보 반환
    - 신규 사용자는 DB에 자동 생성 (role=RESEARCHER)
    """
    user, is_new_user = get_or_create_user(
        db=db,
        uid=current_user["uid"],
        email=current_user.get("email"),
        name=current_user.get("name"),
        picture=current_user.get("picture"),
    )

    touch_last_login(db, user)

    return LoginResponse(
        message="Login successful",
        user=UserResponse(
            uid=user.uid,
            email=user.email,
            name=user.name,
            picture=user.picture,
            role=user.role,
            is_new_user=is_new_user,
        ),
    )


@router.get("/me", response_model=UserResponse)
async def get_me(
    current_user: dict = Depends(get_current_user),
    db: Session = Depends(get_db),
):
    """
    현재 로그인한 사용자 정보 조회

    - Authorization 헤더에 Bearer 토큰 필요
    """
    user, _ = get_or_create_user(
        db=db,
        uid=current_user["uid"],
        email=current_user.get("email"),
        name=current_user.get("name"),
        picture=current_user.get("picture"),
    )

    return UserResponse(
        uid=user.uid,
        email=user.email,
        name=user.name,
        picture=user.picture,
        role=user.role,
    )
