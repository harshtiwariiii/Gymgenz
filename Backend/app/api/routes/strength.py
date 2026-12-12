from datetime import date, timedelta

from fastapi import APIRouter, Depends, Query, Response, status
from sqlalchemy.orm import Session

from app.api.deps import COACH_ROLES, Scope, resolve_member, scope_for
from app.core.database import get_db
from app.core.timeutils import gym_today
from app.schemas import ExerciseCreate, ExerciseOut, Muscle, StrengthProgress, WorkoutSetCreate, WorkoutSetOut
from app.services.strength_service import MUSCLES, StrengthService, set_out

router = APIRouter()
tracker_scope = scope_for(*COACH_ROLES, "member")


@router.get("/muscles", response_model=list[str])
def muscles():
    return list(MUSCLES)


@router.get("/exercises", response_model=list[ExerciseOut])
def list_exercises(muscle: Muscle | None = None, db: Session = Depends(get_db), scope: Scope = Depends(tracker_scope)):
    return StrengthService(db).exercises(scope.gym_id, muscle)


@router.post("/exercises", response_model=ExerciseOut, status_code=status.HTTP_201_CREATED)
def create_exercise(payload: ExerciseCreate, db: Session = Depends(get_db), scope: Scope = Depends(scope_for(*COACH_ROLES))):
    return StrengthService(db).create_exercise(scope.gym_id, payload.model_dump())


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
    rows = StrengthService(db).log_sets(scope.gym, member, payload.exercise_id, payload.weight_kg, payload.reps, payload.performed_on, payload.sets)
    return [set_out(s) for s in rows]


@router.delete("/sets/{set_id}", status_code=status.HTTP_204_NO_CONTENT)
def delete_set(set_id: str, db: Session = Depends(get_db), scope: Scope = Depends(tracker_scope)):
    service = StrengthService(db)
    s = service.get_set(scope.gym_id, set_id)
    resolve_member(db, scope, s.member_id)
    service.delete_set(s)
    return Response(status_code=status.HTTP_204_NO_CONTENT)


@router.get("/progress", response_model=StrengthProgress)
def progress(member_id: str | None = None, weeks: int = Query(8, ge=2, le=52), db: Session = Depends(get_db), scope: Scope = Depends(tracker_scope)):
    """Weekly strength gain per exercise and per muscle."""
    member = resolve_member(db, scope, member_id)
    return StrengthService(db).progress(scope.gym, member, weeks)
