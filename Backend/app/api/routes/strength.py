import csv
import io
from datetime import date, timedelta

from fastapi import APIRouter, Depends, Query, Response, status
from sqlalchemy import select
from sqlalchemy.orm import Session

from app import models
from app.api.deps import COACH_ROLES, STAFF_ROLES, Scope, own_member, resolve_member, scope_for
from app.api.routes.reports import csv_safe
from app.core.database import get_db
from app.core.timeutils import gym_today
from app.schemas import (
    BodyLogCreate,
    BodyLogOut,
    BodySummary,
    BodyWeightOut,
    BodyWeightUpdate,
    ExerciseCreate,
    ExerciseLastTime,
    ExerciseOut,
    ExerciseUpdate,
    LastWorkout,
    Muscle,
    QuickLogRequest,
    QuickLogResult,
    StrengthInsights,
    StrengthProgress,
    WeightGoalUpdate,
    WorkoutSetCreate,
    WorkoutSetOut,
    WorkoutSetUpdate,
)
from app.services.body_service import BodyService
from app.services.strength_service import MUSCLES, StrengthService, set_out

router = APIRouter()
# Receptionists get in only for the record they train as (see resolve_member).
tracker_scope = scope_for(*STAFF_ROLES, "member")


@router.get("/muscles", response_model=list[str])
def muscles():
    return list(MUSCLES)


def opened_member(db: Session, scope: Scope, member_id: str | None) -> models.Member | None:
    """Whose own exercises the caller sees: a member always their own; owner and trainers
    the member they open with member_id; staff without one their own record, if they
    train here too (see resolve_member)."""
    if member_id or scope.role == "member":
        return resolve_member(db, scope, member_id)
    return own_member(db, scope.user, scope.gym_id)


@router.get("/exercises", response_model=list[ExerciseOut])
def list_exercises(muscle: Muscle | None = None, member_id: str | None = None, db: Session = Depends(get_db), scope: Scope = Depends(tracker_scope)):
    """The shared catalogue, the gym's list, and the member's own exercises."""
    return StrengthService(db).exercises(scope.gym_id, muscle, opened_member(db, scope, member_id))


@router.post("/exercises", response_model=ExerciseOut, status_code=status.HTTP_201_CREATED)
def create_exercise(payload: ExerciseCreate, db: Session = Depends(get_db), scope: Scope = Depends(tracker_scope)):
    """Owner and trainers add to the gym's list. A member, or staff training on their own
    record, adds a private exercise of their own."""
    member = None if scope.role in COACH_ROLES else resolve_member(db, scope, None)
    return StrengthService(db).create_exercise(scope.gym_id, payload.model_dump(), scope.user, member)


@router.patch("/exercises/{exercise_id}", response_model=ExerciseOut)
def update_exercise(exercise_id: str, payload: ExerciseUpdate, member_id: str | None = None, db: Session = Depends(get_db),
                    scope: Scope = Depends(tracker_scope)):
    """Own exercises: their member, or owner and trainers opening that member (member_id).
    The gym's list: owner and trainers."""
    member = opened_member(db, scope, member_id)
    return StrengthService(db).update_exercise(scope.gym_id, exercise_id, payload.model_dump(exclude_unset=True), scope.user, member,
                                               scope.role in COACH_ROLES)


@router.get("/exercises/{exercise_id}/last", response_model=ExerciseLastTime)
def exercise_last_time(exercise_id: str, member_id: str | None = None, db: Session = Depends(get_db), scope: Scope = Depends(tracker_scope)):
    """Last time's sets for one exercise and the best before today, for the log screen."""
    member = resolve_member(db, scope, member_id)
    return StrengthService(db).last_time(scope.gym, member, exercise_id)


@router.delete("/exercises/{exercise_id}", status_code=status.HTTP_204_NO_CONTENT)
def delete_exercise(exercise_id: str, member_id: str | None = None, db: Session = Depends(get_db), scope: Scope = Depends(tracker_scope)):
    member = opened_member(db, scope, member_id)
    StrengthService(db).delete_exercise(scope.gym_id, exercise_id, scope.user, member, scope.role in COACH_ROLES)
    return Response(status_code=status.HTTP_204_NO_CONTENT)


@router.get("/sets", response_model=list[WorkoutSetOut])
def list_sets(
    member_id: str | None = None,
    date_from: date | None = None,
    date_to: date | None = None,
    db: Session = Depends(get_db),
    scope: Scope = Depends(tracker_scope),
):
    member = resolve_member(db, scope, member_id)
    end = date_to or gym_today(scope.gym.timezone)
    start = date_from or end - timedelta(days=13)
    return [set_out(s) for s in StrengthService(db).sets(member, start, end)]


@router.post("/sets", response_model=list[WorkoutSetOut], status_code=status.HTTP_201_CREATED)
def log_sets(payload: WorkoutSetCreate, db: Session = Depends(get_db), scope: Scope = Depends(tracker_scope)):
    member = resolve_member(db, scope, payload.member_id)
    rows = StrengthService(db).log_sets(scope.gym, member, payload.exercise_id, payload.weight_kg, payload.reps, payload.performed_on, payload.sets, payload.reps_left)
    return [set_out(s) for s in rows]


@router.patch("/sets/{set_id}", response_model=WorkoutSetOut)
def update_set(set_id: str, payload: WorkoutSetUpdate, db: Session = Depends(get_db), scope: Scope = Depends(tracker_scope)):
    """Change a saved set's weight, reps or "how many more". Strength is worked out again."""
    service = StrengthService(db)
    s = service.get_set(scope.gym_id, set_id)
    member = resolve_member(db, scope, s.member_id)
    return set_out(service.update_set(s, member, payload.model_dump(exclude_unset=True)))


@router.delete("/sets/{set_id}", status_code=status.HTTP_204_NO_CONTENT)
def delete_set(set_id: str, db: Session = Depends(get_db), scope: Scope = Depends(tracker_scope)):
    service = StrengthService(db)
    s = service.get_set(scope.gym_id, set_id)
    resolve_member(db, scope, s.member_id)
    service.delete_set(s)
    return Response(status_code=status.HTTP_204_NO_CONTENT)


@router.get("/progress", response_model=StrengthProgress)
def progress(member_id: str | None = None, weeks: int = Query(8, ge=2, le=520), db: Session = Depends(get_db), scope: Scope = Depends(tracker_scope)):
    """Weekly strength gain per exercise and per muscle. Ranges longer than the
    member's history start at their first workout (weeks=520 means all time)."""
    member = resolve_member(db, scope, member_id)
    return StrengthService(db).progress(scope.gym, member, weeks)


@router.get("/insights", response_model=StrengthInsights)
def insights(member_id: str | None = None, weeks: int = Query(12, ge=4, le=52), db: Session = Depends(get_db), scope: Scope = Depends(tracker_scope)):
    """Records, weekly sets per muscle, balance, calendar, plateaus and coach's tips."""
    member = resolve_member(db, scope, member_id)
    return StrengthService(db).insights(scope.gym, member, weeks)


@router.post("/quick-log", response_model=QuickLogResult)
def quick_log(payload: QuickLogRequest, db: Session = Depends(get_db), scope: Scope = Depends(tracker_scope)):
    """Typed lines such as "bench 60x8x3". dry_run (the default) only previews;
    dry_run=false saves every line, or nothing if a line can't be read."""
    member = resolve_member(db, scope, payload.member_id)
    return StrengthService(db).quick_log(scope.gym, member, payload.text, payload.performed_on, payload.dry_run, scope.user)


@router.get("/quick-log/last", response_model=LastWorkout)
def last_workout(member_id: str | None = None, db: Session = Depends(get_db), scope: Scope = Depends(tracker_scope)):
    """The latest training day written as quick-log lines, to repeat it."""
    member = resolve_member(db, scope, member_id)
    return StrengthService(db).last_workout(scope.gym, member)


@router.get("/body", response_model=BodySummary)
def body_summary(member_id: str | None = None, days: int = Query(90, ge=7, le=3650), db: Session = Depends(get_db), scope: Scope = Depends(tracker_scope)):
    """Weight trend (7-day average, weekly rate, pace for the goal), measurements and protein per kg."""
    member = resolve_member(db, scope, member_id)
    return BodyService(db).summary(scope.gym, member, days)


@router.post("/body", response_model=BodyLogOut)
def save_body_log(payload: BodyLogCreate, db: Session = Depends(get_db), scope: Scope = Depends(tracker_scope)):
    member = resolve_member(db, scope, payload.member_id)
    values = payload.model_dump(exclude={"member_id", "logged_on"}, exclude_none=True)
    return BodyService(db).upsert(scope.gym, member, payload.logged_on, values, scope.user)


@router.delete("/body/{log_id}", status_code=status.HTTP_204_NO_CONTENT)
def delete_body_log(log_id: str, db: Session = Depends(get_db), scope: Scope = Depends(tracker_scope)):
    service = BodyService(db)
    log = service.get(scope.gym_id, log_id)
    member = resolve_member(db, scope, log.member_id)
    service.delete(member, log, scope.user)
    return Response(status_code=status.HTTP_204_NO_CONTENT)


@router.put("/body/goal", response_model=BodySummary)
def set_weight_goal(payload: WeightGoalUpdate, db: Session = Depends(get_db), scope: Scope = Depends(tracker_scope)):
    member = resolve_member(db, scope, payload.member_id)
    service = BodyService(db)
    service.set_goal(member, payload.weight_goal, payload.target_weight_kg, scope.user)
    return service.summary(scope.gym, member, 90)


@router.put("/body-weight", response_model=BodyWeightOut)
def set_body_weight(payload: BodyWeightUpdate, db: Session = Depends(get_db), scope: Scope = Depends(tracker_scope)):
    """Members update their own body weight (used as the load of bodyweight exercises); coaches can too.
    Saves today's weigh-in, so the history keeps every change."""
    member = resolve_member(db, scope, payload.member_id)
    BodyService(db).upsert(scope.gym, member, None, {"weight_kg": payload.body_weight_kg}, scope.user)
    return BodyWeightOut(member_id=member.id, body_weight_kg=member.body_weight_kg)


# Downloads ----------------------------------------------------------------------------

def _csv(header: list[str], rows, filename: str) -> Response:
    buffer = io.StringIO()
    buffer.write("\ufeff")  # byte order mark: Excel then reads the file as UTF-8
    writer = csv.writer(buffer)
    writer.writerow(header)
    for row in rows:
        writer.writerow(["" if v is None else csv_safe(v) if isinstance(v, str) else v for v in row])
    return Response(content=buffer.getvalue(), media_type="text/csv; charset=utf-8", headers={"Content-Disposition": f"attachment; filename={filename}"})


@router.get("/export/workouts.csv")
def workouts_csv(member_id: str | None = None, db: Session = Depends(get_db), scope: Scope = Depends(tracker_scope)):
    """Every logged set, oldest first, for Excel or Google Sheets. For bodyweight moves
    weight_kg is the added weight and load_kg includes body weight."""
    member = resolve_member(db, scope, member_id)
    W, E = models.WorkoutSet, models.Exercise
    rows = db.execute(
        select(W.performed_on, E.name, E.primary_muscle, E.equipment, W.weight_kg, W.reps, W.reps_left, W.load_kg, W.e1rm_kg)
        .join(E, E.id == W.exercise_id)
        .where(W.gym_id == scope.gym_id, W.member_id == member.id)
        .order_by(W.performed_on, W.created_at, W.id)
    ).all()
    day = gym_today(scope.gym.timezone).isoformat()
    return _csv(["date", "exercise", "muscle", "equipment", "weight_kg", "reps", "reps_left", "load_kg", "e1rm_kg"],
                ([r[0].isoformat(), *r[1:]] for r in rows), f"gymflow-workouts-{day}.csv")


@router.get("/export/body.csv")
def body_csv(member_id: str | None = None, db: Session = Depends(get_db), scope: Scope = Depends(tracker_scope)):
    """Every weigh-in and tape measurement, oldest first."""
    member = resolve_member(db, scope, member_id)
    B = models.BodyLog
    rows = db.execute(
        select(B.logged_on, B.weight_kg, B.waist_cm, B.chest_cm, B.arm_cm, B.thigh_cm)
        .where(B.gym_id == scope.gym_id, B.member_id == member.id)
        .order_by(B.logged_on)
    ).all()
    day = gym_today(scope.gym.timezone).isoformat()
    return _csv(["date", "weight_kg", "waist_cm", "chest_cm", "arm_cm", "thigh_cm"], ([r[0].isoformat(), *r[1:]] for r in rows), f"gymflow-body-{day}.csv")
