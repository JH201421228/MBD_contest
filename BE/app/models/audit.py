from sqlalchemy import (
    BigInteger,
    Column,
    DateTime,
    ForeignKey,
    Index,
    Integer,
    JSON,
    String,
)
from sqlalchemy.sql import func

from app.db.base import Base

# SQLite는 INTEGER PRIMARY KEY만 autoincrement 한다.
AutoBigInt = BigInteger().with_variant(Integer, "sqlite")


class AuditLog(Base):
    """11_SECURITY_PRIVACY의 감사 대상 행위 기록."""

    __tablename__ = "audit_logs"

    id = Column(AutoBigInt, primary_key=True, autoincrement=True)
    user_uid = Column(String(128), ForeignKey("users.uid"), nullable=True)
    action = Column(String(80), nullable=False)
    resource_type = Column(String(50), nullable=False)
    resource_id = Column(String(100), nullable=True)
    ip_address = Column(String(64), nullable=True)
    user_agent = Column(String(512), nullable=True)
    detail_json = Column(JSON, nullable=True)
    created_at = Column(DateTime, server_default=func.now())

    __table_args__ = (Index("idx_audit_user_time", "user_uid", "created_at"),)

    def __repr__(self):
        return f"<AuditLog(action={self.action}, resource={self.resource_type})>"
