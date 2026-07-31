from typing import Optional, Tuple

from sqlalchemy.orm import Session
from sqlalchemy.sql import func

from app.core.enums import UserRole
from app.models.user import User


def get_user_by_uid(db: Session, uid: str) -> Optional[User]:
    """UID로 사용자 조회"""
    return db.query(User).filter(User.uid == uid).first()


def create_user(
    db: Session,
    uid: str,
    email: Optional[str] = None,
    name: Optional[str] = None,
    picture: Optional[str] = None,
) -> User:
    """새 사용자 생성. 신규 가입자는 항상 RESEARCHER다."""
    user = User(
        uid=uid,
        email=email,
        name=name,
        picture=picture,
        role=UserRole.RESEARCHER.value,
        is_active=True,
        last_login_at=func.now(),
    )
    db.add(user)
    db.commit()
    db.refresh(user)
    return user


def get_or_create_user(
    db: Session,
    uid: str,
    email: Optional[str] = None,
    name: Optional[str] = None,
    picture: Optional[str] = None,
) -> Tuple[User, bool]:
    """
    사용자 조회 또는 생성

    Returns:
        Tuple[User, bool]: (사용자 객체, 신규 사용자 여부)
    """
    user = get_user_by_uid(db, uid)

    if user:
        # 기존 사용자: Firebase 토큰의 최신 정보로 갱신 (role은 건드리지 않는다)
        updated = False
        if email and user.email != email:
            user.email = email
            updated = True
        if name and user.name != name:
            user.name = name
            updated = True
        if picture and user.picture != picture:
            user.picture = picture
            updated = True

        if updated:
            db.commit()
            db.refresh(user)

        return user, False

    new_user = create_user(db, uid, email, name, picture)
    return new_user, True


def touch_last_login(db: Session, user: User) -> None:
    user.last_login_at = func.now()
    db.commit()


def list_users(db: Session, role: Optional[str] = None, q: Optional[str] = None) -> list[User]:
    query = db.query(User)
    if role:
        query = query.filter(User.role == role)
    if q:
        like = f"%{q}%"
        query = query.filter((User.email.like(like)) | (User.name.like(like)))
    return query.order_by(User.created_at.desc()).all()


def set_role(db: Session, user: User, role: str) -> User:
    user.role = role
    db.commit()
    db.refresh(user)
    return user
