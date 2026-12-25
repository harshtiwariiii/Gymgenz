"""Different weight and reps per set, editing a saved set, and "last time" for one exercise."""

import itertools
from datetime import timedelta
from types import SimpleNamespace

from app.core.timeutils import gym_today

API = "/api/v1"
_gyms = itertools.count(1)


def _gym(client, make_gym, auth, weight=None):
    """A fresh gym with two members. The first has her own login."""
    g = make_gym()
    h = g["headers"]
    i = next(_gyms)

    def member(name, mobile):
        body = {"name": name, "mobile_number": mobile, "join_date": "2026-11-01", **({"body_weight_kg": weight} if weight else {})}
        r = client.post(f"{API}/members", headers=h, json=body)
        assert r.status_code == 201, r.text
        return r.json()

    me, other = member("Esha Edit", "9555600001"), member("Omar Other", "9555600002")
    login = {"email": f"set-edit-{i}@example.com", "password": "edit-pass-1"}
    assert client.post(f"{API}/members/{me['id']}/login", headers=h, json=login).status_code == 201
    return SimpleNamespace(owner=h, me=auth(login["email"], login["password"]), member=me, other=other, i=i)


def _exercise(client, headers, muscle, name):
    return next(e for e in client.get(f"{API}/strength/exercises?muscle={muscle}", headers=headers).json() if e["name"] == name)


def _log(client, headers, body):
    r = client.post(f"{API}/strength/sets", headers=headers, json=body)
    assert r.status_code == 201, r.text
    return r.json()[0]


def test_edit_a_set_recomputes_strength_and_keeps_what_was_not_sent(client, make_gym, auth):
    t = _gym(client, make_gym, auth)
    squat = _exercise(client, t.me, "quads", "Back Squat")
    s = _log(client, t.me, {"exercise_id": squat["id"], "weight_kg": "60", "reps": 10})
    assert s["e1rm_kg"] == "80.00"
    url = f"{API}/strength/sets/{s['id']}"

    heavier = client.patch(url, headers=t.me, json={"weight_kg": "75"})
    assert heavier.status_code == 200, heavier.text
    got = heavier.json()
    assert (got["id"], got["weight_kg"], got["reps"], got["load_kg"], got["e1rm_kg"]) == (s["id"], "75.00", 10, "75.00", "100.00")

    two_left = client.patch(url, headers=t.me, json={"reps_left": 2}).json()
    assert (two_left["weight_kg"], two_left["reps"], two_left["reps_left"], two_left["e1rm_kg"]) == ("75.00", 10, 2, "106.50")  # 12 counted: 75 x 1.42

    fewer = client.patch(url, headers=t.me, json={"reps": 5}).json()
    assert (fewer["reps"], fewer["reps_left"], fewer["e1rm_kg"]) == (5, 2, "91.25")  # reps_left stays: 7 counted, 75 x 2190/1800

    listed = client.get(f"{API}/strength/sets", headers=t.me).json()
    assert [(x["id"], x["weight_kg"], x["reps"], x["e1rm_kg"]) for x in listed] == [(s["id"], "75.00", 5, "91.25")]  # edited, not added


def test_edit_clears_reps_left_and_keeps_the_create_limits(client, make_gym, auth):
    t = _gym(client, make_gym, auth)
    squat = _exercise(client, t.me, "quads", "Back Squat")
    s = _log(client, t.me, {"exercise_id": squat["id"], "weight_kg": "75", "reps": 5, "reps_left": 2})
    assert s["e1rm_kg"] == "91.25"
    url = f"{API}/strength/sets/{s['id']}"

    cleared = client.patch(url, headers=t.me, json={"reps_left": None})
    assert cleared.status_code == 200, cleared.text
    assert cleared.json()["reps_left"] is None and cleared.json()["e1rm_kg"] == "85.94"  # 75 x 2200/1920 = 85.9375

    for bad in ({"weight_kg": "-1"}, {"weight_kg": "500.5"}, {"reps": 0}, {"reps": 51}, {"reps_left": -1}, {"reps_left": 4},
                {"weight_kg": None}, {"reps": None}):
        assert client.patch(url, headers=t.me, json=bad).status_code == 422, bad
    after = client.get(f"{API}/strength/sets", headers=t.me).json()[0]
    assert (after["weight_kg"], after["reps"], after["reps_left"], after["e1rm_kg"]) == ("75.00", 5, None, "85.94")  # nothing half-saved


def test_edit_a_pullup_uses_the_body_weight_of_its_day(client, make_gym, auth):
    t = _gym(client, make_gym, auth, weight="80")  # the member form's weight is today's weigh-in
    day = (gym_today("Asia/Kolkata") - timedelta(days=10)).isoformat()
    client.post(f"{API}/strength/body", headers=t.owner, json={"member_id": t.member["id"], "logged_on": day, "weight_kg": "75"})
    pullup = _exercise(client, t.me, "back", "Pull-up")
    s = _log(client, t.me, {"exercise_id": pullup["id"], "weight_kg": "0", "reps": 5, "performed_on": day})
    assert s["load_kg"] == "75.00"
    # That day's weigh-in is corrected afterwards, and today's weight is different again.
    client.post(f"{API}/strength/body", headers=t.owner, json={"member_id": t.member["id"], "logged_on": day, "weight_kg": "76"})

    edited = client.patch(f"{API}/strength/sets/{s['id']}", headers=t.me, json={"weight_kg": "5", "reps": 6})
    assert edited.status_code == 200, edited.text
    got = edited.json()
    assert (got["weight_kg"], got["load_kg"], got["e1rm_kg"]) == ("5.00", "81.00", "95.63")  # 76 + 5, not today's 80: 81 x 2196/1860 = 95.632
    assert got["performed_on"] == day


def test_only_the_member_and_their_coaches_edit_a_set(client, make_gym, auth, gym_b):
    t = _gym(client, make_gym, auth)
    squat = _exercise(client, t.me, "quads", "Back Squat")
    mine = _log(client, t.me, {"exercise_id": squat["id"], "weight_kg": "60", "reps": 10})
    theirs = _log(client, t.owner, {"member_id": t.other["id"], "exercise_id": squat["id"], "weight_kg": "60", "reps": 10})
    other_gym = _log(client, gym_b["headers"], {"member_id": gym_b["member"]["id"], "exercise_id": squat["id"], "weight_kg": "60", "reps": 10})
    desk = client.post(f"{API}/users", headers=t.owner, json={"name": "Desk Dina", "email": f"set-edit-desk-{t.i}@example.com", "password": "desk-pass-1",
                                                               "role": "receptionist"})
    assert desk.status_code == 201, desk.text
    desk_h = auth(f"set-edit-desk-{t.i}@example.com", "desk-pass-1")
    change = {"weight_kg": "100"}

    assert client.patch(f"{API}/strength/sets/{theirs['id']}", headers=t.me, json=change).status_code == 404  # another member, same gym
    assert client.patch(f"{API}/strength/sets/{mine['id']}", headers=gym_b["headers"], json=change).status_code == 404  # another gym
    assert client.patch(f"{API}/strength/sets/{other_gym['id']}", headers=t.owner, json=change).status_code == 404
    assert client.patch(f"{API}/strength/sets/{mine['id']}", headers=desk_h, json=change).status_code == 403  # the front desk
    assert client.patch(f"{API}/strength/sets/no-such-set", headers=t.me, json=change).status_code == 404
    for member_id, s in ((t.member["id"], mine), (t.other["id"], theirs)):
        row = next(x for x in client.get(f"{API}/strength/sets?member_id={member_id}", headers=t.owner).json() if x["id"] == s["id"])
        assert row["weight_kg"] == "60.00"  # untouched
    gym_b_row = client.get(f"{API}/strength/sets?member_id={gym_b['member']['id']}", headers=gym_b["headers"]).json()
    assert next(x for x in gym_b_row if x["id"] == other_gym["id"])["weight_kg"] == "60.00"

    coach = client.patch(f"{API}/strength/sets/{theirs['id']}", headers=t.owner, json=change)  # owners and trainers coach every member
    assert coach.status_code == 200 and coach.json()["e1rm_kg"] == "133.33"  # 100 x 4/3


def test_last_time_for_one_exercise(client, make_gym, auth, gym_b):
    t = _gym(client, make_gym, auth)
    bench = _exercise(client, t.me, "chest", "Barbell Bench Press")
    url = f"{API}/strength/exercises/{bench['id']}/last"
    empty = client.get(url, headers=t.me)
    assert empty.status_code == 200, empty.text
    assert empty.json() == {"performed_on": None, "sets": [], "best_e1rm_kg": None}  # first time: no record to beat

    today = gym_today("Asia/Kolkata")
    long_ago, last_week = (today - timedelta(days=20)).isoformat(), (today - timedelta(days=7)).isoformat()
    _log(client, t.me, {"exercise_id": bench["id"], "weight_kg": "100", "reps": 5, "performed_on": long_ago})  # 114.58, the best
    for weight, reps in (("60", 10), ("62.5", 8), ("65", 6)):
        _log(client, t.me, {"exercise_id": bench["id"], "weight_kg": weight, "reps": reps, "performed_on": last_week})
    _log(client, t.me, {"exercise_id": bench["id"], "weight_kg": "120", "reps": 5})  # today: 137.50, not "before today"

    last = client.get(url, headers=t.me).json()
    assert last["performed_on"] == last_week
    assert last["sets"] == [{"weight_kg": "60.00", "reps": 10}, {"weight_kg": "62.50", "reps": 8}, {"weight_kg": "65.00", "reps": 6}]
    assert last["best_e1rm_kg"] == "114.58"  # all-time best before today, not only last week's

    assert client.get(f"{url}?member_id={t.member['id']}", headers=t.owner).json() == last  # a coach opens the member
    assert client.get(f"{url}?member_id={t.other['id']}", headers=t.me).status_code == 404  # another member
    assert client.get(f"{url}?member_id={t.member['id']}", headers=gym_b["headers"]).status_code == 404  # another gym
    assert client.get(f"{API}/strength/exercises/no-such-exercise/last", headers=t.me).status_code == 404
