"""Personal training: quick typed logging, body-weight history, insights and records."""

from datetime import date, timedelta
from decimal import Decimal
from types import SimpleNamespace as N

from app.core.timeutils import gym_today
from app.seed import EXERCISES
from app.services.body_service import WeightTimeline, pace_verdict, rolling_average, weekly_rate
from app.services.insights import build_insights, deload_weight, increment, next_hint
from app.services.quicklog import format_sets, parse, parse_day

API = "/api/v1"
TODAY = date(2026, 12, 13)  # a Sunday
CATALOGUE = [N(id=name, gym_id=None, name=name, name_hi=None, primary_muscle=m, secondary_list=[h for h in helpers.split(",") if h], equipment=e)
             for name, m, helpers, e in EXERCISES]
BY_NAME = {e.name: e for e in CATALOGUE}


def _parse(text: str, today: date = TODAY):
    return parse(text, CATALOGUE, today, today)


def _sets(line):
    return [(str(s.weight_kg), s.reps) for s in line.sets]


# --- Parser -----------------------------------------------------------------------

def test_quick_log_formats():
    lines = _parse("""
        bench 60x8x3
        squat 100 5x5
        bench 60x8,8,7
        ohp 40x8 42.5x6
        bench 135lb x5
        rdl 3 sets x 8 reps 80kg
        hammer curls 12.5 x 10 x 2   # comment
    """)
    assert [line.exercise.name for line in lines] == ["Barbell Bench Press", "Back Squat", "Barbell Bench Press", "Overhead Press",
                                                     "Barbell Bench Press", "Romanian Deadlift", "Hammer Curl"]
    assert _sets(lines[0]) == [("60.00", 8)] * 3
    assert _sets(lines[1]) == [("100.00", 5)] * 5  # sets x reps, then the weight
    assert _sets(lines[2]) == [("60.00", 8), ("60.00", 8), ("60.00", 7)]
    assert _sets(lines[3]) == [("40.00", 8), ("42.50", 6)]
    assert _sets(lines[4]) == [("61.23", 5)] and "lb" in lines[4].note
    assert _sets(lines[5]) == [("80.00", 8)] * 3
    assert _sets(lines[6]) == [("12.50", 10)] * 2


def test_quick_log_bodyweight_moves():
    lines = _parse("pullup +10x8\npullup 3x8\npushups 20,18,15\ndips bw x10\npull-ups x6x2")
    assert _sets(lines[0]) == [("10.00", 8)]  # "+" means added weight
    assert _sets(lines[1]) == [("0.00", 8)] * 3  # no "+": sets x reps
    assert _sets(lines[2]) == [("0.00", 20), ("0.00", 18), ("0.00", 15)]
    assert _sets(lines[3]) == [("0.00", 10)]
    assert _sets(lines[4]) == [("0.00", 6)] * 2


def test_quick_log_names_dates_body_and_errors():
    lines = _parse("bp 50x5\nlat pull 40x12\nbnech 50x5\nyesterday\ndl 100x5\nbw 72.5\nwaist 32in\nleg 50x10\ncurl 20\nzumba 5x5\nrow 60x8x3,7")
    by_text = {line.text: line for line in lines}
    assert by_text["bp 50x5"].exercise.name == "Barbell Bench Press"
    assert by_text["lat pull 40x12"].exercise.name == "Lat Pulldown"  # every word starts a word of one exercise
    assert by_text["bnech 50x5"].exercise.name == "Barbell Bench Press"  # close spelling
    assert by_text["yesterday"].kind == "date" and by_text["dl 100x5"].day == TODAY - timedelta(days=1)
    assert by_text["bw 72.5"].body == {"weight_kg": Decimal("72.5")}
    assert by_text["waist 32in"].body == {"waist_cm": Decimal("81.3")}
    assert "could be" in by_text["leg 50x10"].error and "Leg Press" in by_text["leg 50x10"].error
    assert "reps" in by_text["curl 20"].error  # a weight with no reps
    assert "No exercise" in by_text["zumba 5x5"].error
    assert by_text["row 60x8x3,7"].error


def test_dates_are_day_first_and_never_ahead():
    assert parse_day("12/12", TODAY) == date(2026, 12, 12)
    assert parse_day("28/12", date(2027, 1, 5)) == date(2026, 12, 28)  # last December, not next
    assert parse_day("2026-11-30", TODAY) == date(2026, 11, 30)
    assert parse_day("mon", TODAY) == date(2026, 12, 7) and parse_day("sunday", TODAY) == TODAY
    assert parse_day("satellite", TODAY) is None and parse_day("31/02", TODAY) is None
    assert _parse("2099-01-01\nbench 60x5")[0].error


def test_format_sets_reads_back():
    text = format_sets([(Decimal("60"), 8), (Decimal("60"), 8), (Decimal("62.5"), 6)], False)
    assert text == "60x8,8 62.5x6"
    assert _sets(_parse(f"bench {text}")[0]) == [("60.00", 8), ("60.00", 8), ("62.50", 6)]
    bw = format_sets([(Decimal("0"), 12), (Decimal("0"), 10), (Decimal("10"), 6)], True)
    assert bw == "x12,10 +10x6"
    assert _sets(_parse(f"pullup {bw}")[0]) == [("0.00", 12), ("0.00", 10), ("10.00", 6)]


# --- Coaching rules ---------------------------------------------------------------

def test_next_weight_follows_double_progression():
    bench, squat, pullup = BY_NAME["Barbell Bench Press"], BY_NAME["Back Squat"], BY_NAME["Pull-up"]
    assert increment(bench) == Decimal("2.5") and increment(squat) == Decimal(5) and increment(BY_NAME["Deadlift"]) == Decimal(5)
    hint = next_hint(bench, [(Decimal(60), 8), (Decimal(60), 8), (Decimal(60), 7)])
    assert (hint["weight_kg"], hint["reps"]) == (Decimal(60), 8)  # the weakest set at the top weight gets one more rep
    assert next_hint(bench, [(Decimal(60), 12), (Decimal(60), 12)])["weight_kg"] == Decimal("62.5")  # 12 reps: go heavier
    assert next_hint(squat, [(Decimal(100), 5)] * 5)["weight_kg"] == Decimal(105)  # heavy fives: add weight now
    assert next_hint(pullup, [(Decimal(0), 8)])["text"] == "Bodyweight × 9"
    assert next_hint(pullup, [(Decimal(0), 12)])["weight_kg"] == Decimal("2.5")
    assert deload_weight(bench, Decimal(85)) == Decimal("75")  # 90% (76.5) rounded down to a 2.5 kg jump


def _row(ex, day, weight, reps, load=None):
    from app.services.strength_service import estimate_1rm
    load = Decimal(load if load is not None else weight)
    return N(exercise_id=ex.id, performed_on=day, weight_kg=Decimal(weight), load_kg=load, reps=reps, e1rm_kg=estimate_1rm(load, reps))


def test_insights_records_plateau_balance_and_calendar():
    bench, row, squat = BY_NAME["Barbell Bench Press"], BY_NAME["Barbell Row"], BY_NAME["Back Squat"]
    monday = date(2026, 12, 7)
    rows = []
    # Bench: 3 good weeks, then 3 weeks stuck below the best.
    for i, w in enumerate(["60", "62.5", "65", "62.5", "65", "62.5"]):
        rows.append(_row(bench, monday - timedelta(weeks=5 - i), w, 8 if i != 2 else 6))
    rows.append(_row(bench, monday - timedelta(weeks=3), "65", 8))  # week 3 best: 65x8 = 65 x 2182/1740 = 81.51
    for i in range(6):
        rows.append(_row(squat, monday - timedelta(weeks=5 - i), str(80 + 5 * i), 5))
        rows.append(_row(squat, monday - timedelta(weeks=5 - i), str(80 + 5 * i), 5))
    rows.append(_row(row, monday, "50", 10))
    rows.sort(key=lambda r: r.performed_on)
    exercises = {e.id: e for e in CATALOGUE}
    data = build_insights(rows, exercises, TODAY, lambda d: Decimal(70), weeks=8)

    records = {r["exercise_name"]: r for r in data["records"]}
    sq = records["Back Squat"]
    assert sq["best_e1rm_kg"] == Decimal("120.31") and sq["heaviest_kg"] == Decimal("105.00") and sq["sessions"] == 6
    # 80x5 = 80 x 2200/1920 = 91.67 -> 105x5 = 120.31 (120.3125): (120.31 - 91.67) / 91.67 = 31.24 %
    assert sq["new_pr"] and sq["gain_pct"] == Decimal("31.24")
    assert sq["relative_to_bw"] == Decimal("1.72") and sq["next"]["weight_kg"] == Decimal(110)  # 120.31 / 70
    assert records["Barbell Bench Press"]["plateau"] and not sq["plateau"]
    assert any(t["kind"] == "plateau" and "Barbell Bench Press" in t["text"] for t in data["tips"])

    quads = next(m for m in data["muscle_sets"] if m["muscle"] == "quads")
    assert quads["this_week"] == Decimal("2.0") and quads["avg_4w"] == Decimal("2.0") and quads["status"] == "low"
    hams = next(m for m in data["muscle_sets"] if m["muscle"] == "hamstrings")
    assert hams["this_week"] == Decimal("1.0")  # two squat sets, half each for the helper

    push_pull = next(b for b in data["balance"] if b["name"] == "push_pull")
    assert push_pull["tone"] == "warn" and push_pull["a"] == 5 and push_pull["b"] == 1
    assert next(b for b in data["balance"] if b["name"] == "quad_ham")["tone"] == "warn"

    assert data["streak_weeks"] == 6 and data["days_this_week"] == 1
    assert {n["muscle"] for n in data["neglected"]} >= {"calves", "biceps", "hamstrings"}
    assert data["calendar"][-1] == {"day": monday, "sets": 4}  # bench, two squats, a row
    assert data["monthly"][-1]["month"] == "2026-12"


def test_weight_trend_maths():
    start = date(2026, 11, 1)
    points = [(start + timedelta(days=i), Decimal("70") + Decimal("0.05") * i) for i in range(0, 29, 2)]
    assert weekly_rate(points, start + timedelta(days=28)) == Decimal("0.35")  # 0.05 kg a day
    assert weekly_rate(points[:2], start + timedelta(days=2)) is None  # two weigh-ins are not a trend
    avg = rolling_average([(start, Decimal(70)), (start + timedelta(days=3), Decimal(71)), (start + timedelta(days=9), Decimal(72))])
    assert avg == [Decimal("70.00"), Decimal("70.50"), Decimal("71.50")]  # day 9 still sees day 3
    assert pace_verdict("gain", Decimal("0.3"))[0] == "good" and pace_verdict("gain", Decimal("0.9"))[0] == "warn"
    assert pace_verdict("lose", Decimal("-0.5"))[0] == "good" and pace_verdict("lose", Decimal("-1.5"))[0] == "warn"
    assert pace_verdict("maintain", Decimal("0.1"))[0] == "good" and pace_verdict(None, Decimal("0.1"))[0] == "info"
    line = WeightTimeline([(date(2026, 12, 1), Decimal(70)), (date(2026, 12, 10), Decimal(72))])
    assert line.on(date(2026, 11, 1)) == 70 and line.on(date(2026, 12, 9)) == 70 and line.on(date(2026, 12, 10)) == 72
    assert WeightTimeline([], Decimal(65)).on(TODAY) == 65 and WeightTimeline([]).on(TODAY) is None


# --- API --------------------------------------------------------------------------

def _fresh_member(client, make_gym, name="Arjun Lifter", weight=None):
    g = make_gym()
    body = {"name": name, "mobile_number": "9555500011", "join_date": "2026-11-01", **({"body_weight_kg": weight} if weight else {})}
    m = client.post(f"{API}/members", headers=g["headers"], json=body)
    assert m.status_code == 201, m.text
    return g["headers"], m.json()


def test_quick_log_preview_then_save(client, make_gym):
    h, m = _fresh_member(client, make_gym)
    text = "bench 60x8x3\nbw 70\npullup +5x6,5\nsquat 100 5x5"
    preview = client.post(f"{API}/strength/quick-log", headers=h, json={"member_id": m["id"], "text": text})
    assert preview.status_code == 200, preview.text
    data = preview.json()
    assert not data["saved"] and data["errors"] == 0 and client.get(f"{API}/strength/sets?member_id={m['id']}", headers=h).json() == []
    pullup = next(line for line in data["lines"] if line["exercise_name"] == "Pull-up")
    assert pullup["sets"][0]["load_kg"] == "75.00"  # the typed body weight counts in the same entry

    saved = client.post(f"{API}/strength/quick-log", headers=h, json={"member_id": m["id"], "text": text, "dry_run": False}).json()
    assert saved["saved"] and saved["sets_saved"] == 10 and saved["body_saved"] == 1
    assert client.get(f"{API}/strength/body?member_id={m['id']}", headers=h).json()["latest_weight_kg"] == "70.0"

    again = client.post(f"{API}/strength/quick-log", headers=h, json={"member_id": m["id"], "text": "bench 62.5x8", "dry_run": True}).json()
    line = again["lines"][0]
    assert line["new_pr"] and again["new_prs"] == ["Barbell Bench Press"]
    assert line["last"] is None  # the earlier bench was today, so "last time" starts before today
    last = client.get(f"{API}/strength/quick-log/last?member_id={m['id']}", headers=h).json()
    assert last["text"].splitlines() == ["Barbell Bench Press 60x8,8,8", "Pull-up +5x6,5", "Back Squat 100x5,5,5,5,5"]


def test_quick_log_saves_nothing_when_a_line_is_wrong(client, make_gym):
    h, m = _fresh_member(client, make_gym)
    r = client.post(f"{API}/strength/quick-log", headers=h, json={"member_id": m["id"], "text": "bench 60x8\nzumba 5x5", "dry_run": False})
    assert r.status_code == 422 and "Line 2" in r.json()["detail"]
    r = client.post(f"{API}/strength/quick-log", headers=h, json={"member_id": m["id"], "text": "pullup x8", "dry_run": False})
    assert r.status_code == 422 and "body weight" in r.json()["detail"]  # no weight saved yet
    assert client.get(f"{API}/strength/sets?member_id={m['id']}", headers=h).json() == []
    r = client.post(f"{API}/strength/quick-log", headers=h, json={"member_id": m["id"], "text": "# just a note", "dry_run": False})
    assert r.status_code == 422


def test_bodyweight_sets_use_the_weight_of_their_day(client, make_gym):
    h, m = _fresh_member(client, make_gym, weight="80")  # the member form's weight is today's weigh-in
    today = gym_today("Asia/Kolkata")
    ten_days_ago = (today - timedelta(days=10)).isoformat()
    assert client.post(f"{API}/strength/body", headers=h, json={"member_id": m["id"], "logged_on": ten_days_ago, "weight_kg": "75"}).status_code == 200
    pullup = next(e for e in client.get(f"{API}/strength/exercises?muscle=back", headers=h).json() if e["name"] == "Pull-up")
    past = client.post(f"{API}/strength/sets", headers=h, json={"member_id": m["id"], "exercise_id": pullup["id"], "weight_kg": "0", "reps": 5, "performed_on": ten_days_ago})
    assert past.json()[0]["load_kg"] == "75.00"  # not today's 80
    # Correcting that day's weigh-in re-scores the set.
    client.post(f"{API}/strength/body", headers=h, json={"member_id": m["id"], "logged_on": ten_days_ago, "weight_kg": "76"})
    rescored = client.get(f"{API}/strength/sets?member_id={m['id']}&date_from={ten_days_ago}", headers=h).json()[0]
    assert rescored["load_kg"] == "76.00" and rescored["e1rm_kg"] == "87.08"  # 76 x 2200/1920 = 87.083
    member = client.get(f"{API}/members/{m['id']}", headers=h).json()
    assert member["body_weight_kg"] == "80.0"  # still the latest weigh-in



def test_rescored_bodyweight_sets_keep_their_reps_left(client, make_gym):
    """A weigh-in correction re-scores old pull-ups with the reps the member could still do."""
    h, m = _fresh_member(client, make_gym, weight="80")
    day = (gym_today("Asia/Kolkata") - timedelta(days=3)).isoformat()
    client.post(f"{API}/strength/body", headers=h, json={"member_id": m["id"], "logged_on": day, "weight_kg": "75"})
    pullup = next(e for e in client.get(f"{API}/strength/exercises?muscle=back", headers=h).json() if e["name"] == "Pull-up")
    s = client.post(f"{API}/strength/sets", headers=h, json={"member_id": m["id"], "exercise_id": pullup["id"], "weight_kg": "0", "reps": 5, "reps_left": 2,
                                                               "performed_on": day}).json()[0]
    assert s["e1rm_kg"] == "91.25"  # 75 x 7 reps: 75 x 2190/1800 = 91.25
    client.post(f"{API}/strength/body", headers=h, json={"member_id": m["id"], "logged_on": day, "weight_kg": "76"})
    again = next(x for x in client.get(f"{API}/strength/sets?member_id={m['id']}&date_from={day}", headers=h).json() if x["id"] == s["id"])
    assert again["load_kg"] == "76.00" and again["reps_left"] == 2 and again["e1rm_kg"] == "92.47"  # 76 x 2190/1800 = 92.467

def test_body_log_merges_measurements_and_validates(client, make_gym):
    h, m = _fresh_member(client, make_gym)
    day = (gym_today("Asia/Kolkata") - timedelta(days=1)).isoformat()
    first = client.post(f"{API}/strength/body", headers=h, json={"member_id": m["id"], "logged_on": day, "weight_kg": "68.4"}).json()
    second = client.post(f"{API}/strength/body", headers=h, json={"member_id": m["id"], "logged_on": day, "waist_cm": "80", "arm_cm": "33.5"}).json()
    assert first["id"] == second["id"] and second["weight_kg"] == "68.4" and second["waist_cm"] == "80.0"
    assert client.post(f"{API}/strength/body", headers=h, json={"member_id": m["id"]}).status_code == 422
    assert client.post(f"{API}/strength/body", headers=h, json={"member_id": m["id"], "weight_kg": "500"}).status_code == 422
    assert client.post(f"{API}/strength/body", headers=h, json={"member_id": m["id"], "logged_on": "2099-01-01", "weight_kg": "70"}).status_code == 422
    summary = client.get(f"{API}/strength/body?member_id={m['id']}", headers=h).json()
    assert summary["measurements"][0]["field"] == "waist_cm" and len(summary["entries"]) == 1
    assert client.delete(f"{API}/strength/body/{first['id']}", headers=h).status_code == 204
    assert client.get(f"{API}/strength/body?member_id={m['id']}", headers=h).json()["entries"] == []


def test_seeded_member_body_trend_goal_and_protein(client, auth):
    me = auth("member@gymflow.example.com")
    data = client.get(f"{API}/strength/body", headers=me).json()
    assert data["goal"] == "gain" and data["target_weight_kg"] == "60.0"
    assert len(data["points"]) == 17 and data["latest_weight_kg"] == "58.0"
    assert Decimal(data["weekly_rate_kg"]) > 0 and data["pace"] == "good"  # about 0.3% a week: a lean gain
    assert data["weeks_to_target"] and data["weeks_to_target"] > 5
    assert Decimal(data["protein_g_per_kg"]) > 0 and data["protein_days"] >= 1 and data["protein_advice"]
    assert {m["field"] for m in data["measurements"]} == {"waist_cm", "chest_cm", "arm_cm", "thigh_cm"}
    arm = next(m for m in data["measurements"] if m["field"] == "arm_cm")
    assert arm["change"] == "1.0"
    lose = client.put(f"{API}/strength/body/goal", headers=me, json={"weight_goal": "lose", "target_weight_kg": "55"}).json()
    assert lose["goal"] == "lose" and lose["pace"] == "warn"  # gaining while aiming to lose
    client.put(f"{API}/strength/body/goal", headers=me, json={"weight_goal": "gain", "target_weight_kg": "60"})


def test_seeded_member_insights_and_all_time_progress(client, auth):
    me = auth("member@gymflow.example.com")
    data = client.get(f"{API}/strength/insights", headers=me)
    assert data.status_code == 200, data.text
    data = data.json()
    bench = next(r for r in data["records"] if r["exercise_name"] == "Barbell Bench Press")
    assert bench["sessions"] >= 6 and Decimal(bench["gain_pct"]) > 30 and bench["relative_to_bw"]
    assert bench["next"]["text"] and bench["last_sets"]
    assert data["streak_weeks"] >= 6 and data["calendar"]
    assert any(n["muscle"] == "calves" for n in data["neglected"])
    assert data["target_sets"] == [10, 20] and data["monthly"]
    everything = client.get(f"{API}/strength/progress?weeks=520", headers=me).json()
    assert date.fromisoformat(everything["from_week"]) >= gym_today("Asia/Kolkata") - timedelta(weeks=7)  # starts at the first workout
    assert client.get(f"{API}/strength/progress?weeks=521", headers=me).status_code == 422


def test_body_and_insights_stay_inside_the_member_and_gym(client, auth, gym_b):
    me = auth("member@gymflow.example.com")
    rohan = next(m for m in client.get(f"{API}/members?q=Rohan", headers=auth()).json())
    assert client.get(f"{API}/strength/body?member_id={rohan['id']}", headers=me).status_code == 404
    assert client.get(f"{API}/strength/insights?member_id={rohan['id']}", headers=me).status_code == 404
    assert client.post(f"{API}/strength/quick-log", headers=me, json={"member_id": rohan["id"], "text": "bench 60x5"}).status_code == 404
    assert client.get(f"{API}/strength/body", headers=auth("trainer@gymflow.example.com")).status_code == 422  # staff name a member
    own_log = client.get(f"{API}/strength/body", headers=me).json()["entries"][0]
    assert client.delete(f"{API}/strength/body/{own_log['id']}", headers=gym_b["headers"]).status_code == 404


def test_export_and_erasure_cover_body_logs(client, make_gym):
    h, m = _fresh_member(client, make_gym, weight="66")
    client.put(f"{API}/strength/body/goal", headers=h, json={"member_id": m["id"], "weight_goal": "lose"})
    exported = client.get(f"{API}/members/{m['id']}/export", headers=h).json()
    assert exported["body_logs"][0]["weight_kg"] == "66.0" and exported["profile"]["weight_goal"] == "lose"
    assert client.post(f"{API}/members/{m['id']}/erase", headers=h).status_code == 200
    summary = client.get(f"{API}/strength/body?member_id={m['id']}", headers=h).json()
    assert summary["entries"] == [] and summary["goal"] is None and summary["latest_weight_kg"] is None
