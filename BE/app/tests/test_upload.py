"""업로드 경로 발급·완료 검증 테스트.

Firebase Storage와 Celery는 호출하지 않고 monkeypatch로 대체한다.
"""

import pytest

from app.services import storage
from app.tests.conftest import OTHER_USER


@pytest.fixture
def fake_storage(monkeypatch):
    """Storage 검증을 통과시키는 스텁. 요청된 크기·타입을 그대로 돌려준다."""
    state = {"uploaded": {}}

    def fake_verify(object_key, expected_size, expected_content_type):
        state["uploaded"][object_key] = (expected_size, expected_content_type)
        return storage.StoredObject(
            object_key=object_key,
            size_bytes=expected_size,
            content_type=expected_content_type,
        )

    monkeypatch.setattr(storage, "verify_uploaded_object", fake_verify)
    return state


@pytest.fixture
def fake_celery(monkeypatch):
    """extract_metadata.delay를 가로채 실제 큐잉을 막는다."""
    calls = []

    class _Result:
        id = "fake-task-id"

    from app.tasks import metadata as metadata_task

    def fake_delay(**kwargs):
        calls.append(kwargs)
        return _Result()

    monkeypatch.setattr(metadata_task.extract_metadata, "delay", fake_delay)
    return calls


class TestUploadPath:
    def test_issues_uid_scoped_key(self, client, auth_headers, created_case):
        response = client.post(
            f"/api/cases/{created_case['id']}/videos/upload-path",
            headers=auth_headers,
            json={"filename": "echo.mp4", "content_type": "video/mp4", "size_bytes": 1024},
        )

        assert response.status_code == 200
        key = response.json()["object_key"]
        assert key.startswith(f"users/test-user-uid/cases/{created_case['id']}/original/")
        assert key.endswith(".mp4")

    def test_rejects_unsupported_extension(self, client, auth_headers, created_case):
        response = client.post(
            f"/api/cases/{created_case['id']}/videos/upload-path",
            headers=auth_headers,
            json={"filename": "echo.mov", "content_type": "video/mp4", "size_bytes": 1024},
        )
        assert response.status_code == 400
        assert response.json()["error"]["code"] == "UNSUPPORTED_FILE_TYPE"

    def test_rejects_unsupported_content_type(self, client, auth_headers, created_case):
        response = client.post(
            f"/api/cases/{created_case['id']}/videos/upload-path",
            headers=auth_headers,
            json={"filename": "echo.mp4", "content_type": "application/zip", "size_bytes": 1024},
        )
        assert response.status_code == 400
        assert response.json()["error"]["code"] == "UNSUPPORTED_CONTENT_TYPE"

    def test_rejects_oversized_file(self, client, auth_headers, created_case):
        response = client.post(
            f"/api/cases/{created_case['id']}/videos/upload-path",
            headers=auth_headers,
            json={
                "filename": "echo.mp4",
                "content_type": "video/mp4",
                "size_bytes": 3 * 1024 * 1024 * 1024,
            },
        )
        assert response.status_code == 413
        assert response.json()["error"]["code"] == "FILE_TOO_LARGE"

    def test_other_users_case_is_forbidden(
        self, client, auth_headers, current_user, created_case
    ):
        current_user.switch_to(OTHER_USER)
        response = client.post(
            f"/api/cases/{created_case['id']}/videos/upload-path",
            headers=auth_headers,
            json={"filename": "echo.mp4", "content_type": "video/mp4", "size_bytes": 1024},
        )
        assert response.status_code == 403


class TestUploadComplete:
    def _complete(self, client, auth_headers, case_id, object_key, **overrides):
        payload = {
            "object_key": object_key,
            "original_filename": "echo.mp4",
            "content_type": "video/mp4",
            "size_bytes": 1024,
            "checksum_sha256": "a" * 64,
        }
        payload.update(overrides)
        return client.post(
            f"/api/cases/{case_id}/videos/complete",
            headers=auth_headers,
            json=payload,
        )

    def test_registers_video_and_enqueues_job(
        self, client, auth_headers, created_case, fake_storage, fake_celery
    ):
        case_id = created_case["id"]
        key = f"users/test-user-uid/cases/{case_id}/original/abc.mp4"

        response = self._complete(client, auth_headers, case_id, key)

        assert response.status_code == 202
        body = response.json()
        assert body["status"] == "METADATA_PENDING"
        assert body["video_id"]
        assert body["job_id"]

        assert len(fake_celery) == 1
        assert fake_celery[0]["video_id"] == body["video_id"]

        detail = client.get(f"/api/cases/{case_id}", headers=auth_headers).json()
        assert detail["status"] == "UPLOADED"
        assert len(detail["videos"]) == 1

    def test_rejects_other_users_path(
        self, client, auth_headers, created_case, fake_storage, fake_celery
    ):
        """AC-009: 타인 uid 경로를 object_key로 보내면 403."""
        case_id = created_case["id"]
        key = f"users/other-user-uid/cases/{case_id}/original/abc.mp4"

        response = self._complete(client, auth_headers, case_id, key)

        assert response.status_code == 403
        assert response.json()["error"]["code"] == "FORBIDDEN"
        assert fake_celery == []

    def test_rejects_path_traversal(
        self, client, auth_headers, created_case, fake_storage, fake_celery
    ):
        case_id = created_case["id"]
        key = f"users/test-user-uid/cases/{case_id}/original/../../../etc/passwd"

        response = self._complete(client, auth_headers, case_id, key)

        assert response.status_code == 403
        assert fake_celery == []

    def test_rejects_key_for_another_case(
        self, client, auth_headers, created_case, fake_storage, fake_celery
    ):
        case_id = created_case["id"]
        key = "users/test-user-uid/cases/some-other-case/original/abc.mp4"

        response = self._complete(client, auth_headers, case_id, key)
        assert response.status_code == 403

    def test_size_mismatch_is_rejected(
        self, client, auth_headers, created_case, monkeypatch, fake_celery
    ):
        """Storage의 실제 크기가 신고값과 다르면 422."""

        def mismatching_verify(object_key, expected_size, expected_content_type):
            from app.core.errors import unprocessable

            raise unprocessable("SIZE_MISMATCH", "Uploaded size does not match.")

        monkeypatch.setattr(storage, "verify_uploaded_object", mismatching_verify)

        case_id = created_case["id"]
        key = f"users/test-user-uid/cases/{case_id}/original/abc.mp4"
        response = self._complete(client, auth_headers, case_id, key)

        assert response.status_code == 422
        assert response.json()["error"]["code"] == "SIZE_MISMATCH"
        assert fake_celery == []


class TestJobPolling:
    def test_job_status_is_visible_to_owner(
        self, client, auth_headers, created_case, fake_storage, fake_celery
    ):
        case_id = created_case["id"]
        key = f"users/test-user-uid/cases/{case_id}/original/abc.mp4"
        job_id = self._upload(client, auth_headers, case_id, key)["job_id"]

        response = client.get(f"/api/jobs/{job_id}", headers=auth_headers)

        assert response.status_code == 200
        body = response.json()
        assert body["type"] == "METADATA"
        assert body["status"] == "QUEUED"
        assert body["progress"] == 0

    def test_job_is_hidden_from_other_users(
        self, client, auth_headers, current_user, created_case, fake_storage, fake_celery
    ):
        case_id = created_case["id"]
        key = f"users/test-user-uid/cases/{case_id}/original/abc.mp4"
        job_id = self._upload(client, auth_headers, case_id, key)["job_id"]

        current_user.switch_to(OTHER_USER)
        response = client.get(f"/api/jobs/{job_id}", headers=auth_headers)
        assert response.status_code == 403

    @staticmethod
    def _upload(client, auth_headers, case_id, key):
        return client.post(
            f"/api/cases/{case_id}/videos/complete",
            headers=auth_headers,
            json={
                "object_key": key,
                "original_filename": "echo.mp4",
                "content_type": "video/mp4",
                "size_bytes": 1024,
                "checksum_sha256": "a" * 64,
            },
        ).json()
