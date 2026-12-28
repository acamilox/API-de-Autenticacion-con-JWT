import os
import secrets
import tempfile

from fastapi.testclient import TestClient

tmp = tempfile.TemporaryDirectory()
os.environ["DATABASE_URL"] = os.getenv("TEST_DATABASE_URL") or f"sqlite:///{tmp.name}/test.db"
os.environ["JWT_SECRET"] = secrets.token_hex(32)

import main

client = TestClient(main.app, follow_redirects=False)


def test_roles():
    name = secrets.token_hex(8)
    data = {"username": name, "password": secrets.token_hex(12)}
    assert client.post("/register", json=dict(data, role="admin")).status_code == 422
    assert client.post("/register", json=data).status_code == 201
    assert client.post("/register", json=data).status_code == 409
    token = client.post("/login", json=data).json()["access_token"]
    headers = {"Authorization": f"Bearer {token}"}
    assert client.get("/me", headers=headers).json()["role"] == "user"
    assert client.get("/admin/users", headers=headers).status_code == 403
    with main.engine.begin() as db:
        db.execute(main.users.update().where(main.users.c.username == name).values(role="admin"))
    assert name in client.get("/admin/users", headers=headers).json()


def test_expired():
    token = main.jwt.encode({"sub": "demo", "exp": 1}, main.secret, algorithm="HS256")
    assert client.get("/me", headers={"Authorization": f"Bearer {token}"}).status_code == 401
