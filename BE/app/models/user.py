from sqlalchemy import Boolean, Column, DateTime, String
from sqlalchemy.orm import relationship
from sqlalchemy.sql import func

from app.core.enums import UserRole
from app.db.base import Base


class User(Base):
    """사용자 테이블.

    인증은 Firebase Auth가 담당하므로 비밀번호를 저장하지 않는다.
    PK는 Firebase UID이며, 이 테이블은 역할·소유권 판정을 위한 레코드다.
    """

    __tablename__ = "users"

    uid = Column(String(128), primary_key=True, comment="Firebase UID")
    email = Column(String(255), nullable=True, index=True, comment="이메일")
    name = Column(String(100), nullable=True, comment="이름")
    picture = Column(String(500), nullable=True, comment="프로필 이미지 URL")
    role = Column(
        String(30),
        nullable=False,
        default=UserRole.RESEARCHER.value,
        server_default=UserRole.RESEARCHER.value,
        comment="RESEARCHER / ADMIN",
    )
    is_active = Column(Boolean, default=True, server_default="1", comment="활성 상태")
    last_login_at = Column(DateTime, nullable=True, comment="최근 로그인 일시")
    created_at = Column(DateTime, server_default=func.now(), comment="생성일시")
    updated_at = Column(
        DateTime,
        server_default=func.now(),
        onupdate=func.now(),
        comment="수정일시",
    )

    cases = relationship("Case", back_populates="owner", cascade="all, delete-orphan")

    @property
    def is_admin(self) -> bool:
        return self.role == UserRole.ADMIN.value

    def __repr__(self):
        return f"<User(uid={self.uid}, email={self.email}, role={self.role})>"
