from uuid import uuid4

import pytest

ROOT = "/api/dashboard/"


@pytest.fixture
def users(client):
    from app.core.database import SessionLocal
    from app.core.security import create_access_token
    from app.models.user import User

    def account(role):
        with SessionLocal() as db:
            row = User(name=role, email=uuid4().hex + "@example.org", password="disabled", role=role)
            db.add(row)
            db.commit()
            token = create_access_token(row) if role != "pending" else ""
            return row.id, {"Authorization": "Bearer " + token}

    return account("admin"), account("employee"), account("pending")


def test_dashboard_access(client, users):
    (admin_id, admin), (employee_id, employee), (pending_id, _) = users
    url = ROOT + "users"
    target = url + "/" + str(pending_id)

    def change(headers, role, path=target):
        return client.patch(path, headers=headers, json={"role": role}).status_code

    assert client.get(ROOT).status_code == 401
    assert client.get(url).status_code == change({}, "employee") == 401
    assert client.get(url, headers=employee).status_code == change(employee, "admin") == 403
    accounts = client.get(url, headers=admin).json()
    assert all(set(row) == {"id", "name", "email", "role", "self"} for row in accounts)
    assert [row["id"] for row in accounts if row["self"]] == [admin_id]
    assert change(admin, "owner") == 422
    assert change(admin, "pending", url + "/" + str(admin_id)) == 409
    assert change(admin, "employee", url + "/-1") == 404
    before = client.get(ROOT, headers=admin).json()["users"]
    assert change(admin, "employee") == 204
    assert client.get(ROOT, headers=admin).json()["users"] == before + 1
    path = url + "/" + str(employee_id)
    assert change(admin, "admin", path) == 204
    assert client.get(url, headers=employee).status_code == 200
    assert change(admin, "pending", path) == 204
    assert client.get(ROOT, headers=employee).status_code == 403
    assert change(employee, "admin") == 403


def test_dashboard_activity(client, users):
    from app.core.database import SessionLocal
    from app.models.chat import Turn
    from app.models.user import User

    (_, admin), (owner, employee), _ = users
    with SessionLocal() as db:
        db.add(Turn(owner=owner, email=db.get(User, owner).email, conversation_id="old",
                    question="private", answer="legacy", citations=[], dependencies={}))
        db.commit()

    def stats(headers):
        response = client.get(ROOT, headers=headers)
        assert response.status_code == 200 and "private" not in response.text
        return response.json()

    old = stats(employee)
    assert old["queries"] == 1 and old["average_ms"] is None and old["recent"] == []
    before = stats(admin)
    assert before["documents"] == len(client.get("/api/documents/", headers=admin).json())
    for headers in (employee, admin):
        assert client.post("/api/chat/", headers=headers, json={"question": "hi"}).status_code == 200
    personal = stats(employee)
    assert personal["queries"] == 2 and personal["measured"] == 1
    assert len(personal["recent"]) == 1
    assert personal["average_ms"] == personal["recent"][0]["ms"] > 0
    assert stats(admin)["queries"] == before["queries"] + 2
