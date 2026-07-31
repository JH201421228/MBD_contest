from typing import Generator

from fastapi import Depends, HTTPException, Request, status
from fastapi.security import HTTPAuthorizationCredentials, HTTPBearer
from sqlalchemy.orm import Session

from app.core.config import (
    AUTH_MODE,
    DEV_USER_EMAIL,
    DEV_USER_NAME,
    DEV_USER_ROLE,
    DEV_USER_UID,
)
from app.core.enums import UserRole
from app.core.errors import forbidden
from app.db.session import SessionLocal
from app.models.user import User
from app.services.user import get_or_create_user

# dev 모드에서는 Authorization 헤더가 없어도 통과시킨다.
security = HTTPBearer(auto_error=AUTH_MODE != "dev")


def get_db() -> Generator[Session, None, None]:
    """DB 세션 의존성"""
    db = SessionLocal()
    try:
        yield db
    finally:
        db.close()


def _dev_token(credentials: HTTPAuthorizationCredentials | None) -> dict:
    """로컬 개발용 가짜 토큰.

    `Bearer dev:<uid>` 형태를 주면 해당 uid로, 없으면 기본 dev 사용자로 로그인한다.
    config에서 APP_ENV가 local이 아니면 기동 자체를 막으므로 프로덕션에 새지 않는다.
    """
    uid, email, name = DEV_USER_UID, DEV_USER_EMAIL, DEV_USER_NAME

    raw = credentials.credentials if credentials else ""
    if raw.startswith("dev:"):
        requested = raw[4:].strip()
        if requested:
            uid = requested
            email = f"{requested}@localhost"
            name = requested

    return {"uid": uid, "email": email, "name": name, "picture": None}


async def get_current_user(
    credentials: HTTPAuthorizationCredentials = Depends(security),
) -> dict:
    """
    Bearer 토큰에서 Firebase ID Token 추출 및 검증

    Returns:
        dict: Firebase decoded token (uid, email, name, picture 등 포함)

    Raises:
        HTTPException: 토큰이 유효하지 않거나 만료된 경우
    """
    if AUTH_MODE == "dev":
        return _dev_token(credentials)

    from firebase_admin import auth

    token = credentials.credentials

    try:
        decoded_token = auth.verify_id_token(token)
        return decoded_token
    except auth.ExpiredIdTokenError:
        raise HTTPException(
            status_code=status.HTTP_401_UNAUTHORIZED,
            detail="Token expired",
        )
    except auth.InvalidIdTokenError:
        raise HTTPException(
            status_code=status.HTTP_401_UNAUTHORIZED,
            detail="Invalid ID token",
        )
    except Exception as e:
        raise HTTPException(
            status_code=status.HTTP_401_UNAUTHORIZED,
            detail=f"Authentication failed: {str(e)}",
        )


def get_current_db_user(
    token: dict = Depends(get_current_user),
    db: Session = Depends(get_db),
) -> User:
    """검증된 토큰에 대응하는 애플리케이션 사용자 레코드.

    역할은 Firebase custom claim이 아니라 이 레코드를 신뢰 원본으로 삼는다.
    """
    user, is_new = get_or_create_user(
        db=db,
        uid=token["uid"],
        email=token.get("email"),
        name=token.get("name"),
        picture=token.get("picture"),
    )

    # 로컬 개발에서는 첫 생성 시 원하는 역할을 부여해 관리자 화면까지 확인할 수 있게 한다.
    if is_new and AUTH_MODE == "dev" and DEV_USER_ROLE in set(UserRole):
        user.role = DEV_USER_ROLE
        db.commit()
        db.refresh(user)

    if not user.is_active:
        raise forbidden("This account is deactivated.")

    return user


def require_admin(user: User = Depends(get_current_db_user)) -> User:
    if user.role != UserRole.ADMIN.value:
        raise forbidden("Administrator role required.")
    return user


def get_request_id(request: Request) -> str:
    return getattr(request.state, "request_id", "")
