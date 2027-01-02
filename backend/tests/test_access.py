"""Exercise real auth, SQLite and file handling with offline RAG substitutes."""
import os
import secrets
import subprocess
import sys
from pathlib import Path

import pytest
import jwt
from sqlalchemy import create_engine, text


def change_role(email, role):
    from app.core.database import SessionLocal
    from app.models.user import User
    with SessionLocal() as db:
        user = db.query(User).filter_by(email=email).one()
        user.role = role
        db.commit()


def test_migration_is_idempotent(client):
    from app.manage_access import migrate_roles
    legacy = create_engine("sqlite://")
    with legacy.begin() as conn:
        conn.execute(text("CREATE TABLE users (id INTEGER PRIMARY KEY, name TEXT)"))
        conn.execute(text("INSERT INTO users VALUES (1, 'original')"))
    migrate_roles(legacy)
    with legacy.begin() as conn:
        assert conn.execute(text("SELECT name,role FROM users")).one() == ("original", "employee")
        conn.execute(text("INSERT INTO users (id) VALUES (2)"))
        conn.execute(text("UPDATE users SET role='admin' WHERE id=1"))
    migrate_roles(legacy)
    with legacy.connect() as conn:
        assert conn.execute(text("SELECT role FROM users ORDER BY id")).scalars().all() == ["admin", "pending"]


@pytest.mark.parametrize("key", ["", "short", "REPLACE_WITH_A_RANDOM_LOCAL_SECRET"])
def test_configuration_fails_closed(key):
    env = dict(os.environ, SECRET_KEY=key, PYTHON_DOTENV_DISABLED="1")
    if not key:
        del env["SECRET_KEY"]
    result = subprocess.run([sys.executable, "-B", "-c", "import app.core.config"],
                            cwd=Path(__file__).resolve().parents[1], env=env, capture_output=True)
    assert result.returncode and b"Set SECRET_KEY" in result.stderr


@pytest.mark.parametrize("method,path,data", [
    ("GET", "/api/documents/", {}),
    ("DELETE", "/api/documents/1", {}),
    ("POST", "/api/upload/", {"files": {"file": ("test.txt", b"test")}}),
    ("POST", "/api/chat/", {"json": {"question": "hi"}}),
])
@pytest.mark.parametrize("headers", [{}, {"Authorization": "Bearer invalid"}])
def test_requires_bearer(client, method, path, data, headers):
    response = client.request(method, path, headers=headers, **data)
    assert response.status_code == 401
    assert response.headers["www-authenticate"] == "Bearer"


def test_account_lifecycle(client):
    from app.core.config import SECRET_KEY
    from app.core.database import SessionLocal
    from app.models.user import User
    profile = {"email": "demo@example.com", "name": "Demo", "password": secrets.token_urlsafe()}
    signup = "/api/auth/register"
    login = "/api/auth/login"
    assert client.post(signup, json=dict(profile, role="admin")).status_code == 422
    for password in ("short", "a" * 73):
        result = client.post(signup, json=dict(profile, password=password))
        assert result.status_code == 422 and password not in result.text
    result = client.post(signup, json=profile)
    assert result.status_code == 200 and result.json()["role"] == "pending"
    assert "password" not in result.json()
    assert client.post(signup, json=profile).status_code == 400
    assert client.post(login, json=profile).status_code == 403
    assert client.post(login, json=dict(profile, password="wrong")).status_code == 401
    change_role(profile["email"], "employee")
    response = client.post(login, json=profile)
    assert response.headers["cache-control"] == "no-store"
    session = response.json()
    assert session["user"]["role"] == "employee" and "password" not in session["user"]
    headers = {"Authorization": "Bearer " + session["access_token"]}
    docs = "/api/documents/"
    claims = jwt.decode(session["access_token"], SECRET_KEY, algorithms=["HS256"])
    for payload, key in [(dict(claims, exp=1), SECRET_KEY), (claims, secrets.token_urlsafe()),
                         (dict(claims, sub="999999"), SECRET_KEY),
                         ({"sub": claims["sub"], "email": claims["email"]}, SECRET_KEY)]:
        token = jwt.encode(payload, key, algorithm="HS256")
        assert client.get(docs, headers={"Authorization": "Bearer " + token}).status_code == 401
    assert client.get(docs, headers=headers).status_code == 200
    assert client.post("/api/chat/", headers=headers, json={"question": "hi"}).status_code == 200
    files = {"file": ("example.txt", b"demo")}
    assert client.post("/api/upload/", headers=headers, files=files).status_code == 403
    assert not any(Path("uploads").glob("*.txt"))
    change_role(profile["email"], "admin")
    result = client.post("/api/upload/", headers=headers, files=files)
    assert result.status_code == 200
    path = docs + str(result.json()["id"])
    change_role(profile["email"], "employee")
    assert client.delete(path, headers=headers).status_code == 403
    assert any(Path("uploads").glob("*.txt"))
    change_role(profile["email"], "admin")
    assert client.delete(path, headers=headers).status_code == 200
    assert not any(Path("uploads").glob("*.txt"))
    change_role(profile["email"], "pending")
    assert client.get(docs, headers=headers).status_code == 403
    with SessionLocal() as db:
        db.query(User).filter_by(email=profile["email"]).delete()
        db.commit()
    assert client.get(docs, headers=headers).status_code == 401


def test_google_approval(client, monkeypatch):
    from app.services.auth_service import id_token
    identity = {"email": "google@example.com", "email_verified": False}
    monkeypatch.setattr(id_token, "verify_oauth2_token", lambda *args: identity)
    url = "/api/auth/google"
    data = {"credential": "synthetic"}
    assert client.post(url, json=data).status_code == 401
    identity["email_verified"] = True
    assert client.post(url, json=data).status_code == 403
    change_role(identity["email"], "employee")
    assert client.post(url, json=data).json()["user"]["role"] == "employee"
    assert client.post("/api/auth/login", json={
        "email": identity["email"], "password": "GOOGLE_ACCOUNT"
    }).status_code == 401


def test_existing_bcrypt_account(client, monkeypatch):
    import bcrypt
    from app.core.database import SessionLocal
    from app.models.user import User
    from app.services.auth_service import id_token

    password = secrets.token_urlsafe()
    email = "legacy@example.com"
    stored = bcrypt.hashpw(password.encode(), bcrypt.gensalt(prefix=b"2a")).decode()
    with SessionLocal() as db:
        db.add(User(name="Legacy", email=email, password=stored, role="employee"))
        db.commit()
    result = client.post("/api/auth/login", json={"email": email, "password": password})
    assert result.status_code == 200
    assert stored not in result.text
    monkeypatch.setattr(id_token, "verify_oauth2_token", lambda *args: {
        "email": email, "email_verified": True
    })
    assert client.post("/api/auth/google", json={"credential": "synthetic"}).status_code == 401


def test_local_approval_cli(client, monkeypatch):
    from app.manage_access import main
    data = {"name": "Local", "email": "local@example.com", "password": secrets.token_urlsafe()}
    assert client.post("/api/auth/register", json=data).status_code == 200
    monkeypatch.setattr(sys, "argv", ["manage_access", data["email"], "admin"])
    main()
    result = client.post("/api/auth/login", json=data)
    assert result.json()["user"]["role"] == "admin"
