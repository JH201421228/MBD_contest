from pathlib import Path

from sqlalchemy import create_engine
from sqlalchemy.orm import sessionmaker

from app.core.config import build_db_url

_url = build_db_url()

_connect_args = {}

if _url.startswith("sqlite"):
    # SQLite(로컬 개발)는 커넥션 인자가 다르고, 파일 경로의 상위 디렉터리가
    # 없으면 "unable to open database file"로 실패하므로 미리 만들어 준다.
    _connect_args = {"check_same_thread": False}

    _path_part = _url.split("///", 1)[-1].split("?", 1)[0]
    if _path_part and _path_part != ":memory:":
        Path(_path_part).expanduser().resolve().parent.mkdir(parents=True, exist_ok=True)

engine = create_engine(
    _url,
    pool_pre_ping=True,
    connect_args=_connect_args,
)

SessionLocal = sessionmaker(autocommit=False, autoflush=False, bind=engine)
