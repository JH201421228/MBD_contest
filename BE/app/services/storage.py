"""Firebase Storage 경로 발급·검증·signed URL.

경로 규칙: users/{uid}/cases/{case_id}/...

경로 선두에 uid를 두는 이유는 Storage Rules가 애플리케이션 DB를 조회할 수 없어
`request.auth.uid`와 경로 uid 비교로만 소유권을 판정할 수 있기 때문이다.
서버는 여기에 더해 DB의 Case 소유권을 이중으로 검사한다.
"""

from __future__ import annotations

import posixpath
import uuid
from dataclasses import dataclass
from datetime import timedelta

from app.core.config import (
    ALLOWED_VIDEO_CONTENT_TYPES,
    ALLOWED_VIDEO_EXTENSIONS,
    MAX_UPLOAD_BYTES,
    SIGNED_URL_EXPIRE_SECONDS,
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


def _bucket():
    """Firebase Storage 버킷 핸들.

    firebase_admin 초기화 이후에만 호출해야 하므로 지연 import 한다.
    """
    from firebase_admin import storage as fb_storage

    return fb_storage.bucket()


def case_prefix(uid: str, case_id: str) -> str:
    return f"users/{uid}/cases/{case_id}"


def build_original_key(uid: str, case_id: str, filename: str) -> str:
    ext = extract_extension(filename)
    return f"{case_prefix(uid, case_id)}/original/{uuid.uuid4()}.{ext}"


def build_preview_key(uid: str, case_id: str, video_id: str) -> str:
    return f"{case_prefix(uid, case_id)}/preview/{video_id}.jpg"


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


def stat_object(object_key: str) -> StoredObject:
    blob = _bucket().get_blob(object_key)
    if blob is None:
        raise not_found("Uploaded object")
    return StoredObject(
        object_key=object_key,
        size_bytes=blob.size or 0,
        content_type=blob.content_type,
    )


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


def generate_signed_url(object_key: str, expires_in: int = SIGNED_URL_EXPIRE_SECONDS) -> str:
    blob = _bucket().get_blob(object_key)
    if blob is None:
        raise not_found("Object")
    return blob.generate_signed_url(expiration=timedelta(seconds=expires_in), method="GET")


def upload_bytes(object_key: str, data: bytes, content_type: str) -> None:
    blob = _bucket().blob(object_key)
    blob.upload_from_string(data, content_type=content_type)


def download_to_file(object_key: str, destination_path: str) -> None:
    blob = _bucket().get_blob(object_key)
    if blob is None:
        raise not_found("Object")
    blob.download_to_filename(destination_path)


def delete_prefix(prefix: str) -> int:
    """prefix 하위 객체를 모두 삭제하고 삭제 수를 반환한다."""
    bucket = _bucket()
    deleted = 0
    for blob in bucket.list_blobs(prefix=prefix):
        blob.delete()
        deleted += 1
    return deleted
