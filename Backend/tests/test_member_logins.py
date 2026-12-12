"""The front desk gives members their own login (gap 1)."""

API = "/api/v1"


def _member(client, headers, name, mobile):
    r = client.post(f"{API}/members", headers=headers, json={"name": name, "mobile_number": mobile, "join_date": "2026-12-01"})
    assert r.status_code == 201, r.text
    return r.json()


def test_receptionist_creates_a_login_and_the_member_uses_it(client, auth):
    desk = auth("reception@gymflow.example.com")
    m = _member(client, desk, "Login Lata", "9111100001")
    assert m["has_login"] is False
    r = client.post(f"{API}/members/{m['id']}/login", headers=desk, json={"email": "lata@example.com", "password": "lata-pass-1"})
    assert r.status_code == 201 and r.json()["has_login"] is True
    me = auth("lata@example.com", "lata-pass-1")
    profile = client.get(f"{API}/me/profile", headers=me)
    assert profile.status_code == 200 and profile.json()["member"]["name"] == "Login Lata"
    # Members track their own calories and strength.
    assert client.get(f"{API}/nutrition/day", headers=me).status_code == 200
    # A second login for the same member, or a taken email, is refused.
    again = client.post(f"{API}/members/{m['id']}/login", headers=desk, json={"email": "lata2@example.com", "password": "lata-pass-1"})
    assert again.status_code == 409
    other = _member(client, desk, "Other Om", "9111100002")
    taken = client.post(f"{API}/members/{other['id']}/login", headers=desk, json={"email": "lata@example.com", "password": "om-pass-12"})
    assert taken.status_code == 409


def test_trainers_cannot_create_logins(client, auth):
    desk = auth("reception@gymflow.example.com")
    m = _member(client, desk, "Trainer Test", "9111100003")
    r = client.post(f"{API}/members/{m['id']}/login", headers=auth("trainer@gymflow.example.com"), json={"email": "tt@example.com", "password": "tt-pass-12"})
    assert r.status_code == 403


def test_password_reset_disable_and_archive_end_the_members_sessions(client, auth):
    desk = auth("reception@gymflow.example.com")
    m = _member(client, desk, "Reset Ravi", "9111100004")
    client.post(f"{API}/members/{m['id']}/login", headers=desk, json={"email": "ravi@example.com", "password": "ravi-pass-1"})
    login = lambda pw: client.post(f"{API}/auth/login", json={"email": "ravi@example.com", "password": pw})  # noqa: E731
    old = {"Authorization": f"Bearer {login('ravi-pass-1').json()['access_token']}"}

    assert client.patch(f"{API}/members/{m['id']}/login", headers=desk, json={"password": "ravi-pass-2"}).status_code == 200
    assert client.get(f"{API}/me/profile", headers=old).status_code == 401
    assert login("ravi-pass-1").status_code == 401 and login("ravi-pass-2").status_code == 200

    assert client.patch(f"{API}/members/{m['id']}/login", headers=desk, json={"is_active": False}).json()["has_login"] is True
    assert login("ravi-pass-2").status_code == 401
    assert client.patch(f"{API}/members/{m['id']}/login", headers=desk, json={"is_active": True}).status_code == 200
    assert login("ravi-pass-2").status_code == 200

    assert client.delete(f"{API}/members/{m['id']}", headers=desk).status_code == 204
    assert login("ravi-pass-2").status_code == 401


def test_logins_stay_inside_the_gym(client, auth, gym_b):
    desk = auth("reception@gymflow.example.com")
    r = client.post(f"{API}/members/{gym_b['member']['id']}/login", headers=desk, json={"email": "x@example.com", "password": "x-pass-123"})
    assert r.status_code == 404
