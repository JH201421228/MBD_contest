"""Case CRUD 및 소유권 테스트."""

from app.tests.conftest import OTHER_USER


class TestCreateCase:
    def test_create_case(self, client, auth_headers):
        response = client.post(
            "/api/cases",
            headers=auth_headers,
            json={"title": "A4C Demo", "view_type": "A4C"},
        )

        assert response.status_code == 201
        data = response.json()
        assert data["title"] == "A4C Demo"
        assert data["status"] == "DRAFT"
        assert data["view_type"] == "A4C"
        assert data["owner_uid"] == "test-user-uid"

    def test_title_is_required(self, client, auth_headers):
        response = client.post("/api/cases", headers=auth_headers, json={"view_type": "A4C"})
        assert response.status_code == 422
        assert response.json()["error"]["code"] == "VALIDATION_ERROR"

    def test_rejects_unknown_view_type(self, client, auth_headers):
        response = client.post(
            "/api/cases",
            headers=auth_headers,
            json={"title": "x", "view_type": "PLAX"},
        )
        assert response.status_code == 422


class TestListCases:
    def test_lists_only_own_cases(self, client, auth_headers, current_user, created_case):
        current_user.switch_to(OTHER_USER)
        client.post(
            "/api/cases",
            headers=auth_headers,
            json={"title": "Someone else", "view_type": "A4C"},
        )

        current_user.switch_to(
            {"uid": "test-user-uid", "email": "test@example.com", "name": "Test User"}
        )
        response = client.get("/api/cases", headers=auth_headers)

        assert response.status_code == 200
        body = response.json()
        titles = [item["title"] for item in body["items"]]
        assert titles == ["A4C Demo"]
        assert body["meta"]["total"] == 1

    def test_admin_sees_all_cases(self, client, auth_headers, current_user, created_case, make_admin):
        current_user.switch_to(OTHER_USER)
        client.post(
            "/api/cases",
            headers=auth_headers,
            json={"title": "Someone else", "view_type": "A4C"},
        )

        current_user.switch_to(
            {"uid": "test-user-uid", "email": "test@example.com", "name": "Test User"}
        )
        make_admin("test-user-uid")

        response = client.get("/api/cases", headers=auth_headers)
        assert response.json()["meta"]["total"] == 2

    def test_filters_by_status(self, client, auth_headers, created_case):
        response = client.get("/api/cases?status=REPORT_READY", headers=auth_headers)
        assert response.json()["meta"]["total"] == 0


class TestGetCase:
    def test_get_own_case(self, client, auth_headers, created_case):
        response = client.get(f"/api/cases/{created_case['id']}", headers=auth_headers)
        assert response.status_code == 200
        assert response.json()["id"] == created_case["id"]
        assert response.json()["videos"] == []

    def test_other_user_case_is_forbidden(self, client, auth_headers, current_user, created_case):
        current_user.switch_to(OTHER_USER)
        response = client.get(f"/api/cases/{created_case['id']}", headers=auth_headers)

        assert response.status_code == 403
        assert response.json()["error"]["code"] == "FORBIDDEN"

    def test_missing_case_is_404(self, client, auth_headers):
        response = client.get("/api/cases/does-not-exist", headers=auth_headers)
        assert response.status_code == 404
        assert response.json()["error"]["code"] == "NOT_FOUND"


class TestDeleteCase:
    def test_soft_delete_hides_case(self, client, auth_headers, created_case):
        case_id = created_case["id"]

        assert client.delete(f"/api/cases/{case_id}", headers=auth_headers).status_code == 204
        assert client.get(f"/api/cases/{case_id}", headers=auth_headers).status_code == 404
        assert client.get("/api/cases", headers=auth_headers).json()["meta"]["total"] == 0

    def test_cannot_delete_other_users_case(self, client, auth_headers, current_user, created_case):
        current_user.switch_to(OTHER_USER)
        response = client.delete(f"/api/cases/{created_case['id']}", headers=auth_headers)
        assert response.status_code == 403


class TestResponseEnvelope:
    def test_error_responses_carry_request_id(self, client, auth_headers):
        response = client.get("/api/cases/nope", headers=auth_headers)
        assert response.json()["request_id"]
        assert response.headers["X-Request-ID"]
