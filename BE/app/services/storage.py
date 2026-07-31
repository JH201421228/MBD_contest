"""저장소 접근 계층.

경로 규칙: users/{uid}/cases/{case_id}/...

경로 선두에 uid를 두는 이유는 Firebase Storage Rules가 애플리케이션 DB를 조회할 수 없어
`request.auth.uid`와 경로 uid 비교로만 소유권을 판정할 수 있기 때문이다.
서버는 여기에 더해 DB의 Case 소유권을 이중으로 검사한다.

백엔드는 두 가지다.
- firebase: 프로덕션. Firebase Storage.
- local:    로컬 개발. 파일시스템에 저장하고 /dev/storage 라우트로 서빙한다.
"""

from __future__ import annotations

import posixpath
import shutil
import uuid
from dataclasses import dataclass
from datetime import timedelta
from pathlib import Path

from app.core.config import (
    ALLOWED_VIDEO_CONTENT_TYPES,
    ALLOWED_VIDEO_EXTENSIONS,
    LOCAL_STORAGE_DIR,
    LOCAL_STORAGE_URL_PREFIX,
    MAX_UPLOAD_BYTES,
    PUBLIC_BASE_URL,
    SIGNED_URL_EXPIRE_SECONDS,
    STORAGE_BACKEND,
)
from app.core.errors import (
    bad_request,
    forbidden,
    not_found,
    payload_too_large,
    unprocessable,
)


@dataclass(frozen=True)
class StoredObject:
    object_key: str
    size_bytes: int
    content_type: str | None


# ---------------------------------------------------------------- 경로 규칙


def case_prefix(uid: str, case_id: str) -> str:
    return f"users/{uid}/cases/{case_id}"


def build_original_key(uid: str, case_id: str, filename: str) -> str:
    ext = extract_extension(filename)
    return f"{case_prefix(uid, case_id)}/original/{uuid.uuid4()}.{ext}"


def build_preview_key(uid: str, case_id: str, video_id: str) -> str:
    return f"{case_prefix(uid, case_id)}/preview/{video_id}.png"


def extract_extension(filename: str) -> str:
    _, _, ext = filename.rpartition(".")
    ext = ext.lower().strip()
    if not ext or ext == filename.lower():
        raise bad_request("UNSUPPORTED_FILE_TYPE", "File must have an extension.")
    if ext not in ALLOWED_VIDEO_EXTENSIONS:
        raise bad_request(
            "UNSUPPORTED_FILE_TYPE",
            f"Unsupported extension '{ext}'. Allowed: {', '.join(ALLOWED_VIDEO_EXTENSIONS)}.",
        )
    return ext


def validate_upload_request(filename: str, content_type: str, size_bytes: int) -> None:
    extract_extension(filename)

    if content_type not in ALLOWED_VIDEO_CONTENT_TYPES:
        raise bad_request(
            "UNSUPPORTED_CONTENT_TYPE",
            f"Unsupported content type '{content_type}'.",
        )

    if size_bytes <= 0:
        raise unprocessable("INVALID_SIZE", "size_bytes must be positive.")

    if size_bytes > MAX_UPLOAD_BYTES:
        raise payload_too_large(
            f"File exceeds the maximum size of {MAX_UPLOAD_BYTES} bytes."
        )


def assert_key_belongs_to(object_key: str, uid: str, case_id: str) -> None:
    """object_key가 요청자 uid와 해당 case의 경로인지 검사한다.

    클라이언트가 보낸 경로를 그대로 신뢰하면 타인 경로를 가리킬 수 있으므로,
    Storage Rules와 별개로 서버에서도 반드시 확인한다.
    """
    expected_prefix = case_prefix(uid, case_id) + "/"

    normalized = posixpath.normpath(object_key)
    if normalized != object_key or object_key.startswith("/"):
        raise forbidden("Invalid object key.")

    if not object_key.startswith(expected_prefix):
        raise forbidden("Object key does not belong to this user and case.")


# ------------------------------------------------------------ Firebase 백엔드


def _bucket():
    """firebase_admin 초기화 이후에만 호출해야 하므로 지연 import 한다."""
    from firebase_admin import storage as fb_storage

    return fb_storage.bucket()


class FirebaseStorageBackend:
    name = "firebase"

    def stat(self, object_key: str) -> StoredObject:
        blob = _bucket().get_blob(object_key)
        if blob is None:
            raise not_found("Uploaded object")
        return StoredObject(object_key, blob.size or 0, blob.content_type)

    def upload_bytes(self, object_key: str, data: bytes, content_type: str) -> None:
        blob = _bucket().blob(object_key)
        blob.upload_from_string(data, content_type=content_type)

    def download_to_file(self, object_key: str, destination_path: str) -> None:
        blob = _bucket().get_blob(object_key)
        if blob is None:
            raise not_found("Object")
        blob.download_to_filename(destination_path)

    def signed_url(self, object_key: str, expires_in: int) -> str:
        blob = _bucket().get_blob(object_key)
        if blob is None:
            raise not_found("Object")
        return blob.generate_signed_url(
            expiration=timedelta(seconds=expires_in), method="GET"
        )

    def delete_prefix(self, prefix: str) -> int:
        bucket = _bucket()
        deleted = 0
        for blob in bucket.list_blobs(prefix=prefix):
            blob.delete()
            deleted += 1
        return deleted


# --------------------------------------------------------------- 로컬 백엔드


class LocalStorageBackend:
    """로컬 파일시스템 저장소. 개발 전용.

    object_key를 그대로 디렉터리 구조로 쓴다. content type은 사이드카
    파일(.meta)에 기록해 stat에서 복원한다.
    """

    name = "local"

    def __init__(self, root: str | Path = LOCAL_STORAGE_DIR):
        self.root = Path(root)
        self.root.mkdir(parents=True, exist_ok=True)

    def _path(self, object_key: str) -> Path:
        # 경로 탈출 방지: 정규화 후에도 root 하위여야 한다.
        candidate = (self.root / object_key).resolve()
        root = self.root.resolve()
        if not str(candidate).startswith(str(root)):
            raise forbidden("Invalid object key.")
        return candidate

    def _meta_path(self, object_key: str) -> Path:
        path = self._path(object_key)
        return path.with_name(path.name + ".meta")

    def stat(self, object_key: str) -> StoredObject:
        path = self._path(object_key)
        if not path.is_file():
            raise not_found("Uploaded object")

        content_type = None
        meta = self._meta_path(object_key)
        if meta.is_file():
            content_type = meta.read_text(encoding="utf-8").strip() or None

        return StoredObject(object_key, path.stat().st_size, content_type)

    def upload_bytes(self, object_key: str, data: bytes, content_type: str) -> None:
        path = self._path(object_key)
        path.parent.mkdir(parents=True, exist_ok=True)
        path.write_bytes(data)
        self._meta_path(object_key).write_text(content_type, encoding="utf-8")

    def download_to_file(self, object_key: str, destination_path: str) -> None:
        path = self._path(object_key)
        if not path.is_file():
            raise not_found("Object")
        shutil.copyfile(path, destination_path)

    def signed_url(self, object_key: str, expires_in: int) -> str:
        # 로컬에는 서명이 없다. dev 라우트가 그대로 서빙한다.
        return f"{PUBLIC_BASE_URL}{LOCAL_STORAGE_URL_PREFIX}/{object_key}"

    def delete_prefix(self, prefix: str) -> int:
        base = self._path(prefix)
        if not base.exists():
            return 0
        deleted = sum(1 for p in base.rglob("*") if p.is_file())
        shutil.rmtree(base)
        return deleted

    def local_path(self, object_key: str) -> Path:
        return self._path(object_key)


_backend = None


def get_backend():
    global _backend
    if _backend is None:
        _backend = (
            LocalStorageBackend()
            if STORAGE_BACKEND == "local"
            else FirebaseStorageBackend()
        )
    return _backend


def set_backend(backend) -> None:
    """테스트·스크립트에서 백엔드를 교체한다."""
    global _backend
    _backend = backend


# ------------------------------------------------------------- 공개 API


def stat_object(object_key: str) -> StoredObject:
    return get_backend().stat(object_key)


def verify_uploaded_object(
    object_key: str,
    expected_size: int,
    expected_content_type: str,
) -> StoredObject:
    stored = stat_object(object_key)

    if stored.size_bytes != expected_size:
        raise unprocessable(
            "SIZE_MISMATCH",
            f"Uploaded size {stored.size_bytes} does not match the declared {expected_size}.",
        )

    if stored.content_type and stored.content_type != expected_content_type:
        raise unprocessable(
            "CONTENT_TYPE_MISMATCH",
            f"Uploaded content type '{stored.content_type}' does not match "
            f"the declared '{expected_content_type}'.",
        )

    return stored


def generate_signed_url(
    object_key: str, expires_in: int = SIGNED_URL_EXPIRE_SECONDS
) -> str:
    return get_backend().signed_url(object_key, expires_in)


def upload_bytes(object_key: str, data: bytes, content_type: str) -> None:
    get_backend().upload_bytes(object_key, data, content_type)


def download_to_file(object_key: str, destination_path: str) -> None:
    get_backend().download_to_file(object_key, destination_path)


def delete_prefix(prefix: str) -> int:
    return get_backend().delete_prefix(prefix)
