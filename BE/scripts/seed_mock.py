"""로컬 개발용 목 데이터 생성.

    python -m scripts.seed_mock              # 기존 데이터 유지하고 추가
    python -m scripts.seed_mock --reset      # 테이블을 비우고 다시 생성

테이블이 없으면 만들어주므로 Alembic 없이도 바로 돌릴 수 있다.
저장소 백엔드가 local이면 실제 파일(플레이스홀더 영상 + poster)도 생성한다.
"""

from __future__ import annotations

import argparse
import os
import sys
import uuid
from datetime import datetime, timedelta

# `python scripts/seed_mock.py`로 실행해도 app 패키지를 찾도록 한다.
sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))

from app.core.config import STORAGE_BACKEND  # noqa: E402
from app.core.enums import (  # noqa: E402
    CaseStatus,
    JobStatus,
    JobType,
    UploadStatus,
    UserRole,
    ViewType,
)
from app.db.base import Base  # noqa: E402
from app.db.session import SessionLocal, engine  # noqa: E402
from app.models import Case, Job, User, Video  # noqa: E402
from app.services import storage  # noqa: E402
from app.services.video import _mock_poster, probe  # noqa: E402

RESEARCHER_UID = "dev-researcher"
COLLEAGUE_UID = "dev-colleague"

# (제목, 상태, 영상 포함 여부, job 상태)
CASE_FIXTURES = [
    ("A4C Demo 001 — 정상 소견", CaseStatus.REPORT_READY, True, JobStatus.SUCCEEDED),
    ("A4C Demo 002 — 중격 벽운동 저하 의심", CaseStatus.INTERPRETED, True, JobStatus.SUCCEEDED),
    ("A4C Demo 003 — 분할 완료", CaseStatus.SEGMENTED, True, JobStatus.SUCCEEDED),
    ("A4C Demo 004 — 품질 검사 통과", CaseStatus.QUALITY_PASSED, True, JobStatus.SUCCEEDED),
    ("A4C Demo 005 — 품질 미달 (프레임 부족)", CaseStatus.QUALITY_FAILED, True, JobStatus.FAILED),
    ("A4C Demo 006 — 업로드 직후", CaseStatus.UPLOADED, True, JobStatus.RUNNING),
    ("A4C Demo 007 — 빈 Case", CaseStatus.DRAFT, False, None),
]


def _placeholder_video_bytes(index: int) -> bytes:
    """재생 가능한 영상은 아니지만 크기·해시가 서로 다른 플레이스홀더.

    MEDIA_PROBE=mock이 파일 해시로 metadata를 만들어내므로 Case마다 다른
    FPS·해상도·프레임 수가 나온다.
    """
    header = b"\x00\x00\x00\x18ftypmp42\x00\x00\x00\x00mp42isom"
    body = bytes(((index * 37 + i * 11) % 251 for i in range(4096)))
    return header + body * (3 + index % 4)


def reset_tables() -> None:
    print("Dropping and recreating tables...")
    Base.metadata.drop_all(bind=engine)
    Base.metadata.create_all(bind=engine)


def ensure_tables() -> None:
    Base.metadata.create_all(bind=engine)


def upsert_user(db, uid: str, email: str, name: str, role: UserRole) -> User:
    user = db.query(User).filter(User.uid == uid).first()
    if user:
        return user

    user = User(
        uid=uid,
        email=email,
        name=name,
        role=role.value,
        is_active=True,
        last_login_at=datetime.now(),
    )
    db.add(user)
    db.commit()
    db.refresh(user)
    print(f"  user: {uid} ({role.value})")
    return user


def seed_case(db, owner: User, index: int, fixture) -> Case:
    title, status, with_video, job_status = fixture
    created = datetime.now() - timedelta(days=len(CASE_FIXTURES) - index, hours=index)

    case = Case(
        id=str(uuid.uuid4()),
        owner_uid=owner.uid,
        title=title,
        view_type=ViewType.A4C.value,
        status=status.value,
        notes=f"목 데이터 {index + 1}번. 로컬 확인용입니다.",
        created_at=created,
        updated_at=created,
    )
    db.add(case)
    db.commit()
    db.refresh(case)

    if not with_video:
        print(f"  case: {title}  [{status.value}]")
        return case

    payload = _placeholder_video_bytes(index)
    object_key = f"users/{owner.uid}/cases/{case.id}/original/{uuid.uuid4()}.mp4"

    video = Video(
        id=str(uuid.uuid4()),
        case_id=case.id,
        object_key=object_key,
        original_filename=f"a4c_demo_{index + 1:03d}.mp4",
        content_type="video/mp4",
        size_bytes=len(payload),
        checksum_sha256=None,
        upload_status=UploadStatus.READY.value,
        created_at=created,
    )

    if STORAGE_BACKEND == "local":
        storage.upload_bytes(object_key, payload, "video/mp4")

        preview_key = storage.build_preview_key(owner.uid, case.id, video.id)
        storage.upload_bytes(preview_key, _mock_poster(), "image/png")
        video.preview_object_key = preview_key

        # 실제 파일이 있으니 probe를 태워 metadata를 채운다.
        import tempfile

        with tempfile.TemporaryDirectory() as workdir:
            local_path = os.path.join(workdir, "seed.mp4")
            storage.download_to_file(object_key, local_path)
            meta = probe(local_path)

        video.codec = meta.codec
        video.container_format = meta.container_format
        video.duration_ms = meta.duration_ms
        video.fps = meta.fps
        video.width = meta.width
        video.height = meta.height
        video.frame_count = meta.frame_count
        video.video_metadata = meta.raw

    db.add(video)
    db.commit()
    db.refresh(video)

    if job_status is not None:
        job = Job(
            id=str(uuid.uuid4()),
            case_id=case.id,
            job_type=JobType.METADATA.value,
            resource_id=video.id,
            status=job_status.value,
            progress=100 if job_status == JobStatus.SUCCEEDED else 45,
            step="EXTRACT_METADATA",
            queued_at=created,
            started_at=created,
            completed_at=created if job_status != JobStatus.RUNNING else None,
        )
        if job_status == JobStatus.FAILED:
            job.error_code = "QUALITY_CHECK_FAILED"
            job.error_message = "프레임 수가 32 미만입니다."
        db.add(job)
        db.commit()

    print(f"  case: {title}  [{status.value}]  video={video.original_filename}")
    return case


def main() -> None:
    parser = argparse.ArgumentParser(description="EchoMI 목 데이터 생성")
    parser.add_argument("--reset", action="store_true", help="테이블을 비우고 다시 만든다")
    args = parser.parse_args()

    if args.reset:
        reset_tables()
    else:
        ensure_tables()

    print(f"Storage backend: {STORAGE_BACKEND}")

    db = SessionLocal()
    try:
        researcher = upsert_user(
            db, RESEARCHER_UID, "researcher@localhost", "로컬 연구자", UserRole.ADMIN
        )
        colleague = upsert_user(
            db, COLLEAGUE_UID, "colleague@localhost", "다른 연구자", UserRole.RESEARCHER
        )

        print("Seeding cases for", researcher.uid)
        for index, fixture in enumerate(CASE_FIXTURES):
            seed_case(db, researcher, index, fixture)

        print("Seeding a case for", colleague.uid, "(권한 분리 확인용)")
        seed_case(
            db,
            colleague,
            len(CASE_FIXTURES),
            ("다른 사용자의 Case (보이면 안 됨)", CaseStatus.SEGMENTED, True, JobStatus.SUCCEEDED),
        )

        total = db.query(Case).count()
        print(f"\nDone. cases={total}, users={db.query(User).count()}")
        print("FE에서 좌측 Cases 메뉴로 확인하세요.")
    finally:
        db.close()


if __name__ == "__main__":
    main()
