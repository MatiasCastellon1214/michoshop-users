from fastapi.testclient import TestClient
from sqlmodel import Session

from app.db.config import database
from app.models.users.User import User


def _register(client: TestClient, username: str, suffix: int = 0) -> dict:
    r = client.post(
        "/users",
        json={
            "username": username,
            "email": f"{username}{suffix}@example.com",
            "password": "testpass123",
        },
    )
    assert r.status_code == 201, r.text
    return r.json()


def _token(client: TestClient, username: str) -> str:
    r = client.post(
        "/auth/token",
        data={"username": username, "password": "testpass123"},
        headers={"Content-Type": "application/x-www-form-urlencoded"},
    )
    assert r.status_code == 200, r.text
    return r.json()["access_token"]


def _auth_headers(token: str) -> dict[str, str]:
    return {"Authorization": f"Bearer {token}"}


def test_health(client: TestClient):
    r = client.get("/health")
    assert r.status_code == 200
    assert r.json()["status"] == "ok"


def test_ready(client: TestClient):
    r = client.get("/ready")
    assert r.status_code == 200
    assert r.json()["database"] == "ok"


def test_register_login_and_get_profile(client: TestClient):
    body = _register(client, "alice")
    uid = body["id"]

    r = client.get(f"/users/{uid}", headers=_auth_headers(_token(client, "alice")))
    assert r.status_code == 200
    assert r.json()["username"] == "alice"


def test_get_users_me(client: TestClient):
    _register(client, "meuser")
    token = _token(client, "meuser")
    r = client.get("/users/me", headers=_auth_headers(token))
    assert r.status_code == 200
    data = r.json()
    assert data["username"] == "meuser"
    assert "password" not in data


def test_non_admin_cannot_patch_privileged_fields(client: TestClient):
    u = _register(client, "norole")
    token = _token(client, "norole")
    r = client.patch(
        f"/users/{u['id']}",
        headers=_auth_headers(token),
        json={"is_admin": True},
    )
    assert r.status_code == 403
    r2 = client.patch(
        f"/users/{u['id']}",
        headers=_auth_headers(token),
        json={"is_active": False},
    )
    assert r2.status_code == 403


def test_admin_can_patch_is_admin_on_other_user(client: TestClient):
    admin = _register(client, "superpatch")
    target = _register(client, "targetpatch")
    with Session(database.engine) as session:
        row = session.get(User, admin["id"])
        assert row is not None
        row.is_admin = True
        session.add(row)
        session.commit()

    token = _token(client, "superpatch")
    r = client.patch(
        f"/users/{target['id']}",
        headers=_auth_headers(token),
        json={"is_admin": True},
    )
    assert r.status_code == 200
    assert r.json()["is_admin"] is True


def test_duplicate_username(client: TestClient):
    _register(client, "dupuser")
    r = client.post(
        "/users",
        json={
            "username": "dupuser",
            "email": "other@example.com",
            "password": "testpass123",
        },
    )
    assert r.status_code == 409


def test_login_invalid_credentials(client: TestClient):
    _register(client, "bob")
    r = client.post(
        "/auth/token",
        data={"username": "bob", "password": "wrongpassword"},
        headers={"Content-Type": "application/x-www-form-urlencoded"},
    )
    assert r.status_code == 401


def test_get_user_requires_auth(client: TestClient):
    u = _register(client, "carol")
    r = client.get(f"/users/{u['id']}")
    assert r.status_code == 401


def test_get_other_user_forbidden(client: TestClient):
    _register(client, "usera")
    b = _register(client, "userb")
    token_a = _token(client, "usera")
    r = client.get(f"/users/{b['id']}", headers=_auth_headers(token_a))
    assert r.status_code == 403


def test_list_users_requires_admin(client: TestClient):
    _register(client, "regular")
    token = _token(client, "regular")
    r = client.get("/users", headers=_auth_headers(token))
    assert r.status_code == 403


def test_list_users_admin_ok(client: TestClient):
    admin = _register(client, "adminuser")
    with Session(database.engine) as session:
        user = session.get(User, admin["id"])
        assert user is not None
        user.is_admin = True
        session.add(user)
        session.commit()

    token = _token(client, "adminuser")
    r = client.get("/users", headers=_auth_headers(token))
    assert r.status_code == 200
    assert isinstance(r.json(), list)
    assert len(r.json()) >= 1


def test_delete_user_self(client: TestClient):
    u = _register(client, "deleter")
    uid = u["id"]
    token = _token(client, "deleter")
    r = client.delete(f"/users/{uid}", headers=_auth_headers(token))
    assert r.status_code == 204
    r2 = client.get(f"/users/{uid}", headers=_auth_headers(token))
    assert r2.status_code == 401
