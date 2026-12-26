"""Public website (demo requests) and app support (version check, push devices)."""

API = "/api/v1"
LEAD = {"name": "Vikas Gupta", "gym_name": "Iron Paradise", "city": "Shahjahanpur", "phone": "+91 98765 12345", "members": 120, "message": "Call after 4 pm"}


def test_meta_tells_apps_the_minimum_version(client):
    r = client.get(f"{API}/public/meta")
    assert r.status_code == 200
    assert set(r.json()) == {"api_version", "min_app_version", "latest_app_version", "platform_name", "pricing_enabled", "signup_enabled"}


def test_website_demo_request_reaches_the_admin(client, auth):
    assert client.post(f"{API}/public/leads", json=LEAD).status_code == 201
    admin = auth("admin@gymflow.example.com")
    leads = client.get(f"{API}/leads", headers=admin).json()
    lead = next(item for item in leads if item["gym_name"] == "Iron Paradise")
    assert lead["status"] == "new"
    assert client.patch(f"{API}/leads/{lead['id']}", headers=admin, json={"status": "contacted"}).json()["status"] == "contacted"
    assert client.get(f"{API}/leads", headers=auth()).status_code == 403  # gym owners can't see other people's leads


def test_bots_and_floods_are_dropped(client, auth):
    bot = client.post(f"{API}/public/leads", json={**LEAD, "gym_name": "Bot Gym", "website": "http://spam.example"})
    assert bot.status_code == 201  # looks accepted, so the bot learns nothing
    names = [item["gym_name"] for item in client.get(f"{API}/leads", headers=auth("admin@gymflow.example.com")).json()]
    assert "Bot Gym" not in names
    codes = [client.post(f"{API}/public/leads", json={**LEAD, "gym_name": f"Flood {i}"}).status_code for i in range(6)]
    assert codes[-1] == 429
    assert client.post(f"{API}/public/leads", json={**LEAD, "phone": "call me"}).status_code in (422, 429)


def test_apps_register_push_devices(client, auth):
    h = auth("member@gymflow.example.com")
    body = {"platform": "android", "push_token": "fcm-token-abcdefghijkl", "app_version": "1.0.0"}
    first = client.post(f"{API}/me/devices", headers=h, json=body)
    assert first.status_code == 201
    again = client.post(f"{API}/me/devices", headers=h, json={**body, "app_version": "1.0.1"}).json()
    assert again["id"] == first.json()["id"] and again["app_version"] == "1.0.1"  # same phone, one row
    assert client.delete(f"{API}/me/devices/{again['id']}", headers=auth("trainer@gymflow.example.com")).status_code == 404
    assert client.delete(f"{API}/me/devices/{again['id']}", headers=h).status_code == 204


def test_times_are_sent_as_utc():
    """SQLite drops the zone; responses must still say UTC so browsers show local time right."""
    from app.schemas import LeadOut

    out = LeadOut.model_validate(
        {"id": "x", "name": "Test", "gym_name": "Gym", "city": "Satna", "phone": "9000000001", "email": None,
         "members": None, "message": None, "status": "new", "created_at": "2026-12-12T18:59:00"}
    )
    assert '"created_at":"2026-12-12T18:59:00Z"' in out.model_dump_json()
