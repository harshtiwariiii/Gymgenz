"""Members' own private exercises. There are three kinds of exercise:

shared   gym_id empty                   every gym; nobody changes them
gym      gym_id set, member_id empty    everyone in the gym; owner and trainers change them
private  gym_id and member_id set       the member, plus owner and trainers when they open that member
"""

import itertools
from itertools import permutations
from types import SimpleNamespace as N

from app.services.quicklog import ExerciseMatcher

API = "/api/v1"
_gyms = itertools.count(1)
LANDMINE = {"name": "Landmine Press", "primary_muscle": "shoulders", "secondary_muscles": ["triceps"], "equipment": "barbell"}


def _gym(client, make_gym, auth):
    """A fresh gym: owner, trainer, receptionist, and two members with their own logins."""
    g = make_gym()
    h = g["headers"]
    i = next(_gyms)
    staff = {}
    for role in ("trainer", "receptionist"):
        email = f"own-ex-{role}-{i}@example.com"
        r = client.post(f"{API}/users", headers=h, json={"name": f"{role.title()} Person", "email": email, "password": "staff-pass-1", "role": role})
        assert r.status_code == 201, r.text
        staff[role] = auth(email, "staff-pass-1")
    members = []
    for n, (name, mobile) in enumerate((("Asha Own", "9555700001"), ("Bela Own", "9555700002"))):
        m = client.post(f"{API}/members", headers=h, json={"name": name, "mobile_number": mobile, "join_date": "2026-11-01"})
        assert m.status_code == 201, m.text
        email = f"own-ex-member{n}-{i}@example.com"
        assert client.post(f"{API}/members/{m.json()['id']}/login", headers=h, json={"email": email, "password": "member-pass-1"}).status_code == 201
        members.append((m.json()["id"], auth(email, "member-pass-1")))
    (a_id, a), (b_id, b) = members
    return N(i=i, gym_id=g["gym"]["id"], owner=h, trainer=staff["trainer"], desk=staff["receptionist"], a=a, a_id=a_id, b=b, b_id=b_id)


def _list(client, headers, member_id=None) -> list[tuple[str, str | None]]:
    r = client.get(f"{API}/strength/exercises" + (f"?member_id={member_id}" if member_id else ""), headers=headers)
    assert r.status_code == 200, r.text
    return [(e["name"], e["member_id"]) for e in r.json()]


def _add(client, headers, body=LANDMINE, status=201):
    r = client.post(f"{API}/strength/exercises", headers=headers, json=body)
    assert r.status_code == status, r.text
    return r.json()


def test_members_add_their_own_and_two_members_may_share_a_name(client, make_gym, auth):
    t = _gym(client, make_gym, auth)
    mine = _add(client, t.a)
    assert (mine["gym_id"], mine["member_id"]) == (t.gym_id, t.a_id)  # never from the client: the body has no member_id
    theirs = _add(client, t.b, {**LANDMINE, "name": "landmine press"})
    assert theirs["member_id"] == t.b_id

    assert ("Landmine Press", t.a_id) in _list(client, t.a) and ("landmine press", t.b_id) not in _list(client, t.a)
    assert ("landmine press", t.b_id) in _list(client, t.b) and ("Landmine Press", t.a_id) not in _list(client, t.b)
    assert client.get(f"{API}/strength/exercises?member_id={t.b_id}", headers=t.a).status_code == 404  # only her own list
    dup = client.post(f"{API}/strength/exercises", headers=t.a, json={**LANDMINE, "name": "LANDMINE PRESS"})
    assert dup.status_code == 409 and "you already" in dup.json()["detail"].lower()  # her own name, any case


def test_coaches_see_a_members_exercises_only_when_they_open_that_member(client, make_gym, auth):
    t = _gym(client, make_gym, auth)
    mine = _add(client, t.a)
    for coach in (t.trainer, t.owner):
        assert ("Landmine Press", t.a_id) not in _list(client, coach)  # the gym's list
        assert ("Landmine Press", t.a_id) in _list(client, coach, t.a_id)
        assert ("Landmine Press", t.a_id) not in _list(client, coach, t.b_id)

    # A coach adds to the gym's list: allowed even though a member uses the name privately, so nothing gives her name away.
    gym_ex = _add(client, t.trainer)
    assert (gym_ex["gym_id"], gym_ex["member_id"]) == (t.gym_id, None)
    assert ("Landmine Press", None) in _list(client, t.b)
    clash = client.post(f"{API}/strength/exercises", headers=t.b, json={**LANDMINE, "name": "landmine PRESS"})
    assert clash.status_code == 409 and "gym" in clash.json()["detail"].lower()  # the gym's list has it
    assert sorted((m for n, m in _list(client, t.a) if n == "Landmine Press"), key=lambda m: m or "") == [None, t.a_id]  # hers and the gym's
    assert mine["id"] != gym_ex["id"]


def test_a_private_exercise_stays_with_its_member(client, make_gym, auth, gym_b):
    t = _gym(client, make_gym, auth)
    ex = _add(client, t.a)
    url = f"{API}/strength/exercises/{ex['id']}"
    a_set = {"exercise_id": ex["id"], "weight_kg": "20", "reps": 8}

    assert client.post(f"{API}/strength/sets", headers=t.b, json=a_set).status_code == 404  # another member can't log it
    assert client.post(f"{API}/strength/sets", headers=t.trainer, json={**a_set, "member_id": t.b_id}).status_code == 404  # not even for her
    assert client.post(f"{API}/strength/sets", headers=gym_b["headers"], json={**a_set, "member_id": gym_b["member"]["id"]}).status_code == 404
    # "last time" first decides whose history: an owner who doesn't train here must name a member (422), the desk can't open one (403).
    for who, member_id, last_status in ((t.b, None, 404), (gym_b["headers"], None, 422), (gym_b["headers"], gym_b["member"]["id"], 404),
                                        (t.desk, None, 403), (t.owner, None, 422)):
        q = f"?member_id={member_id}" if member_id else ""
        assert client.patch(url + q, headers=who, json={"name": "Taken Over"}).status_code == 404, (member_id, last_status)
        assert client.delete(url + q, headers=who).status_code == 404, (member_id, last_status)
        assert client.get(f"{url}/last{q}", headers=who).status_code == last_status, (member_id, last_status)
    assert ("Landmine Press", t.a_id) not in _list(client, gym_b["headers"])
    assert client.get(f"{url}/last", headers=t.b).status_code == 404

    assert client.post(f"{API}/strength/sets", headers=t.a, json=a_set).status_code == 201  # she can
    assert client.post(f"{API}/strength/sets", headers=t.trainer, json={**a_set, "member_id": t.a_id}).status_code == 201  # her coach, for her
    assert client.get(f"{url}/last?member_id={t.a_id}", headers=t.trainer).status_code == 200


def test_who_changes_which_exercise(client, make_gym, auth):
    t = _gym(client, make_gym, auth)
    own = _add(client, t.a)
    gym_ex = _add(client, t.trainer, {"name": "Low Cable Fly", "primary_muscle": "chest", "equipment": "cable"})
    shared = next(e for e in client.get(f"{API}/strength/exercises?muscle=chest", headers=t.a).json() if e["gym_id"] is None)
    own_url, gym_url = f"{API}/strength/exercises/{own['id']}", f"{API}/strength/exercises/{gym_ex['id']}"

    edited = client.patch(own_url, headers=t.a, json={"equipment": "dumbbell"})
    assert edited.status_code == 200, edited.text
    assert (edited.json()["equipment"], edited.json()["member_id"]) == ("dumbbell", t.a_id)
    assert client.patch(gym_url, headers=t.a, json={"name": "My Fly"}).status_code == 403  # the gym's list is the coaches'
    assert client.delete(gym_url, headers=t.a).status_code == 403
    assert client.patch(gym_url, headers=t.desk, json={"name": "My Fly"}).status_code == 403
    assert client.patch(f"{API}/strength/exercises/{shared['id']}", headers=t.a, json={"name": "Mine now"}).status_code == 403
    assert client.patch(gym_url, headers=t.trainer, json={"equipment": "machine"}).status_code == 200

    renamed = client.patch(f"{own_url}?member_id={t.a_id}", headers=t.trainer, json={"name": "Kneeling Landmine Press"})  # her coach, opening her
    assert renamed.status_code == 200 and renamed.json()["member_id"] == t.a_id
    assert client.patch(own_url, headers=t.a, json={"name": "low cable FLY"}).status_code == 409  # the gym's name
    _add(client, t.a, {**LANDMINE, "name": "Viking Press"})
    assert client.patch(own_url, headers=t.a, json={"name": "viking press"}).status_code == 409  # her other one
    assert client.patch(own_url, headers=t.a, json={"name": "KNEELING landmine press"}).status_code == 200  # its own name in another case

    s = client.post(f"{API}/strength/sets", headers=t.a, json={"exercise_id": own["id"], "weight_kg": "20", "reps": 8}).json()[0]
    refused = client.delete(own_url, headers=t.a)
    assert refused.status_code == 409 and refused.json()["detail"].startswith("1 logged set uses this exercise, so it can't be deleted.")
    s2 = client.post(f"{API}/strength/sets", headers=t.a, json={"exercise_id": own["id"], "weight_kg": "20", "reps": 8}).json()[0]
    assert client.delete(own_url, headers=t.a).json()["detail"].startswith("2 logged sets use this exercise,")
    client.delete(f"{API}/strength/sets/{s2['id']}", headers=t.a)
    client.delete(f"{API}/strength/sets/{s['id']}", headers=t.a)
    assert client.delete(own_url, headers=t.a).status_code == 204
    assert client.get(f"{own_url}/last", headers=t.a).status_code == 404


def test_the_front_desk_adds_private_exercises_only_for_their_own_training(client, make_gym, auth):
    t = _gym(client, make_gym, auth)
    assert client.post(f"{API}/strength/exercises", headers=t.desk, json=LANDMINE).status_code == 403  # not training here yet
    linked = client.post(f"{API}/account/member", headers=t.desk, json={"mobile_number": "9555700009"})
    assert linked.status_code == 200, linked.text
    desk_member = linked.json()["member"]["id"]
    ex = _add(client, t.desk)
    assert ex["member_id"] == desk_member
    assert ("Landmine Press", desk_member) not in _list(client, t.trainer)
    assert ("Landmine Press", desk_member) in _list(client, t.trainer, desk_member)
    assert ("Landmine Press", desk_member) in _list(client, t.desk)


def test_up_to_50_own_exercises_each(client, make_gym, auth):
    t = _gym(client, make_gym, auth)
    for n in range(50):
        _add(client, t.a, {"name": f"Own Move {n:02d}", "primary_muscle": "core", "equipment": "other"})
    over = client.post(f"{API}/strength/exercises", headers=t.a, json={"name": "Own Move 50", "primary_muscle": "core", "equipment": "other"})
    assert over.status_code == 409 and "50" in over.json()["detail"]
    _add(client, t.b, {"name": "Own Move 50", "primary_muscle": "core", "equipment": "other"})  # the limit is per member
    _add(client, t.trainer, {"name": "Gym Move 50", "primary_muscle": "core", "equipment": "other"})  # and not for the gym's list


def test_typed_logging_finds_your_own_exercise_first(client, make_gym, auth):
    t = _gym(client, make_gym, auth)
    shared = next(e for e in client.get(f"{API}/strength/exercises?muscle=glutes", headers=t.a).json() if e["name"] == "Hip Thrust" and e["gym_id"] is None)
    own = _add(client, t.a, {"name": "Hip Thrust", "primary_muscle": "glutes", "equipment": "barbell"})  # the shared list may share a name
    gym_ex = _add(client, t.trainer, {"name": "Hip Thrust", "primary_muscle": "glutes", "equipment": "machine"})
    landmine = _add(client, t.a)

    def typed(headers, text, member_id=None):
        body = {"text": text, **({"member_id": member_id} if member_id else {})}
        r = client.post(f"{API}/strength/quick-log", headers=headers, json=body)
        assert r.status_code == 200, r.text
        return r.json()["lines"][0]

    assert typed(t.a, "hip thrust 60x10")["exercise_id"] == own["id"]  # hers, then the gym's, then shared
    assert typed(t.b, "hip thrust 60x10")["exercise_id"] == gym_ex["id"]
    assert typed(t.trainer, "hip thrust 60x10", t.a_id)["exercise_id"] == own["id"]
    assert typed(t.a, "landmine 40x8")["exercise_id"] == landmine["id"]
    missing = typed(t.b, "landmine press 40x8")  # Asha's, not Bela's
    assert missing["exercise_id"] is None and "landmine press" in missing["error"] and "new exercise" in missing["error"]
    assert shared["id"] not in {own["id"], gym_ex["id"]}

    saved = client.post(f"{API}/strength/quick-log", headers=t.a, json={"text": "landmine press 40x8,8", "dry_run": False})
    assert saved.status_code == 200 and saved.json()["sets_saved"] == 2
    assert {s["exercise_id"] for s in client.get(f"{API}/strength/sets", headers=t.a).json()} == {landmine["id"]}


def test_matcher_prefers_your_own_then_the_gyms_then_shared():
    shared = N(id="s", gym_id=None, member_id=None, name="Hip Thrust", name_hi=None)
    gym = N(id="g", gym_id="G", member_id=None, name="Hip Thrust", name_hi=None)
    own = N(id="o", gym_id="G", member_id="M", name="hip thrust", name_hi=None)
    for order in permutations([shared, gym, own]):
        matcher = ExerciseMatcher(list(order))
        assert matcher.find("hip thrust")[0] is own
        assert matcher.find("hip thr")[0] is own  # by the start of each word
    assert ExerciseMatcher([gym, shared]).find("hip thrust")[0] is gym
    assert ExerciseMatcher([shared]).find("hip thrust")[0] is shared
    _, problem = ExerciseMatcher([shared]).find("zercher carry")
    assert problem == "No exercise called “zercher carry”. Check the spelling, or add it as a new exercise."


def test_export_lists_and_erase_removes_own_exercises(client, make_gym, auth):
    from app import models
    from app.core.database import SessionLocal

    t = _gym(client, make_gym, auth)
    ex = _add(client, t.a)
    assert client.post(f"{API}/strength/sets", headers=t.a, json={"exercise_id": ex["id"], "weight_kg": "20", "reps": 8}).status_code == 201
    exported = client.get(f"{API}/members/{t.a_id}/export", headers=t.owner).json()
    assert exported["own_exercises"] == [{"name": "Landmine Press", "name_hi": None, "primary_muscle": "shoulders", "secondary_muscles": ["triceps"],
                                          "equipment": "barbell"}]
    assert exported["workout_sets"][0]["exercise"] == "Landmine Press"
    assert client.get(f"{API}/members/{t.b_id}/export", headers=t.owner).json()["own_exercises"] == []

    assert client.post(f"{API}/members/{t.a_id}/erase", headers=t.owner).status_code == 200
    with SessionLocal() as db:
        assert db.get(models.Exercise, ex["id"]) is None  # removed after her sets
    assert ("Landmine Press", t.a_id) not in _list(client, t.trainer, t.a_id)


def _audit_lines(*exercise_ids: str) -> list[tuple[str, str | None]]:
    """(action, detail) of the activity-log lines about these exercises, oldest first."""
    from sqlalchemy import select

    from app import models
    from app.core.database import SessionLocal

    with SessionLocal() as db:
        rows = db.scalars(select(models.AuditLog).where(models.AuditLog.entity_id.in_(exercise_ids)).order_by(models.AuditLog.created_at))
        return [(r.action, r.detail) for r in rows]


def test_own_exercise_names_stay_out_of_the_activity_log(client, make_gym, auth):
    t = _gym(client, make_gym, auth)
    mine = _add(client, t.a)
    assert client.patch(f"{API}/strength/exercises/{mine['id']}", headers=t.a, json={"name": "Landmine Row"}).status_code == 200
    assert client.patch(f"{API}/strength/exercises/{mine['id']}?member_id={t.a_id}", headers=t.trainer, json={"equipment": "dumbbell"}).status_code == 200
    assert client.delete(f"{API}/strength/exercises/{mine['id']}?member_id={t.a_id}", headers=t.trainer).status_code == 204
    lines = _audit_lines(mine["id"])
    assert [action for action, _ in lines] == ["exercise.create", "exercise.update", "exercise.update", "exercise.delete"]
    assert not any(detail and "landmine" in detail.lower() for _, detail in lines), lines
    assert (lines[0][1], lines[-1][1]) == (None, None)

    # The gym's exercises keep their names, as before.
    gym_ex = _add(client, t.trainer, {**LANDMINE, "name": "Sled Push"})
    assert client.delete(f"{API}/strength/exercises/{gym_ex['id']}", headers=t.owner).status_code == 204
    assert _audit_lines(gym_ex["id"]) == [("exercise.create", "Sled Push"), ("exercise.delete", "Sled Push")]


def test_erase_clears_older_activity_lines_of_her_own_exercises(client, make_gym, auth):
    from sqlalchemy import update

    from app import models
    from app.core.database import SessionLocal

    t = _gym(client, make_gym, auth)
    kept = _add(client, t.a)
    assert client.patch(f"{API}/strength/exercises/{kept['id']}", headers=t.a, json={"name": "Landmine Row"}).status_code == 200
    gone = _add(client, t.a, {**LANDMINE, "name": "Cable Y Raise"})
    assert client.delete(f"{API}/strength/exercises/{gone['id']}?member_id={t.a_id}", headers=t.trainer).status_code == 204
    hers_b = _add(client, t.b, {**LANDMINE, "name": "Landmine Press"})
    gym_kept = _add(client, t.trainer, {**LANDMINE, "name": "Sled Push"})
    gym_gone = _add(client, t.trainer, {**LANDMINE, "name": "Belt Squat"})
    assert client.delete(f"{API}/strength/exercises/{gym_gone['id']}", headers=t.trainer).status_code == 204

    # Lines written before names were left out carry them; put them back the way they were written.
    # Erase covers own exercises that still exist; a deleted one's lines never had its name.
    older = {kept["id"]: "Landmine Press", hers_b["id"]: "Bela's Landmine"}
    with SessionLocal() as db:
        for exercise_id, name in older.items():
            db.execute(update(models.AuditLog).where(models.AuditLog.entity_id == exercise_id,
                                                     models.AuditLog.action.in_(("exercise.create", "exercise.delete"))).values(detail=name))
        db.commit()
    assert ("exercise.create", "Landmine Press") in _audit_lines(kept["id"])

    assert client.post(f"{API}/members/{t.a_id}/erase", headers=t.owner).status_code == 200
    assert _audit_lines(kept["id"]) == [("exercise.create", None), ("exercise.update", None)]
    assert _audit_lines(gone["id"]) == [("exercise.create", None), ("exercise.delete", None)]  # written without the name
    assert _audit_lines(hers_b["id"]) == [("exercise.create", "Bela's Landmine")]  # another member's lines stay
    assert _audit_lines(gym_kept["id"]) == [("exercise.create", "Sled Push")]
    assert _audit_lines(gym_gone["id"]) == [("exercise.create", "Belt Squat"), ("exercise.delete", "Belt Squat")]
