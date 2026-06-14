import os
os.environ["DATABASE_URL"] = "sqlite:///./test_gymflow.db"
os.environ["JWT_SECRET_KEY"] = "test-secret"

from fastapi.testclient import TestClient

from app import seed
from app.core.database import Base, engine
from app.main import app


def setup_module():
    Base.metadata.drop_all(bind=engine)
    Base.metadata.create_all(bind=engine)
    seed.run()


client = TestClient(app)


def token(email="owner@gymflow.example.com"):
    response = client.post("/api/v1/auth/login", json={"email": email, "password": "password123"})
    assert response.status_code == 200, response.text
    return response.json()["access_token"]


def headers(email="owner@gymflow.example.com"):
    return {"Authorization": f"Bearer {token(email)}"}


def test_login_and_me():
    response = client.get("/api/v1/auth/me", headers=headers())
    assert response.status_code == 200
    assert response.json()["role"]["name"] == "gym_owner"


def test_dashboard_summary():
    response = client.get("/api/v1/dashboard/summary", headers=headers())
    assert response.status_code == 200
    body = response.json()
    assert body["total_members"] >= 3
    assert "revenue" in body


def test_member_crud_and_search():
    payload = {
        "name": "Test Member",
        "mobile_number": "+91 99999 00000",
        "email": "test.member@example.com",
        "address": "Test Address",
        "emergency_contact": "+91 90000 00001",
        "join_date": "2026-06-14",
        "status": "active",
    }
    created = client.post("/api/v1/members", json=payload, headers=headers())
    assert created.status_code == 201, created.text
    member_id = created.json()["id"]
    searched = client.get("/api/v1/members?q=Test", headers=headers())
    assert any(row["id"] == member_id for row in searched.json())
    updated = client.put(f"/api/v1/members/{member_id}", json={"status": "inactive"}, headers=headers())
    assert updated.json()["status"] == "inactive"


def test_attendance_qr_flow():
    members = client.get("/api/v1/members", headers=headers()).json()
    qr_token = members[0]["qr_token"]
    check_in = client.post("/api/v1/attendance/check-in", json={"qr_token": qr_token}, headers=headers())
    assert check_in.status_code == 201
    check_out = client.post("/api/v1/attendance/check-out", json={"attendance_id": check_in.json()["id"]}, headers=headers())
    assert check_out.status_code == 200
    assert check_out.json()["duration_minutes"] >= 1


def test_rbac_blocks_member_from_member_list():
    response = client.get("/api/v1/members", headers=headers("member@gymflow.example.com"))
    assert response.status_code == 403
