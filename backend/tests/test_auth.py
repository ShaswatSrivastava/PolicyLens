"""Authentication, JWT protection, and password security tests."""

from app.models.user import User


def test_register_login_and_protected_me(client, db_session):
    reg_payload = {
        "name": "Priya Verma",
        "email": "priya@example.com",
        "password": "StrongPassword@123",
        "preferred_language": "hi",
    }
    resp = client.post("/api/auth/register", json=reg_payload)
    assert resp.status_code == 201, resp.text
    data = resp.json()
    assert "access_token" in data
    assert data["user"]["email"] == "priya@example.com"
    assert data["user"]["preferred_language"] == "hi"

    # Ensure password was never stored in plaintext
    db_user = db_session.query(User).filter(User.email == "priya@example.com").first()
    assert db_user is not None
    assert db_user.hashed_password != "StrongPassword@123"
    assert db_user.hashed_password.startswith("$2")

    # Login works
    login_resp = client.post(
        "/api/auth/login",
        json={"email": "priya@example.com", "password": "StrongPassword@123"},
    )
    assert login_resp.status_code == 200
    token = login_resp.json()["access_token"]

    # Protected /me endpoint fails without token, passes with token
    unauth = client.get("/api/auth/me")
    assert unauth.status_code == 401

    me_resp = client.get("/api/auth/me", headers={"Authorization": f"Bearer {token}"})
    assert me_resp.status_code == 200
    assert me_resp.json()["name"] == "Priya Verma"

    # Bad password rejected
    bad_login = client.post(
        "/api/auth/login",
        json={"email": "priya@example.com", "password": "WrongPassword"},
    )
    assert bad_login.status_code == 401
