from datetime import date, timedelta
from decimal import Decimal
from types import SimpleNamespace

from app.services.strength_service import build_progress, estimate_1rm

API = "/api/v1"


def test_epley_formula():
    """Now the mean of Epley and Brzycki: load x ((1 + r/30) + 36/(37 - r)) / 2, with r the
    reps done plus the reps the member could still do, at most 12. At 10 reps the two
    formulas agree (4/3); at 5 reps it is 2200/1920 of the load."""
    assert estimate_1rm(Decimal("100"), 1) == Decimal("100.00")
    assert estimate_1rm(Decimal("100"), 10) == Decimal("133.33")
    assert estimate_1rm(Decimal("60"), 5) == Decimal("68.75")
    table = [  # load, reps, reps left, e1RM
        ("100", 1, None, "100.00"), ("80", 2, None, "83.81"), ("60", 10, None, "80.00"), ("75", 10, None, "100.00"),
        ("75", 10, 2, "106.50"), ("100", 12, None, "142.00"), ("100", 25, None, "142.00"), ("100", 1, 2, "107.94"),
    ]
    for load, reps, left, expected in table:
        assert estimate_1rm(Decimal(load), reps, left) == Decimal(expected), (load, reps, left)
    assert estimate_1rm(Decimal("75"), 10, 0) == Decimal("100.00")  # 0 left is the same as not asked
    assert estimate_1rm(Decimal("66"), 5) == Decimal("75.63")  # exactly 75.625: rounds half up


def _set(ex, day, weight, reps):
    return SimpleNamespace(exercise_id=ex.id, exercise=ex, performed_on=day, weight_kg=Decimal(weight), reps=reps, e1rm_kg=estimate_1rm(Decimal(weight), reps))


def test_weekly_progress_per_exercise_and_muscle():
    bench = SimpleNamespace(id="b", name="Bench", primary_muscle="chest", secondary_list=[])
    fly = SimpleNamespace(id="f", name="Fly", primary_muscle="chest", secondary_list=[])
    squat = SimpleNamespace(id="s", name="Squat", primary_muscle="quads", secondary_list=[])
    mon = date(2026, 11, 2)  # a Monday
    sets = [
        _set(bench, mon, "60", 5), _set(bench, mon + timedelta(days=2), "62.5", 5),          # week 1 best: 62.5x5 = 71.61
        _set(bench, mon + timedelta(days=7), "65", 5),                                        # week 2: 74.48
        _set(bench, mon + timedelta(days=21), "70", 5),                                       # week 4: 80.21 (week 3 skipped)
        _set(fly, mon, "10", 10), _set(fly, mon + timedelta(days=7), "12", 10),
        _set(squat, mon, "80", 5),
    ]
    exercises, muscles = build_progress(sets)
    b = next(e for e in exercises if e["exercise_name"] == "Bench")
    assert [w["week_start"] for w in b["weeks"]] == [mon, mon + timedelta(days=7), mon + timedelta(days=21)]
    assert b["weeks"][0]["best_e1rm_kg"] == Decimal("71.61")
    assert b["weeks"][0]["sets"] == 2 and b["weeks"][0]["volume_kg"] == Decimal("612.5")
    assert b["weeks"][1]["change_kg"] == Decimal("2.87")
    assert b["weeks"][2]["change_kg"] == Decimal("5.73")
    # Least-squares slope through (0, 71.61), (1, 74.48), (3, 80.21): 12039 / 4200 = 2.87 kg a
    # week, 4.00 % of the line's start (71.61); about (80.21 - 71.61) / 3.
    assert b["avg_weekly_gain_kg"] == Decimal("2.87")
    assert b["avg_weekly_gain_pct"] == Decimal("4.00")
    s = next(e for e in exercises if e["exercise_name"] == "Squat")
    assert s["avg_weekly_gain_kg"] is None  # one week of data: no trend yet
    chest = next(m for m in muscles if m["muscle"] == "chest")
    assert chest["exercises"] == 2
    week2 = next(w for w in chest["weeks"] if w["week_start"] == mon + timedelta(days=7))
    # Bench +4.01 % (2.87 / 71.61), fly +20.03 % (10x10 = 13.33 -> 12x10 = 16.00): mean 12.02 %.
    assert week2["avg_change_pct"] == Decimal("12.02")
    assert [m["muscle"] for m in muscles] == ["chest", "quads"]


def test_progress_api_from_seeded_six_weeks(client, auth):
    me = auth("member@gymflow.example.com")
    body = client.get(f"{API}/strength/progress?weeks=8", headers=me)
    assert body.status_code == 200, body.text
    data = body.json()
    bench = next(e for e in data["exercises"] if e["exercise_name"] == "Barbell Bench Press")
    assert len(bench["weeks"]) == 6
    assert Decimal(bench["avg_weekly_gain_kg"]) > 0
    assert {m["muscle"] for m in data["muscles"]} >= {"chest", "back", "quads", "shoulders"}


def test_log_sets_and_bodyweight_load(client, auth):
    me = auth("member@gymflow.example.com")
    pullup = next(e for e in client.get(f"{API}/strength/exercises?muscle=back", headers=me).json() if e["name"] == "Pull-up")
    rows = client.post(f"{API}/strength/sets", headers=me, json={"exercise_id": pullup["id"], "weight_kg": "0", "reps": 6, "sets": 3})
    assert rows.status_code == 201, rows.text
    assert len(rows.json()) == 3
    # Neha weighs 58 kg: 58 x ((1 + 6/30) + 36/31) / 2 = 58 x 2196/1860 = 68.48
    assert rows.json()[0]["e1rm_kg"] == "68.48"
    listed = client.get(f"{API}/strength/sets", headers=me).json()
    assert any(s["exercise_name"] == "Pull-up" for s in listed)
    assert client.delete(f"{API}/strength/sets/{rows.json()[0]['id']}", headers=me).status_code == 204
    assert client.post(f"{API}/strength/sets", headers=me, json={"exercise_id": pullup["id"], "weight_kg": "10", "reps": 0}).status_code == 422
    assert client.get(f"{API}/strength/muscles", headers=me).json()[0] == "chest"


def test_reps_above_12_count_as_12():
    """Rep-max formulas break down past ~12 reps; 12 reps is a safe lower bound."""
    assert estimate_1rm(Decimal("100"), 12) == Decimal("142.00")
    assert estimate_1rm(Decimal("100"), 25) == Decimal("142.00")
    assert estimate_1rm(Decimal("100"), 11, 3) == Decimal("142.00")  # reps plus reps left count as 12 too


def test_helper_muscles_count_half():
    bench = SimpleNamespace(id="b", name="Bench", primary_muscle="chest", secondary_list=["triceps", "shoulders"])
    pushdown = SimpleNamespace(id="p", name="Pushdown", primary_muscle="triceps", secondary_list=[])
    mon = date(2026, 11, 2)
    sets = [
        _set(bench, mon, "60", 5), _set(bench, mon + timedelta(days=7), "66", 5),        # +10 %
        _set(pushdown, mon, "20", 10), _set(pushdown, mon + timedelta(days=7), "21", 10),  # 26.67 -> 28.00 kg e1RM
    ]
    _, muscles = build_progress(sets)
    triceps = next(m for m in muscles if m["muscle"] == "triceps")
    assert triceps["exercises"] == 1 and triceps["assisting_exercises"] == 1
    week1 = triceps["weeks"][0]
    assert week1["volume_kg"] == Decimal("350.0")  # pushdown 200 + half of bench 300
    assert week1["sets"] == 1  # only sets of its main exercises
    # Weighted: (pushdown +4.99 % x 1 + bench +10 % x 0.5) / 1.5 = 6.66 % (e1RMs are rounded to 0.01 kg first)
    assert triceps["weeks"][1]["avg_change_pct"] == Decimal("6.66")
    assert next(m for m in muscles if m["muscle"] == "shoulders")["exercises"] == 0


def test_catalogue_exercises_list_their_helper_muscles(client, auth):
    me = auth("member@gymflow.example.com")
    bench = next(e for e in client.get(f"{API}/strength/exercises?muscle=chest", headers=me).json() if e["name"] == "Barbell Bench Press")
    assert bench["secondary_muscles"] == ["triceps", "shoulders"]
    data = client.get(f"{API}/strength/progress?weeks=8", headers=me).json()
    triceps = next(m for m in data["muscles"] if m["muscle"] == "triceps")
    assert triceps["assisting_exercises"] >= 1


def test_bodyweight_exercise_needs_the_members_weight(client, auth):
    coach = auth("trainer@gymflow.example.com")
    sara = next(m for m in client.get(f"{API}/members?q=Sara&status=inactive", headers=coach).json())
    assert sara["body_weight_kg"] is None
    pushup = next(e for e in client.get(f"{API}/strength/exercises?muscle=chest", headers=coach).json() if e["name"] == "Push-up")
    r = client.post(f"{API}/strength/sets", headers=coach, json={"member_id": sara["id"], "exercise_id": pushup["id"], "weight_kg": "0", "reps": 10})
    assert r.status_code == 422 and "body weight" in r.json()["detail"]
    saved = client.put(f"{API}/strength/body-weight", headers=coach, json={"member_id": sara["id"], "body_weight_kg": "55"})
    assert saved.status_code == 200 and saved.json()["body_weight_kg"] == "55.0"
    r = client.post(f"{API}/strength/sets", headers=coach, json={"member_id": sara["id"], "exercise_id": pushup["id"], "weight_kg": "0", "reps": 10})
    assert r.status_code == 201 and r.json()[0]["e1rm_kg"] == "73.33"  # 55 x 4/3: at 10 reps both halves of the formula give 4/3


def test_members_update_their_own_body_weight(client, auth):
    me = auth("member@gymflow.example.com")
    assert client.put(f"{API}/strength/body-weight", headers=me, json={"body_weight_kg": "58.5"}).json()["body_weight_kg"] == "58.5"
    assert client.get(f"{API}/strength/progress", headers=me).json()["body_weight_kg"] == "58.5"
    rohan = next(m for m in client.get(f"{API}/members?q=Rohan", headers=auth()).json())
    assert client.put(f"{API}/strength/body-weight", headers=me, json={"member_id": rohan["id"], "body_weight_kg": "99"}).status_code == 404
    client.put(f"{API}/strength/body-weight", headers=me, json={"body_weight_kg": "58"})


def test_sets_cannot_be_in_the_future(client, auth):
    me = auth("member@gymflow.example.com")
    squat = next(e for e in client.get(f"{API}/strength/exercises?muscle=quads", headers=me).json() if e["name"] == "Back Squat")
    r = client.post(f"{API}/strength/sets", headers=me, json={"exercise_id": squat["id"], "weight_kg": "40", "reps": 5, "performed_on": "2099-01-01"})
    assert r.status_code == 422


def test_gym_exercises_duplicate_edit_and_delete(client, auth):
    coach = auth("trainer@gymflow.example.com")
    body = {"name": "Landmine Press", "primary_muscle": "shoulders", "secondary_muscles": ["chest", "triceps", "shoulders"], "equipment": "barbell"}
    ex = client.post(f"{API}/strength/exercises", headers=coach, json=body)
    assert ex.status_code == 201, ex.text
    assert ex.json()["secondary_muscles"] == ["chest", "triceps"]  # the main muscle is not its own helper
    dup = client.post(f"{API}/strength/exercises", headers=coach, json={**body, "name": "landmine press"})
    assert dup.status_code == 409  # was a 500 before
    edited = client.patch(f"{API}/strength/exercises/{ex.json()['id']}", headers=coach, json={"secondary_muscles": ["triceps"], "equipment": "dumbbell"})
    assert edited.status_code == 200 and edited.json()["secondary_muscles"] == ["triceps"] and edited.json()["equipment"] == "dumbbell"
    shared = next(e for e in client.get(f"{API}/strength/exercises?muscle=chest", headers=coach).json() if e["gym_id"] is None)
    assert client.patch(f"{API}/strength/exercises/{shared['id']}", headers=coach, json={"name": "Mine now"}).status_code == 403
    me = auth("member@gymflow.example.com")
    s = client.post(f"{API}/strength/sets", headers=me, json={"exercise_id": ex.json()["id"], "weight_kg": "20", "reps": 8}).json()[0]
    assert client.delete(f"{API}/strength/exercises/{ex.json()['id']}", headers=coach).status_code == 409
    client.delete(f"{API}/strength/sets/{s['id']}", headers=me)
    assert client.delete(f"{API}/strength/exercises/{ex.json()['id']}", headers=coach).status_code == 204


def test_reps_left_counts_saved_exported_and_limited(client, make_gym):
    """"How many more could you do?" after a set: 0, 1, 2 or 3 (3 means 3 or more). Empty
    means not asked and counts as 0."""
    g = make_gym()
    h = g["headers"]
    m = client.post(f"{API}/members", headers=h, json={"name": "Ravi Reps", "mobile_number": "9555500077", "join_date": "2026-11-01"}).json()
    squat = next(e for e in client.get(f"{API}/strength/exercises?muscle=quads", headers=h).json() if e["name"] == "Back Squat")
    base = {"member_id": m["id"], "exercise_id": squat["id"], "weight_kg": "75", "reps": 10}
    plain = client.post(f"{API}/strength/sets", headers=h, json=base)
    assert plain.status_code == 201, plain.text
    assert plain.json()[0]["reps_left"] is None and plain.json()[0]["e1rm_kg"] == "100.00"
    two_left = client.post(f"{API}/strength/sets", headers=h, json={**base, "reps_left": 2}).json()[0]
    assert two_left["reps_left"] == 2 and two_left["e1rm_kg"] == "106.50"  # counted as 12 reps: 75 x 1.42
    for bad in (-1, 4):
        assert client.post(f"{API}/strength/sets", headers=h, json={**base, "reps_left": bad}).status_code == 422
    listed = client.get(f"{API}/strength/sets?member_id={m['id']}", headers=h).json()
    assert sorted((s["reps_left"] for s in listed), key=lambda v: -1 if v is None else v) == [None, 2]
    rows = client.get(f"{API}/members/{m['id']}/export", headers=h).json()["workout_sets"]
    assert sorted((r["reps_left"] for r in rows), key=lambda v: -1 if v is None else v) == [None, 2]
