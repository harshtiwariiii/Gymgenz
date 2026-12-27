"""My account: photos, signed-in devices, self-edited details and training profile,
suggested targets, "I train here too" for staff, strength levels, the target-based
streak and CSV downloads.

Every test makes its own gym and logins, because signing devices out would end the
shared demo sessions other tests use."""

import csv
import io
import itertools
from datetime import date, timedelta
from decimal import Decimal
from types import SimpleNamespace as N

import pytest
from fastapi.testclient import TestClient
from PIL import Image

from app.core.timeutils import gym_today
from app.seed import EXERCISES
from app.services.auth_service import describe_agent
from app.services.insights import build_insights
from app.services.strength_service import estimate_1rm
from app.services.targets import suggest

API = "/api/v1"
BROWSER = {"X-Requested-With": "gymflow"}
ANDROID = "Mozilla/5.0 (Linux; Android 14; Pixel 8) AppleWebKit/537.36 (KHTML, like Gecko) Chrome/131.0 Mobile Safari/537.36"
WINDOWS = "Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36 (KHTML, like Gecko) Chrome/131.0 Safari/537.36 Edg/131.0"
_n = itertools.count(1)
TODAY = date(2026, 12, 13)
CATALOGUE = [N(id=name, gym_id=None, name=name, primary_muscle=m, secondary_list=[h for h in helpers.split(",") if h], equipment=e)
             for name, m, helpers, e in EXERCISES]
BY_NAME = {e.name: e for e in CATALOGUE}


def browser(agent: str | None = None) -> TestClient:
    from app.main import app
    c = TestClient(app)
    if agent:
        c.headers["User-Agent"] = agent
    return c


def bearer(client, email: str, password: str) -> dict:
    r = client.post(f"{API}/auth/login", json={"email": email, "password": password})
    assert r.status_code == 200, r.text
    return {"Authorization": f"Bearer {r.json()['access_token']}"}


@pytest.fixture
def gym(client, auth):
    """A throwaway gym with its owner signed in, a member with a login, and helpers."""
    i = next(_n)
    owner_email = f"acct-owner-{i}@example.com"
    r = client.post(f"{API}/gyms/onboard", headers=auth("admin@gymflow.example.com"), json={
        "name": f"Account Gym {i}", "owner_name": "Arjun Owner", "email": f"acct-gym-{i}@example.com", "mobile": "+91 90000 55555",
        "owner_email": owner_email, "owner_password": "owner-pass-1", "create_default_plans": False})
    assert r.status_code == 201, r.text
    owner = bearer(client, owner_email, "owner-pass-1")
    m = client.post(f"{API}/members", headers=owner, json={"name": "Kiran Member", "mobile_number": "9000012345", "join_date": "2026-11-01"}).json()
    member_email = f"acct-member-{i}@example.com"
    assert client.post(f"{API}/members/{m['id']}/login", headers=owner, json={"email": member_email, "password": "member-pass-1"}).status_code == 201
    return N(id=r.json()["id"], i=i, owner=owner, owner_email=owner_email, member=m, member_email=member_email,
             member_auth=bearer(client, member_email, "member-pass-1"))


def jpeg(width=400, height=200, orientation: int | None = None, gps: bool = False) -> bytes:
    """Left half red, right half blue, optionally with an EXIF turn and a GPS position."""
    img = Image.new("RGB", (width, height), (220, 30, 30))
    img.paste((30, 60, 220), (width // 2, 0, width, height))
    exif = Image.Exif()
    if orientation:
        exif[0x0112] = orientation
    if gps:
        exif[0x8825] = {1: "N", 2: (28.0, 36.0, 50.0), 3: "E", 4: (77.0, 12.0, 30.0)}
    out = io.BytesIO()
    img.save(out, format="JPEG", exif=exif.tobytes())
    return out.getvalue()


def put_photo(client, headers, raw: bytes, kind="image/jpeg"):
    return client.put(f"{API}/account/photo", headers={**headers, "Content-Type": kind}, content=raw)


# Photos -----------------------------------------------------------------------------

def test_photo_is_turned_upright_cropped_and_stripped(client, gym):
    raw = jpeg(orientation=6, gps=True)  # phone held upright: stored sideways with a turn tag
    assert Image.open(io.BytesIO(raw)).getexif().get_ifd(0x8825)  # the upload really has a GPS position
    r = put_photo(client, gym.member_auth, raw)
    assert r.status_code == 200, r.text
    photo_id = r.json()["user"]["photo_id"]
    assert photo_id and client.get(f"{API}/auth/me", headers=gym.member_auth).json()["photo_id"] == photo_id

    full = client.get(f"{API}/account/photo?v={photo_id}", headers=gym.member_auth)
    assert full.status_code == 200 and full.headers["content-type"] == "image/webp"
    assert "private" in full.headers["cache-control"]
    img = Image.open(io.BytesIO(full.content))
    assert img.format == "WEBP" and img.size == (512, 512)
    assert not img.getexif() and "exif" not in img.info and "icc_profile" not in img.info  # no GPS, nothing carried over
    # Turned upright: the red half is now on top, the blue half at the bottom.
    top, bottom = img.convert("RGB").getpixel((256, 30)), img.convert("RGB").getpixel((256, 480))
    assert top[0] > 150 and top[2] < 100 and bottom[2] > 150 and bottom[0] < 100

    thumb = Image.open(io.BytesIO(client.get(f"{API}/account/photo?size=thumb", headers=gym.member_auth).content))
    assert thumb.size == (128, 128)


def test_staff_see_member_photos_in_their_gym_only(client, gym, auth):
    assert put_photo(client, gym.member_auth, jpeg()).status_code == 200
    listed = next(m for m in client.get(f"{API}/members", headers=gym.owner).json() if m["id"] == gym.member["id"])
    assert listed["photo_id"]
    r = client.get(f"{API}/members/{gym.member['id']}/photo", headers=gym.owner)
    assert r.status_code == 200 and Image.open(io.BytesIO(r.content)).size == (128, 128)
    assert client.get(f"{API}/members/{gym.member['id']}/photo", headers=auth()).status_code == 404  # the demo gym's owner
    assert client.get(f"{API}/members/{gym.member['id']}/photo", headers=gym.member_auth).status_code == 403


def test_photo_upload_refuses_bad_files_and_can_be_removed(client, gym):
    h = gym.owner
    assert put_photo(client, h, b"").status_code == 422
    assert put_photo(client, h, b"<svg onload=alert(1)>", "image/svg+xml").status_code == 422
    gif = io.BytesIO()
    Image.new("RGB", (50, 50)).save(gif, format="GIF")
    assert put_photo(client, h, gif.getvalue(), "image/gif").status_code == 422
    bomb = io.BytesIO()
    Image.new("1", (10_000, 5_000)).save(bomb, format="PNG")  # tiny file, 50 megapixels once decoded
    assert len(bomb.getvalue()) < 200_000
    r = put_photo(client, h, bomb.getvalue(), "image/png")
    assert r.status_code == 422 and "pixels" in r.json()["detail"]
    assert put_photo(client, h, b"\xff" * (8 * 1024 * 1024 + 1)).status_code == 413

    png = io.BytesIO()
    Image.new("RGBA", (300, 300), (0, 0, 0, 0)).save(png, format="PNG")  # transparent: lands on the dark card colour
    assert put_photo(client, h, png.getvalue(), "image/png").status_code == 200
    gone = client.delete(f"{API}/account/photo", headers=h)
    assert gone.status_code == 200 and gone.json()["user"]["photo_id"] is None
    assert client.get(f"{API}/account/photo", headers=h).status_code == 404


def test_photo_is_in_the_data_export_and_erased_with_the_member(client, gym):
    assert put_photo(client, gym.member_auth, jpeg()).status_code == 200
    export = client.get(f"{API}/me/export", headers=gym.member_auth).json()
    assert export["photo"].startswith("data:image/webp;base64,")
    assert "height_cm" in export["profile"]
    user_id = client.get(f"{API}/auth/me", headers=gym.member_auth).json()["id"]
    assert client.post(f"{API}/members/{gym.member['id']}/erase", headers=gym.owner).status_code == 200
    from app import models
    from app.core.database import SessionLocal
    with SessionLocal() as db:
        assert db.get(models.User, user_id).photo_id is None and db.get(models.Member, gym.member["id"]).photo_id is None
        assert db.query(models.ProfilePhoto).filter((models.ProfilePhoto.user_id == user_id) | (models.ProfilePhoto.member_id == gym.member["id"])).count() == 0


def member_lines(member_id: str) -> list[tuple[str, str | None]]:
    """(action, detail) of the activity-log lines about one member record, oldest first."""
    from app import models
    from app.core.database import SessionLocal
    with SessionLocal() as db:
        rows = db.query(models.AuditLog).filter(models.AuditLog.entity_type == "member", models.AuditLog.entity_id == member_id)
        return [(r.action, r.detail) for r in rows.order_by(models.AuditLog.created_at)]


def test_erase_empties_the_text_of_the_members_own_activity_lines(client, gym):
    kiran = gym.member["id"]
    assert client.post(f"{API}/strength/body", headers=gym.member_auth, json={"weight_kg": "72.5", "waist_cm": "81"}).status_code == 200
    assert client.put(f"{API}/strength/body/goal", headers=gym.member_auth, json={"weight_goal": "lose", "target_weight_kg": "68"}).status_code == 200
    other = client.post(f"{API}/members", headers=gym.owner, json={"name": "Other Person", "mobile_number": "9000054321", "join_date": "2026-11-01"}).json()
    other_email = f"acct-other-{gym.i}@example.com"
    assert client.post(f"{API}/members/{other['id']}/login", headers=gym.owner, json={"email": other_email, "password": "member-pass-1"}).status_code == 201
    assert client.post(f"{API}/strength/body", headers=gym.owner, json={"member_id": other["id"], "weight_kg": "90"}).status_code == 200

    before = dict(member_lines(kiran))
    assert before["member.login.create"] == gym.member_email.lower() and "72.5" in before["member.body_log"] and "68" in before["member.weight_goal"]
    others_before = member_lines(other["id"])
    assert ("member.login.create", other_email) in others_before

    assert client.post(f"{API}/members/{kiran}/erase", headers=gym.owner).status_code == 200
    lines = member_lines(kiran)
    assert {action for action, _ in lines} >= {"member.create", "member.login.create", "member.body_log", "member.weight_goal"}
    assert all(detail is None for _, detail in lines[:-1]), lines  # email, weights, goal and name all gone
    assert lines[-1] == ("member.erase", "Personal data erased on request")
    assert member_lines(other["id"]) == others_before  # another member's lines don't change


# Photos from the front desk -----------------------------------------------------------

def put_member_photo(client, headers, member_id, raw: bytes, kind="image/jpeg"):
    return client.put(f"{API}/members/{member_id}/photo", headers={**headers, "Content-Type": kind}, content=raw)


def staff(client, gym, role: str, name: str) -> dict:
    email = f"acct-{role}-{name.split()[0].lower()}-{gym.i}@example.com"
    r = client.post(f"{API}/users", headers=gym.owner, json={"name": name, "email": email, "password": "staff-pass-1", "role": role})
    assert r.status_code == 201, r.text
    return bearer(client, email, "staff-pass-1")


def test_front_desk_adds_a_photo_the_member_sees_too(client, gym):
    desk = staff(client, gym, "receptionist", "Rita Desk")
    walk_in = client.post(f"{API}/members", headers=desk, json={"name": "Sunil Walkin", "mobile_number": "9000011111", "join_date": "2026-12-01"}).json()
    r = put_member_photo(client, desk, walk_in["id"], jpeg())
    assert r.status_code == 200, r.text
    assert r.json()["photo_id"] and not r.json()["has_login"]  # no login needed
    shown = client.get(f"{API}/members/{walk_in['id']}/photo?size=full", headers=gym.owner)
    assert shown.status_code == 200 and Image.open(io.BytesIO(shown.content)).size == (512, 512)

    # A member with a login: one photo, whoever adds or changes it.
    mid = gym.member["id"]
    by_desk = put_member_photo(client, desk, mid, jpeg()).json()["photo_id"]
    assert client.get(f"{API}/auth/me", headers=gym.member_auth).json()["photo_id"] == by_desk
    assert client.get(f"{API}/account/photo", headers=gym.member_auth).content == client.get(f"{API}/members/{mid}/photo?size=full", headers=desk).content
    by_member = put_photo(client, gym.member_auth, jpeg(300, 300)).json()["user"]["photo_id"]
    assert by_member != by_desk
    assert client.get(f"{API}/members/{mid}", headers=desk).json()["photo_id"] == by_member
    assert client.delete(f"{API}/account/photo", headers=gym.member_auth).status_code == 200
    assert client.get(f"{API}/members/{mid}/photo", headers=desk).status_code == 404
    from app import models
    from app.core.database import SessionLocal
    with SessionLocal() as db:
        assert db.query(models.ProfilePhoto).filter(models.ProfilePhoto.member_id == mid).count() == 0

    # The desk can take it off again; the activity log says who did what.
    assert put_member_photo(client, gym.owner, mid, jpeg()).status_code == 200
    gone = client.delete(f"{API}/members/{mid}/photo", headers=desk)
    assert gone.status_code == 200 and gone.json()["photo_id"] is None
    assert client.get(f"{API}/auth/me", headers=gym.member_auth).json()["photo_id"] is None
    with SessionLocal() as db:
        actions = [a for (a,) in db.query(models.AuditLog.action).filter(models.AuditLog.entity_id == mid, models.AuditLog.action.like("member.photo_%"))]
        assert sorted(set(actions)) == ["member.photo_remove", "member.photo_set"]


def test_check_in_shows_the_members_photo(client, gym):
    member = client.get(f"{API}/members/{gym.member['id']}", headers=gym.owner).json()
    first = client.post(f"{API}/attendance/check-in", headers=gym.owner, json={"qr_token": member["qr_token"]})
    assert first.status_code == 201 and first.json()["member_photo_id"] is None
    photo_id = put_member_photo(client, gym.owner, member["id"], jpeg()).json()["photo_id"]
    again = client.post(f"{API}/attendance/check-in", headers=gym.owner, json={"qr_token": member["qr_token"]})
    assert again.json()["member_photo_id"] == photo_id
    # The attendance list shows it too, for every visit of that member.
    visits = client.get(f"{API}/attendance", headers=gym.owner).json()
    assert visits and all(v["member_photo_id"] == photo_id for v in visits if v["member_id"] == member["id"])
    # A staff login training here shows the photo on their login.
    own_id = client.post(f"{API}/account/member", headers=gym.owner, json={"mobile_number": "9000044444"}).json()["member"]["id"]
    own = client.get(f"{API}/members/{own_id}", headers=gym.owner).json()
    owner_photo = put_photo(client, gym.owner, jpeg()).json()["user"]["photo_id"]
    assert client.post(f"{API}/attendance/check-in", headers=gym.owner, json={"qr_token": own["qr_token"]}).json()["member_photo_id"] == owner_photo
    mine = next(v for v in client.get(f"{API}/attendance", headers=gym.owner).json() if v["member_id"] == own["id"])
    assert mine["member_photo_id"] == owner_photo and mine["member_name"] == "Arjun Owner"


def test_who_may_add_a_members_photo(client, gym, auth):
    mid = gym.member["id"]
    coach = staff(client, gym, "trainer", "Tara Coach")
    assert put_member_photo(client, coach, mid, jpeg()).status_code == 403  # trainers see photos, the desk adds them
    assert client.get(f"{API}/members/{mid}/photo", headers=coach).status_code == 404  # none yet
    assert put_member_photo(client, gym.member_auth, mid, jpeg()).status_code == 403  # members use My account
    assert put_member_photo(client, auth(), mid, jpeg()).status_code == 404  # another gym's owner
    assert client.delete(f"{API}/members/{mid}/photo", headers=coach).status_code == 403
    # Bad files get the same answers as on My account.
    assert put_member_photo(client, gym.owner, mid, b"<svg onload=alert(1)>", "image/svg+xml").status_code == 422
    assert put_member_photo(client, gym.owner, mid, b"\xff" * (8 * 1024 * 1024 + 1)).status_code == 413
    # Staff add their own photo on My account, not through the member record they train as.
    own = client.post(f"{API}/account/member", headers=gym.owner, json={"mobile_number": "9000022222"}).json()["member"]
    r = put_member_photo(client, gym.owner, own["id"], jpeg())
    assert r.status_code == 409 and "My account" in r.json()["detail"]
    assert client.delete(f"{API}/members/{own['id']}/photo", headers=gym.owner).status_code == 409
    # Nor to an erased member.
    assert client.post(f"{API}/members/{mid}/erase", headers=gym.owner).status_code == 200
    assert put_member_photo(client, gym.owner, mid, jpeg()).status_code == 409


def test_staff_linking_a_record_with_a_photo_take_it_to_their_login(client, gym):
    desk = staff(client, gym, "receptionist", "Mina Desk")
    mine = client.post(f"{API}/members", headers=desk, json={"name": "Mina Desk", "mobile_number": "9000033333", "join_date": "2026-12-01"}).json()
    photo_id = put_member_photo(client, gym.owner, mine["id"], jpeg()).json()["photo_id"]
    linked = client.post(f"{API}/account/member", headers=desk, json={"member_id": mine["id"]})
    assert linked.status_code == 200 and linked.json()["user"]["photo_id"] == photo_id
    assert client.get(f"{API}/members/{mine['id']}", headers=gym.owner).json()["photo_id"] == photo_id
    assert client.get(f"{API}/members/{mine['id']}/photo", headers=gym.owner).status_code == 200
    # It's the login's photo now: it stays with Mina when she stops training here.
    assert client.delete(f"{API}/account/member", headers=desk).status_code == 200
    assert client.get(f"{API}/auth/me", headers=desk).json()["photo_id"] == photo_id
    assert client.get(f"{API}/members/{mine['id']}", headers=gym.owner).json()["photo_id"] is None


# Signed-in devices --------------------------------------------------------------------

def test_device_list_and_signing_one_device_out(gym):
    phone, laptop = browser(ANDROID), browser(WINDOWS)
    login = {"email": gym.owner_email, "password": "owner-pass-1"}
    assert phone.post(f"{API}/auth/login", json=login, headers=BROWSER).status_code == 200
    assert laptop.post(f"{API}/auth/login", json=login, headers=BROWSER).status_code == 200

    listed = laptop.get(f"{API}/auth/sessions").json()
    devices = {d["device"]: d for d in listed}
    assert {"Chrome on Android", "Edge on Windows"} <= set(devices)
    assert devices["Edge on Windows"]["current"] and not devices["Chrome on Android"]["current"]

    # The laptop signs the phone out: it stops at once, and only it.
    assert laptop.delete(f"{API}/auth/sessions/{devices['Chrome on Android']['id']}", headers=BROWSER).status_code == 204
    r = phone.get(f"{API}/auth/me")
    assert r.status_code == 401 and "Signed out on this device" in r.json()["detail"]
    assert phone.post(f"{API}/auth/refresh", headers=BROWSER).status_code == 401
    # A signed-out token coming back is not treated as theft: the laptop stays signed in.
    assert laptop.get(f"{API}/auth/me").status_code == 200
    assert laptop.post(f"{API}/auth/refresh", headers=BROWSER).status_code == 200
    assert laptop.get(f"{API}/auth/me").status_code == 200
    assert laptop.delete(f"{API}/auth/sessions/{devices['Chrome on Android']['id']}", headers=BROWSER).status_code == 404


def test_sign_out_everywhere_else_keeps_this_device(gym, client):
    a, b = browser(ANDROID), browser(WINDOWS)
    login = {"email": gym.owner_email, "password": "owner-pass-1"}
    a.post(f"{API}/auth/login", json=login, headers=BROWSER)
    b.post(f"{API}/auth/login", json=login, headers=BROWSER)
    r = a.post(f"{API}/auth/sessions/end-others", headers=BROWSER)
    assert r.status_code == 200 and r.json() == {"token_type": "cookie"}
    assert a.get(f"{API}/auth/me").status_code == 200
    assert b.get(f"{API}/auth/me").status_code == 401
    assert client.get(f"{API}/auth/me", headers=gym.owner).status_code == 401  # the bearer login too
    assert [d["current"] for d in a.get(f"{API}/auth/sessions").json()] == [True]
    # Ending this device's own session clears its cookies.
    mine = a.get(f"{API}/auth/sessions").json()[0]["id"]
    out = a.delete(f"{API}/auth/sessions/{mine}", headers=BROWSER)
    assert out.status_code == 204 and any(h.startswith("gf_access=") for h in out.headers.get_list("set-cookie"))


def test_front_desk_password_reset_clears_the_members_device_list(client, gym):
    phone = browser(ANDROID)
    phone.post(f"{API}/auth/login", json={"email": gym.member_email, "password": "member-pass-1"}, headers=BROWSER)
    assert client.patch(f"{API}/members/{gym.member['id']}/login", headers=gym.owner, json={"password": "member-pass-2"}).status_code == 200
    assert phone.get(f"{API}/auth/me").status_code == 401
    fresh = bearer(client, gym.member_email, "member-pass-2")
    assert len(client.get(f"{API}/auth/sessions", headers=fresh).json()) == 1  # only the new sign-in


def test_no_one_can_end_someone_elses_session(client, gym):
    other = browser(ANDROID)
    other.post(f"{API}/auth/login", json={"email": gym.member_email, "password": "member-pass-1"}, headers=BROWSER)
    sid = other.get(f"{API}/auth/sessions").json()[0]["id"]
    assert client.delete(f"{API}/auth/sessions/{sid}", headers=gym.owner).status_code == 404
    assert other.get(f"{API}/auth/me").status_code == 200


def test_device_names():
    assert describe_agent(ANDROID) == "Chrome on Android"
    assert describe_agent(WINDOWS) == "Edge on Windows"
    assert describe_agent("Mozilla/5.0 (iPhone; CPU iPhone OS 18_0 like Mac OS X) AppleWebKit/605.1.15 Version/18.0 Mobile/15E148 Safari/604.1") == "Safari on iPhone"
    assert describe_agent("Mozilla/5.0 (X11; Linux x86_64; rv:133.0) Gecko/20100101 Firefox/133.0") == "Firefox on Linux"
    assert describe_agent(None) == "Other device"


# My details, language and training profile -------------------------------------------

def test_members_edit_their_own_details_but_not_their_name(client, gym):
    h = gym.member_auth
    r = client.patch(f"{API}/account", headers=h, json={
        "mobile_number": " 9811122233 ", "address": "12 Civil Lines, Bareilly", "emergency_contact": "Papa 9811100000",
        "whatsapp_consent": True, "name": "Someone Else"})
    assert r.status_code == 200, r.text
    m = r.json()["member"]
    assert (m["mobile_number"], m["address"], m["whatsapp_consent"], m["name"]) == ("9811122233", "12 Civil Lines, Bareilly", True, "Kiran Member")
    entries = client.get(f"{API}/audit?limit=20", headers=gym.owner).json()
    assert any(e["action"] == "member.self_update" and "WhatsApp reminders on" in (e["detail"] or "") for e in entries)
    assert client.patch(f"{API}/account", headers=h, json={"mobile_number": None}).status_code == 422
    assert client.patch(f"{API}/account", headers=h, json={"mobile_number": "   "}).status_code == 422
    assert client.patch(f"{API}/account", headers=h, json={"birth_year": gym_today("Asia/Kolkata").year - 5}).status_code == 422
    assert client.patch(f"{API}/account", headers=h, json={"sex": "other"}).status_code == 422
    assert client.patch(f"{API}/account", headers=h, json={"address": None}).json()["member"]["address"] is None


def test_language_follows_the_login(client, gym):
    assert client.patch(f"{API}/account", headers=gym.owner, json={"language": "hi"}).json()["user"]["language"] == "hi"
    assert client.get(f"{API}/auth/me", headers=gym.owner).json()["language"] == "hi"
    assert client.patch(f"{API}/account", headers=gym.owner, json={"language": None}).json()["user"]["language"] is None
    assert client.patch(f"{API}/account", headers=gym.owner, json={"language": "fr"}).status_code == 422


def test_training_profile_gives_calorie_and_protein_suggestions(client, gym):
    h = gym.member_auth
    client.post(f"{API}/strength/body", headers=h, json={"weight_kg": "70"})
    client.put(f"{API}/strength/body/goal", headers=h, json={"weight_goal": "gain", "target_weight_kg": "75"})
    partial = client.patch(f"{API}/account", headers=h, json={"sex": "male"}).json()["suggested"]
    assert partial["kcal"] is None and set(partial["missing"]) == {"height", "birth_year"} and partial["protein_g"] == 110
    r = client.patch(f"{API}/account", headers=h, json={"height_cm": 175, "birth_year": gym_today("Asia/Kolkata").year - 30, "training_days_per_week": 4, "experience": "intermediate"})
    s = r.json()["suggested"]
    # 10x70 + 6.25x175 - 5x30 + 5 = 1648.75 resting; x1.55 for 3 to 5 days = 2555.6; +10% for a lean gain = 2811 -> 2800.
    assert (s["resting_kcal"], s["maintenance_kcal"], s["kcal"]) == (1650, 2550, 2800)
    assert (s["protein_g"], s["protein_low_g"], s["protein_high_g"]) == (110, 110, 155)
    assert "3 to 5 training days" in s["basis"] and s["missing"] == []


def test_suggestions_for_fat_loss_without_training_days():
    s = suggest(Decimal(60), 165, 2001, "female", None, "lose", date(2026, 12, 13))
    # 600 + 1031.25 - 125 - 161 = 1345.25; x1.375 = 1849.7; -20% = 1479.8 -> 1500; protein 2.0 g/kg while losing.
    assert (s["kcal"], s["protein_g"]) == (1500, 120)
    assert "assumed" in s["basis"]
    assert suggest(Decimal(40), 150, 1950, "female", 1, "lose", date(2026, 12, 13))["kcal"] == 1200  # never below 1,200
    assert suggest(None, 170, 1990, None, 3, None, date(2026, 12, 13))["missing"] == ["weight"]


# I train here too ---------------------------------------------------------------------

def test_owner_trains_here_too(client, gym):
    h = gym.owner
    before = client.get(f"{API}/account", headers=h).json()
    assert before["can_train_here"] and before["member"] is None
    assert client.get(f"{API}/strength/insights", headers=h).status_code == 422  # coaches must still pick someone
    assert client.patch(f"{API}/account", headers=h, json={"height_cm": 180}).status_code == 409

    r = client.post(f"{API}/account/member", headers=h, json={"mobile_number": "9000077777"})
    assert r.status_code == 200, r.text
    me = r.json()["member"]
    assert me["name"] == "Arjun Owner" and not r.json()["can_train_here"]
    assert client.get(f"{API}/auth/me", headers=h).json()["member_id"] == me["id"]
    # Without member_id the trackers now open the owner's own record.
    saved = client.post(f"{API}/strength/quick-log", headers=h, json={"text": "bench 80x5x3\nbw 82", "dry_run": False})
    assert saved.status_code == 200, saved.text
    assert client.get(f"{API}/strength/body", headers=h).json()["latest_weight_kg"] == "82.0"
    assert client.get(f"{API}/strength/insights", headers=h).json()["member_id"] == me["id"]
    # Coaching others still works with member_id.
    assert client.get(f"{API}/strength/insights?member_id={gym.member['id']}", headers=h).json()["member_id"] == gym.member["id"]

    row = next(m for m in client.get(f"{API}/members", headers=h).json() if m["id"] == me["id"])
    assert row["staff_login"] and row["login_role"] == "gym_owner"
    assert client.post(f"{API}/account/member", headers=h, json={"mobile_number": "9000077777"}).status_code == 409
    assert client.post(f"{API}/account/member", headers=gym.member_auth, json={"mobile_number": "9000077777"}).status_code == 403

    out = client.delete(f"{API}/account/member", headers=h)
    assert out.status_code == 200 and out.json()["member"] is None and out.json()["can_train_here"]
    still = next(m for m in client.get(f"{API}/members", headers=h).json() if m["id"] == me["id"])
    assert not still["has_login"]  # the record and its history stay
    assert client.delete(f"{API}/account/member", headers=gym.member_auth).status_code == 404


def test_receptionist_tracks_only_their_own_record(client, gym):
    created = client.post(f"{API}/users", headers=gym.owner, json={
        "name": "Rita Desk", "email": f"acct-desk-{gym.i}@example.com", "password": "desk-pass-1", "role": "receptionist"})
    assert created.status_code == 201, created.text
    desk = bearer(client, f"acct-desk-{gym.i}@example.com", "desk-pass-1")
    assert client.get(f"{API}/nutrition/day", headers=desk).status_code == 403
    mine = client.post(f"{API}/members", headers=desk, json={"name": "Rita Desk", "mobile_number": "9000066666", "join_date": "2026-12-01"}).json()
    # A record that already has a login can't be taken over.
    assert client.post(f"{API}/account/member", headers=desk, json={"member_id": gym.member["id"]}).status_code == 409
    linked = client.post(f"{API}/account/member", headers=desk, json={"member_id": mine["id"]})
    assert linked.status_code == 200 and linked.json()["member"]["id"] == mine["id"]
    assert client.get(f"{API}/nutrition/day", headers=desk).status_code == 200
    assert client.get(f"{API}/strength/insights", headers=desk).json()["member_id"] == mine["id"]
    r = client.get(f"{API}/nutrition/day?member_id={gym.member['id']}", headers=desk)
    assert r.status_code == 403 and "front desk" in r.json()["detail"]


def test_front_desk_cannot_take_over_a_staff_login_through_its_member_record(client, gym):
    owner_member = client.post(f"{API}/account/member", headers=gym.owner, json={"mobile_number": "9000088888"}).json()["member"]
    client.post(f"{API}/users", headers=gym.owner, json={"name": "Desk Two", "email": f"acct-desk2-{gym.i}@example.com", "password": "desk-pass-2", "role": "receptionist"})
    desk = bearer(client, f"acct-desk2-{gym.i}@example.com", "desk-pass-2")
    r = client.patch(f"{API}/members/{owner_member['id']}/login", headers=desk, json={"password": "taken-over-1"})
    assert r.status_code == 409 and "staff login" in r.json()["detail"]
    assert client.patch(f"{API}/members/{owner_member['id']}/login", headers=desk, json={"is_active": False}).status_code == 409
    assert client.post(f"{API}/members/{owner_member['id']}/login", headers=desk, json={"email": "x@example.com", "password": "whatever-1"}).status_code == 409
    # Archiving the record unlinks it; the owner can still sign in.
    assert client.delete(f"{API}/members/{owner_member['id']}", headers=gym.owner).status_code == 204
    assert client.get(f"{API}/auth/me", headers=gym.owner).json()["member_id"] is None
    assert bearer(client, gym.owner_email, "owner-pass-1")


def test_erasing_a_staff_members_record_keeps_the_staff_login(client, gym):
    rec = client.post(f"{API}/account/member", headers=gym.owner, json={"mobile_number": "9000099999"}).json()["member"]
    assert client.post(f"{API}/members/{rec['id']}/erase", headers=gym.owner).status_code == 200
    me = client.get(f"{API}/auth/me", headers=gym.owner).json()
    assert me["email"] == gym.owner_email and me["is_active"] and me["member_id"] is None


# Strength levels and the streak --------------------------------------------------------

def _row(name, day, weight, reps):
    w = Decimal(weight)
    return N(exercise_id=name, performed_on=day, weight_kg=w, load_kg=w, reps=reps, e1rm_kg=estimate_1rm(w, reps))


def test_strength_levels_use_body_weight_and_sex():
    monday = date(2026, 12, 7)
    rows = [_row("Barbell Bench Press", monday, "100", 1), _row("Back Squat", monday, "60", 5), _row("Barbell Row", monday, "60", 8)]
    exercises = {e.id: e for e in CATALOGUE}
    men = {r["exercise_name"]: r for r in build_insights(rows, exercises, TODAY, lambda d: Decimal(70), 8, sex="male")["records"]}
    bench = men["Barbell Bench Press"]  # e1RM 103.33 = 1.48 x 70 kg: intermediate, advanced from 1.5 x 70 = 105
    assert (bench["level"], bench["next_level"], bench["next_level_kg"]) == ("Intermediate", "Advanced", Decimal("105.0"))
    assert men["Back Squat"]["level"] == "Beginner" and men["Back Squat"]["next_level_kg"] == Decimal(90)  # 1.25 x 70 = 87.5, up to a 5 kg jump
    assert men["Barbell Row"]["level"] is None  # no standard for it
    women = {r["exercise_name"]: r for r in build_insights(rows, exercises, TODAY, lambda d: Decimal(70), 8, sex="female")["records"]}
    assert women["Barbell Bench Press"]["level"] == "Advanced"
    unknown = build_insights(rows, exercises, TODAY, lambda d: Decimal(70), 8)["records"]
    assert all(r["level"] is None for r in unknown)


def test_streak_counts_weeks_that_met_the_target():
    monday = date(2026, 12, 7)
    days = [monday - timedelta(weeks=3) + timedelta(days=d) for d in (0, 2)]  # 2 days: short of 3
    days += [monday - timedelta(weeks=w) + timedelta(days=d) for w in (2, 1) for d in (0, 2, 4)]  # 3 days twice
    days += [monday, monday + timedelta(days=2)]  # this week, 2 so far: not yet met, doesn't break it
    rows = [_row("Back Squat", d, "80", 5) for d in days]
    exercises = {e.id: e for e in CATALOGUE}
    data = build_insights(rows, exercises, TODAY, lambda d: Decimal(70), 8, days_target=3)
    assert (data["streak_weeks"], data["days_target"], data["days_this_week"]) == (2, 3, 2)
    assert build_insights(rows, exercises, TODAY, lambda d: Decimal(70), 8)["streak_weeks"] == 4  # any training counts


def test_records_show_levels_once_sex_is_set(client, gym):
    h = gym.member_auth
    client.post(f"{API}/strength/body", headers=h, json={"weight_kg": "70"})
    client.post(f"{API}/strength/quick-log", headers=h, json={"text": "bench 100x1", "dry_run": False})
    bench = lambda: next(r for r in client.get(f"{API}/strength/insights", headers=h).json()["records"] if r["exercise_name"] == "Barbell Bench Press")  # noqa: E731
    assert bench()["level"] is None
    client.patch(f"{API}/account", headers=h, json={"sex": "male", "training_days_per_week": 3})
    assert bench()["level"] == "Intermediate"
    data = client.get(f"{API}/strength/insights", headers=h).json()
    assert data["days_target"] == 3 and data["profile"]["sex"] == "male" and data["profile"]["training_days_per_week"] == 3


# Downloads -----------------------------------------------------------------------------

def test_csv_downloads_are_excel_safe(client, gym):
    h = gym.owner
    client.post(f"{API}/account/member", headers=h, json={"mobile_number": "9000011122"})
    ex = client.post(f"{API}/strength/exercises", headers=h, json={"name": "=HYPERLINK(\"http://x\")", "primary_muscle": "chest", "equipment": "machine"})
    assert ex.status_code == 201, ex.text
    assert client.post(f"{API}/strength/sets", headers=h, json={"exercise_id": ex.json()["id"], "weight_kg": "40", "reps": 10, "sets": 2}).status_code == 201
    client.post(f"{API}/strength/body", headers=h, json={"weight_kg": "81.5", "waist_cm": "88"})

    r = client.get(f"{API}/strength/export/workouts.csv", headers=h)
    assert r.status_code == 200 and r.headers["content-type"].startswith("text/csv")
    assert "attachment; filename=gymflow-workouts-" in r.headers["content-disposition"]
    text = r.content.decode("utf-8")
    assert text.startswith("﻿")
    rows = list(csv.reader(io.StringIO(text.lstrip("﻿"))))
    assert rows[0] == ["date", "exercise", "muscle", "equipment", "weight_kg", "reps", "reps_left", "load_kg", "e1rm_kg"]
    assert len(rows) == 3 and rows[1][1].startswith("'=")  # a formula name can't run in Excel

    body = list(csv.reader(io.StringIO(client.get(f"{API}/strength/export/body.csv", headers=h).content.decode("utf-8").lstrip("﻿"))))
    assert body[0][:3] == ["date", "weight_kg", "waist_cm"] and body[-1][1:3] == ["81.5", "88.0"]
    # Members get only their own.
    assert client.get(f"{API}/strength/export/workouts.csv?member_id={client.get(f'{API}/auth/me', headers=h).json()['member_id']}", headers=gym.member_auth).status_code == 404
