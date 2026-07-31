from typing import Generator

from fastapi import Depends, HTTPException, Request, status
from fastapi.security import HTTPAuthorizationCredentials, HTTPBearer
from firebase_admin import auth
from sqlalchemy.orm import Session

from app.core.enums import UserRole
from app.core.errors import forbidden
from app.db.session import SessionLocal
from app.models.user import User
from app.services.user import get_or_create_user

security = HTTPBearer()


def get_db() -> Generator[Session, None, None]:
    """DB 세션 의존성"""
    db = SessionLocal()
    try:
        yield db
    finally:
        db.close()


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
    user, _ = get_or_create_user(
        db=db,
        uid=token["uid"],
        email=token.get("email"),
        name=token.get("name"),
        picture=token.get("picture"),
    )

    if not user.is_active:
        raise forbidden("This account is deactivated.")

    return user


def require_admin(user: User = Depends(get_current_db_user)) -> User:
    if user.role != UserRole.ADMIN.value:
        raise forbidden("Administrator role required.")
    return user


def get_request_id(request: Request) -> str:
    return getattr(request.state, "request_id", "")
