"""Security, rate limiting, WebSocket, and fail-safe moderation integration tests."""

from fastapi.testclient import TestClient

from tests.conftest import make_test_image


def _register_and_login(client: TestClient, email: str, username: str) -> tuple[str, str]:
    resp = client.post(
        "/register",
        json={"email": email, "username": username, "password": "Password123!"},
    )
    assert resp.status_code == 201
    data = resp.json()
    return data["access_token"], data["user"]["user_id"]


def test_oversize_and_fake_extension_rejected(client: TestClient) -> None:
    token, _ = _register_and_login(client, "sec@example.com", "SecUser")
    headers = {"Authorization": f"Bearer {token}"}

    # Oversize (> 1 MB configured in test_settings)
    oversize_payload = b"\xff\xd8\xff\xe0" + (b"0" * (1024 * 1024 + 500))
    resp_big = client.post(
        "/upload",
        headers=headers,
        files=[("files", ("too_big.jpg", oversize_payload, "image/jpeg"))],
    )
    assert resp_big.status_code == 400
    assert "maximum allowed size" in resp_big.json()["detail"].lower()

    # Fake extension: PNG bytes uploaded as .jpg
    png_bytes = make_test_image("PNG")
    resp_fake = client.post(
        "/upload",
        headers=headers,
        files=[("files", ("fake.jpg", png_bytes, "image/jpeg"))],
    )
    assert resp_fake.status_code == 400
    assert "magic" in resp_fake.json()["detail"].lower()


def test_cross_user_access_returns_404(client: TestClient) -> None:
    token_a, _ = _register_and_login(client, "usera@example.com", "UserA")
    token_b, _ = _register_and_login(client, "userb@example.com", "UserB")

    jpg = make_test_image("JPEG")
    up = client.post(
        "/upload",
        headers={"Authorization": f"Bearer {token_a}"},
        files=[("files", ("private.jpg", jpg, "image/jpeg"))],
    )
    assert up.status_code == 200
    image_id = up.json()["results"][0]["image"]["image_id"]

    # User B must receive 404 (not 403) on GET, tags, report, and DELETE
    b_headers = {"Authorization": f"Bearer {token_b}"}
    assert client.get(f"/image/{image_id}", headers=b_headers).status_code == 404
    assert client.get(f"/image/{image_id}/report", headers=b_headers).status_code == 404
    assert (
        client.put(
            f"/image/{image_id}/tags", headers=b_headers, json={"tags": ["hack"]}
        ).status_code
        == 404
    )
    assert client.delete(f"/image/{image_id}", headers=b_headers).status_code == 404


def test_login_spam_triggers_429_rate_limit(client: TestClient) -> None:
    # test_settings configures rate_limit_auth_per_minute = 5
    for _ in range(5):
        r = client.post(
            "/login",
            json={"email": "nobody@example.com", "password": "wrongpassword"},
        )
        assert r.status_code == 401
        assert r.json()["detail"] == "Invalid email or password"

    blocked = client.post(
        "/login",
        json={"email": "nobody@example.com", "password": "wrongpassword"},
    )
    assert blocked.status_code == 429
    assert "Retry-After" in blocked.headers


def test_websocket_receives_notification_and_refresh(client: TestClient) -> None:
    token, user_id = _register_and_login(client, "wsuser@example.com", "WsUser")

    with client.websocket_connect(f"/ws?token={token}") as ws:
        hello = ws.receive_json()
        assert hello == {"type": "connected", "user_id": user_id}

        ws.send_text("ping")
        assert ws.receive_json() == {"type": "pong"}

        # Trigger upload while connected -> receives notification & refresh messages
        jpg = make_test_image("JPEG")
        up = client.post(
            "/upload",
            headers={"Authorization": f"Bearer {token}"},
            files=[("files", ("clean_ws.jpg", jpg, "image/jpeg"))],
        )
        assert up.status_code == 200

        received_types = [ws.receive_json()["type"] for _ in range(3)]
        assert "notification" in received_types
        assert "refresh" in received_types


def test_rekognition_error_fails_safe_to_pending(client: TestClient) -> None:
    token, _ = _register_and_login(client, "erruser@example.com", "ErrUser")
    jpg = make_test_image("JPEG")
    up = client.post(
        "/upload",
        headers={"Authorization": f"Bearer {token}"},
        files=[("files", ("error_outage.jpg", jpg, "image/jpeg"))],
    )
    assert up.status_code == 200
    img = up.json()["results"][0]["image"]
    assert img["status"] == "pending"
    assert img["decision_reason"] == "moderation service unavailable"


def test_moderator_reject_and_delete_rbac_and_filters(client: TestClient) -> None:
    user_token, user_id = _register_and_login(client, "owner@example.com", "OwnerUser")
    mod_token, mod_id = _register_and_login(client, "mod2@example.com", "ModTwo")

    admin_login = client.post(
        "/login",
        json={"email": "admin@example.com", "password": "AdminPassword123!"},
    )
    assert admin_login.status_code == 200
    admin_token = admin_login.json()["access_token"]

    client.put(
        f"/users/{mod_id}/role",
        headers={"Authorization": f"Bearer {admin_token}"},
        json={"role": "moderator"},
    )

    jpg = make_test_image("JPEG")
    up = client.post(
        "/upload",
        headers={"Authorization": f"Bearer {user_token}"},
        files=[("files", ("borderline_pic.jpg", jpg, "image/jpeg"))],
    )
    assert up.status_code == 200
    image_id = up.json()["results"][0]["image"]["image_id"]

    # Moderator can reject
    rej = client.put(
        f"/reject/{image_id}",
        headers={"Authorization": f"Bearer {mod_token}"},
        json={"reason": "Policy violation"},
    )
    assert rej.status_code == 200
    assert rej.json()["status"] == "rejected"

    # Moderator cannot delete another user's image (403), only admin or owner can
    mod_del = client.delete(
        f"/image/{image_id}",
        headers={"Authorization": f"Bearer {mod_token}"},
    )
    assert mod_del.status_code == 403

    # Staff filter queries (status, user, label, date range)
    filtered = client.get(
        f"/images?status=rejected&user={user_id}&label=Suggestive&date_from=2020-01-01",
        headers={"Authorization": f"Bearer {mod_token}"},
    )
    assert filtered.status_code == 200
    assert filtered.json()["total"] == 1

    # Admin can delete any image
    admin_del = client.delete(
        f"/image/{image_id}",
        headers={"Authorization": f"Bearer {admin_token}"},
    )
    assert admin_del.status_code == 200

