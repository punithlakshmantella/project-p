"""Full end-to-end moto integration tests for the moderation pipeline and APIs."""

from fastapi.testclient import TestClient

from tests.conftest import make_test_image


def _auth_headers(token: str) -> dict[str, str]:
    return {"Authorization": f"Bearer {token}"}


def test_full_moderation_pipeline_flow(client: TestClient) -> None:
    # 1. Health check
    health = client.get("/health")
    assert health.status_code == 200
    assert health.json()["status"] == "ok"

    # 2. Register a regular user
    reg = client.post(
        "/register",
        json={
            "email": "alice@example.com",
            "username": "Alice",
            "password": "Password123!",
        },
    )
    assert reg.status_code == 201
    user_data = reg.json()
    assert user_data["user"]["role"] == "user"
    alice_token = user_data["access_token"]
    alice_id = user_data["user"]["user_id"]

    # Update profile
    me_upd = client.put(
        "/me",
        headers=_auth_headers(alice_token),
        json={"username": "AliceUpdated"},
    )
    assert me_upd.status_code == 200
    assert me_upd.json()["username"] == "AliceUpdated"

    # 3. Upload 3 files triggering rejected / pending / approved in MODERATION_MOCK
    img_jpg = make_test_image("JPEG")
    img_png = make_test_image("PNG")
    img_webp = make_test_image("WEBP")

    upload_resp = client.post(
        "/upload",
        headers=_auth_headers(alice_token),
        files=[
            ("files", ("explicit_unsafe.jpg", img_jpg, "image/jpeg")),
            ("files", ("review_pending.png", img_png, "image/png")),
            ("files", ("clean_sunset.webp", img_webp, "image/webp")),
        ],
    )
    assert upload_resp.status_code == 200
    body = upload_resp.json()
    assert body["total"] == 3
    assert body["succeeded"] == 3
    assert body["failed"] == 0

    by_name = {r["filename"]: r["image"] for r in body["results"]}
    rejected_img = by_name["explicit_unsafe.jpg"]
    pending_img = by_name["review_pending.png"]
    approved_img = by_name["clean_sunset.webp"]

    assert rejected_img["status"] == "rejected"
    assert pending_img["status"] == "pending"
    assert approved_img["status"] == "approved"
    assert "X-Amz-" in approved_img["image_url"] or "Signature=" in approved_img["image_url"]
    assert "s3_key" not in approved_img

    # 4. Regular user cannot approve (403)
    forbidden = client.put(
        f"/approve/{pending_img['image_id']}",
        headers=_auth_headers(alice_token),
        json={"reason": "Trying to self-approve"},
    )
    assert forbidden.status_code == 403

    # 5. Admin logs in, promotes a second user to moderator, and moderator approves
    mod_reg = client.post(
        "/register",
        json={"email": "mod@example.com", "username": "Mod", "password": "Password123!"},
    )
    assert mod_reg.status_code == 201
    mod_id = mod_reg.json()["user"]["user_id"]
    mod_token = mod_reg.json()["access_token"]

    admin_login = client.post(
        "/login",
        json={"email": "admin@example.com", "password": "AdminPassword123!"},
    )
    assert admin_login.status_code == 200
    admin_token = admin_login.json()["access_token"]

    # Admin lists users and promotes Mod -> moderator
    users_list = client.get("/users", headers=_auth_headers(admin_token))
    assert users_list.status_code == 200
    assert any(u["email"] == "mod@example.com" for u in users_list.json())

    role_chg = client.put(
        f"/users/{mod_id}/role",
        headers=_auth_headers(admin_token),
        json={"role": "moderator"},
    )
    assert role_chg.status_code == 200
    assert role_chg.json()["role"] == "moderator"

    # Mod's existing JWT works immediately because get_current_user re-fetches from DynamoDB
    approve_resp = client.put(
        f"/approve/{pending_img['image_id']}",
        headers=_auth_headers(mod_token),
        json={"reason": "Verified safe artwork"},
    )
    assert approve_resp.status_code == 200
    assert approve_resp.json()["status"] == "approved"
    assert approve_resp.json()["reviewed_by"] == "mod@example.com"

    # 6. Dashboard counts & analytics reflect updated state (2 approved, 1 rejected, 0 pending)
    dash = client.get("/dashboard", headers=_auth_headers(alice_token))
    assert dash.status_code == 200
    dash_json = dash.json()
    assert dash_json["total"] == 3
    assert dash_json["approved"] == 2
    assert dash_json["rejected"] == 1
    assert dash_json["pending"] == 0

    analytics = client.get("/analytics", headers=_auth_headers(alice_token))
    assert analytics.status_code == 200
    assert analytics.json()["status_breakdown"] == {"approved": 2, "rejected": 1, "pending": 0}
    assert len(analytics.json()["top_labels"]) >= 1

    # 7. Tags + Search + PDF report
    tag_resp = client.put(
        f"/image/{approved_img['image_id']}/tags",
        headers=_auth_headers(alice_token),
        json={"tags": ["nature", "hero-banner"]},
    )
    assert tag_resp.status_code == 200
    assert tag_resp.json()["tags"] == ["nature", "hero-banner"]

    search_tag = client.get("/images?q=hero-banner", headers=_auth_headers(alice_token))
    assert search_tag.status_code == 200
    assert search_tag.json()["total"] == 1

    search_label = client.get("/images?q=Suggestive", headers=_auth_headers(alice_token))
    assert search_label.status_code == 200
    assert search_label.json()["total"] == 2  # rejected had Suggestive + pending had Suggestive

    pdf_resp = client.get(
        f"/image/{approved_img['image_id']}/report",
        headers=_auth_headers(alice_token),
    )
    assert pdf_resp.status_code == 200
    assert pdf_resp.headers["content-type"] == "application/pdf"
    assert pdf_resp.content.startswith(b"%PDF-")

    # 8. Bulk action by moderator
    bulk_resp = client.put(
        "/bulk",
        headers=_auth_headers(mod_token),
        json={
            "image_ids": [rejected_img["image_id"]],
            "action": "approve",
            "reason": "Bulk override",
        },
    )
    assert bulk_resp.status_code == 200
    assert bulk_resp.json()["updated"] == 1

    # 9. Notifications check & mark read
    notifs = client.get("/notifications", headers=_auth_headers(alice_token))
    assert notifs.status_code == 200
    assert notifs.json()["unread_count"] >= 4
    mark_read = client.put("/notifications/read", headers=_auth_headers(alice_token))
    assert mark_read.status_code == 200
    assert mark_read.json()["updated"] >= 4

    # 10. Delete one image
    del_resp = client.delete(
        f"/image/{rejected_img['image_id']}",
        headers=_auth_headers(alice_token),
    )
    assert del_resp.status_code == 200

    gone = client.get(
        f"/image/{rejected_img['image_id']}",
        headers=_auth_headers(alice_token),
    )
    assert gone.status_code == 404

    # 11. Admin inspects audit log entries
    audit_resp = client.get("/audit", headers=_auth_headers(admin_token))
    assert audit_resp.status_code == 200
    events = {e["event"] for e in audit_resp.json()["items"]}
    assert {"register", "login", "upload", "approval", "delete", "role_change"}.issubset(events)
    assert alice_id
