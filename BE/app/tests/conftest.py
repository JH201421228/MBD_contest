import pytest
from fastapi.testclient import TestClient
from sqlalchemy import create_engine
from sqlalchemy.orm import sessionmaker
from sqlalchemy.pool import StaticPool

from app.core.deps import get_current_user, get_db
from app.core.enums import UserRole
from app.db.base import Base
from app.main import app

# 모든 모델 import (테이블 생성을 위해)
from app.models import AuditLog, Case, Job, User, Video  # noqa: F401

# 테스트용 인메모리 SQLite DB
SQLALCHEMY_DATABASE_URL = "sqlite:///:memory:"

engine = create_engine(
    SQLALCHEMY_DATABASE_URL,
    connect_args={"check_same_thread": False},
    poolclass=StaticPool,
)
TestingSessionLocal = sessionmaker(autocommit=False, autoflush=False, bind=engine)


TEST_USER = {
    "uid": "test-user-uid",
    "email": "test@example.com",
    "name": "Test User",
    "picture": None,
}

OTHER_USER = {
    "uid": "other-user-uid",
    "email": "other@example.com",
    "name": "Other User",
    "picture": None,
}


def override_get_db():
    """테스트용 DB 세션"""
    db = TestingSessionLocal()
    try:
        yield db
    finally:
        db.close()


class _CurrentUserOverride:
    """테스트 중 로그인 사용자를 바꿀 수 있게 하는 헬퍼."""

    def __init__(self):
        self.token = dict(TEST_USER)

    def __call__(self):
        return dict(self.token)

    def switch_to(self, token: dict):
        self.token = dict(token)


@pytest.fixture(scope="function")
def current_user():
    return _CurrentUserOverride()


def _seed_test_users() -> None:
    """테스트 사용자를 RESEARCHER로 미리 만들어 둔다.

    dev 인증 모드(AUTH_MODE=dev)에서는 신규 사용자가 DEV_USER_ROLE로 생성되므로,
    로컬 .env 설정에 따라 권한 테스트 결과가 달라진다. 미리 생성해 두면
    "신규 사용자" 경로를 타지 않아 테스트가 환경과 무관하게 결정적이 된다.
    """
    db = TestingSessionLocal()
    try:
        for token in (TEST_USER, OTHER_USER):
            if db.query(User).filter(User.uid == token["uid"]).first():
                continue
            db.add(
                User(
                    uid=token["uid"],
                    email=token["email"],
                    name=token["name"],
                    role=UserRole.RESEARCHER.value,
                    is_active=True,
                )
            )
        db.commit()
    finally:
        db.close()


@pytest.fixture(scope="function")
def client(current_user):
    """테스트 클라이언트 생성"""
    Base.metadata.create_all(bind=engine)
    _seed_test_users()

    app.dependency_overrides[get_db] = override_get_db
    app.dependency_overrides[get_current_user] = current_user

    with TestClient(app) as test_client:
        yield test_client

    Base.metadata.drop_all(bind=engine)
    app.dependency_overrides.clear()


@pytest.fixture
def db_session():
    """테스트용 DB 세션 (서비스 레이어 직접 테스트용)"""
    Base.metadata.create_all(bind=engine)
    db = TestingSessionLocal()
    try:
        yield db
    finally:
        db.close()
        Base.metadata.drop_all(bind=engine)


@pytest.fixture
def auth_headers():
    """인증 헤더"""
    return {"Authorization": "Bearer fake-token"}


@pytest.fixture
def make_admin():
    """현재 사용자를 ADMIN으로 승격시킨다."""

    def _promote(uid: str = TEST_USER["uid"]):
        db = TestingSessionLocal()
        try:
            user = db.query(User).filter(User.uid == uid).first()
            if user is not None:
                user.role = UserRole.ADMIN.value
                db.commit()
        finally:
            db.close()

    return _promote


@pytest.fixture
def created_case(client, auth_headers):
    """분석 대상 Case 하나를 만들어 둔다."""
    response = client.post(
        "/api/cases",
        headers=auth_headers,
        json={"title": "A4C Demo", "view_type": "A4C", "notes": "test"},
    )
    assert response.status_code == 201, response.text
    return response.json()
