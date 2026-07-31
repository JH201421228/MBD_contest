from typing import Optional

from pydantic import BaseModel, ConfigDict

from app.core.enums import UserRole


class UserResponse(BaseModel):
    """사용자 정보 응답 스키마"""

    model_config = ConfigDict(from_attributes=True)

    uid: str
    email: Optional[str] = None
    name: Optional[str] = None
    picture: Optional[str] = None
    role: UserRole = UserRole.RESEARCHER
    is_new_user: bool = False


class LoginResponse(BaseModel):
    """로그인 응답 스키마"""

    message: str
    user: UserResponse


class RoleUpdateRequest(BaseModel):
    role: UserRole
