"""A user from gym B gets 404 for every gym A resource, on every endpoint that takes an id.

B1 was a cross-tenant write on POST /notifications; these tests keep that class of bug from coming back.
"""

import pytest

API = "/api/v1"


@pytest.fixture(scope="module")
def gym_a_ids(client, auth):
    h = auth()
    member = client.get(f"{API}/members?q=Neha", headers=h).json()[0]
    plan = client.get(f"{API}/membership-plans", headers=h).json()[0]
    attendance = client.post(f"{API}/attendance/check-in", headers=h, json={"qr_token": member["qr_token"]}).json()
    membership = client.get(f"{API}/memberships", headers=h).json()[0]
    notification = client.get(f"{API}/notifications", headers=h).json()[0]
    food = client.get(f"{API}/nutrition/foods?q=roti", headers=h).json()[0]
    log = client.post(f"{API}/nutrition/logs", headers=h, json={"member_id": member["id"], "food_id": food["id"], "grams": "80"}).json()
    exercise = client.get(f"{API}/strength/exercises?muscle=chest", headers=h).json()[0]
    wset = client.post(f"{API}/strength/sets", headers=h, json={"member_id": member["id"], "exercise_id": exercise["id"], "weight_kg": "20", "reps": 8}).json()[0]
    return {"member": member, "plan": plan, "attendance": attendance, "membership": membership, "notification": notification, "log": log, "set": wset}


def test_b1_cannot_notify_other_gyms_member(client, gym_a_ids, gym_b):
    r = client.post(f"{API}/notifications", headers=gym_b["headers"], json={"member_id": gym_a_ids["member"]["id"], "notification_type": "x", "title": "x", "message": "x"})
    assert r.status_code == 404


def test_reads_are_isolated(client, gym_a_ids, gym_b):
    h = gym_b["headers"]
    a_member = gym_a_ids["member"]["id"]
    assert client.get(f"{API}/members/{a_member}", headers=h).status_code == 404
    assert client.get(f"{API}/members/{a_member}/qr.svg", headers=h).status_code == 404
    assert all(m["gym_id"] == gym_b["gym"]["id"] for m in client.get(f"{API}/members", headers=h).json())
    assert client.get(f"{API}/memberships?member_id={a_member}", headers=h).json() == []
    assert client.get(f"{API}/payments/history?member_id={a_member}", headers=h).json() == []
    assert client.get(f"{API}/attendance?member_id={a_member}", headers=h).status_code == 404
    assert client.get(f"{API}/nutrition/day?member_id={a_member}", headers=h).status_code == 404
    assert client.get(f"{API}/strength/progress?member_id={a_member}", headers=h).status_code == 404
    assert client.get(f"{API}/strength/sets?member_id={a_member}", headers=h).status_code == 404
    assert client.get(f"{API}/payments/upi-link?member_id={a_member}&amount=10", headers=h).status_code == 404


def test_writes_are_isolated(client, gym_a_ids, gym_b):
    h = gym_b["headers"]
    a_member = gym_a_ids["member"]["id"]
    b_member = gym_b["member"]["id"]
    assert client.put(f"{API}/members/{a_member}", headers=h, json={"name": "hacked"}).status_code == 404
    assert client.delete(f"{API}/members/{a_member}", headers=h).status_code == 404
    assert client.post(f"{API}/memberships", headers=h, json={"member_id": b_member, "plan_id": gym_a_ids["plan"]["id"], "start_date": "2026-12-01"}).status_code == 404
    assert client.post(f"{API}/memberships", headers=h, json={"member_id": a_member, "plan_id": gym_a_ids["plan"]["id"], "start_date": "2026-12-01"}).status_code == 404
    assert client.post(f"{API}/attendance/check-in", headers=h, json={"qr_token": gym_a_ids["member"]["qr_token"]}).status_code == 404
    assert client.post(f"{API}/attendance/check-out", headers=h, json={"attendance_id": gym_a_ids["attendance"]["id"]}).status_code == 404
    assert client.post(f"{API}/payments", headers=h, json={"member_id": a_member, "amount": "1", "paid_amount": "1", "payment_date": "2026-12-01", "payment_method": "cash"}).status_code == 404
    assert client.post(f"{API}/payments", headers=h, json={"member_id": b_member, "membership_id": gym_a_ids["membership"]["id"], "amount": "1", "paid_amount": "1", "payment_date": "2026-12-01", "payment_method": "cash"}).status_code == 404
    assert client.patch(f"{API}/notifications/{gym_a_ids['notification']['id']}", headers=h, json={"status": "sent"}).status_code == 404
    assert client.patch(f"{API}/nutrition/logs/{gym_a_ids['log']['id']}", headers=h, json={"grams": "1"}).status_code == 404
    assert client.delete(f"{API}/nutrition/logs/{gym_a_ids['log']['id']}", headers=h).status_code == 404
    assert client.delete(f"{API}/strength/sets/{gym_a_ids['set']['id']}", headers=h).status_code == 404
    assert client.post(f"{API}/nutrition/logs", headers=h, json={"member_id": a_member, "food_id": gym_a_ids["log"]["food_id"], "grams": "10"}).status_code == 404


def test_custom_catalogue_items_stay_in_their_gym(client, auth, gym_b):
    food = client.post(f"{API}/nutrition/foods", headers=auth(), json={"name": "Demo gym special laddoo", "kcal_per_100g": "420", "serving_name": "piece", "serving_grams": "40"})
    assert food.status_code == 201, food.text
    names_b = [f["name"] for f in client.get(f"{API}/nutrition/foods?q=laddoo", headers=gym_b["headers"]).json()]
    assert "Demo gym special laddoo" not in names_b
    r = client.post(f"{API}/nutrition/logs", headers=gym_b["headers"], json={"member_id": gym_b["member"]["id"], "food_id": food.json()["id"]})
    assert r.status_code == 404


def test_member_cannot_read_another_member(client, auth, gym_a_ids):
    member = auth("member@gymflow.example.com")
    rohan = client.get(f"{API}/members?q=Rohan", headers=auth()).json()[0]
    assert client.get(f"{API}/nutrition/day?member_id={rohan['id']}", headers=member).status_code == 404
    assert client.get(f"{API}/strength/progress?member_id={rohan['id']}", headers=member).status_code == 404
