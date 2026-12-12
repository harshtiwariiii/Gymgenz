from datetime import date, timedelta
from decimal import Decimal
from types import SimpleNamespace

from app.services.strength_service import build_progress, epley_e1rm

API = "/api/v1"


def test_epley_formula():
    assert epley_e1rm(Decimal("100"), 1) == Decimal("100.00")
    assert epley_e1rm(Decimal("100"), 10) == Decimal("133.33")
    assert epley_e1rm(Decimal("60"), 5) == Decimal("70.00")


def _set(ex, day, weight, reps):
    return SimpleNamespace(exercise_id=ex.id, exercise=ex, performed_on=day, weight_kg=Decimal(weight), reps=reps, e1rm_kg=epley_e1rm(Decimal(weight), reps))


def test_weekly_progress_per_exercise_and_muscle():
    bench = SimpleNamespace(id="b", name="Bench", primary_muscle="chest")
    fly = SimpleNamespace(id="f", name="Fly", primary_muscle="chest")
    squat = SimpleNamespace(id="s", name="Squat", primary_muscle="quads")
    mon = date(2026, 11, 2)  # a Monday
    sets = [
        _set(bench, mon, "60", 5), _set(bench, mon + timedelta(days=2), "62.5", 5),          # week 1 best: 62.5x5 = 72.92
        _set(bench, mon + timedelta(days=7), "65", 5),                                        # week 2: 75.83
        _set(bench, mon + timedelta(days=21), "70", 5),                                       # week 4: 81.67 (week 3 skipped)
        _set(fly, mon, "10", 10), _set(fly, mon + timedelta(days=7), "12", 10),
        _set(squat, mon, "80", 5),
    ]
    exercises, muscles = build_progress(sets)
    b = next(e for e in exercises if e["exercise_name"] == "Bench")
    assert [w["week_start"] for w in b["weeks"]] == [mon, mon + timedelta(days=7), mon + timedelta(days=21)]
    assert b["weeks"][0]["best_e1rm_kg"] == Decimal("72.92")
    assert b["weeks"][0]["sets"] == 2 and b["weeks"][0]["volume_kg"] == Decimal("612.5")
    assert b["weeks"][1]["change_kg"] == Decimal("2.91")
    assert b["weeks"][2]["change_kg"] == Decimal("5.84")
    # (81.67 - 72.92) / 3 weeks = 2.92 kg a week, 4.00 % of the starting e1RM.
    assert b["avg_weekly_gain_kg"] == Decimal("2.92")
    assert b["avg_weekly_gain_pct"] == Decimal("4.00")
    s = next(e for e in exercises if e["exercise_name"] == "Squat")
    assert s["avg_weekly_gain_kg"] is None  # one week of data: no trend yet
    chest = next(m for m in muscles if m["muscle"] == "chest")
    assert chest["exercises"] == 2
    week2 = next(w for w in chest["weeks"] if w["week_start"] == mon + timedelta(days=7))
    # Bench +3.99 %, fly +20.03 % week over week: mean 12.01 %.
    assert week2["avg_change_pct"] == Decimal("12.01")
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
    # Neha weighs 58 kg: 58 x (1 + 6/30) = 69.6
    assert rows.json()[0]["e1rm_kg"] == "69.60"
    listed = client.get(f"{API}/strength/sets", headers=me).json()
    assert any(s["exercise_name"] == "Pull-up" for s in listed)
    assert client.delete(f"{API}/strength/sets/{rows.json()[0]['id']}", headers=me).status_code == 204
    assert client.post(f"{API}/strength/sets", headers=me, json={"exercise_id": pullup["id"], "weight_kg": "10", "reps": 0}).status_code == 422
    assert client.get(f"{API}/strength/muscles", headers=me).json()[0] == "chest"
