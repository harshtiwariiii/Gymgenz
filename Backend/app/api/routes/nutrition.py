from datetime import date

from fastapi import APIRouter, Depends, Query, Response, status
from sqlalchemy.orm import Session

from app.api.deps import COACH_ROLES, STAFF_ROLES, Scope, resolve_member, scope_for
from app.core.database import get_db
from app.core.timeutils import gym_today
from app.schemas import FoodCreate, FoodLogCreate, FoodLogOut, FoodLogUpdate, FoodOut, FoodUpdate, NutritionDay, NutritionTargetUpdate, NutritionTrendDay
from app.services.nutrition_service import NutritionService, log_out

router = APIRouter()
# Members track their own food; owners and trainers can coach any member of their gym.
# Receptionists get in only for the record they train as (see resolve_member).
tracker_scope = scope_for(*STAFF_ROLES, "member")


@router.get("/foods", response_model=list[FoodOut])
def list_foods(q: str | None = None, limit: int = Query(100, ge=1, le=200), offset: int = Query(0, ge=0), db: Session = Depends(get_db), scope: Scope = Depends(tracker_scope)):
    return NutritionService(db).foods(scope.gym_id, q, limit, offset)


@router.post("/foods", response_model=FoodOut, status_code=status.HTTP_201_CREATED)
def create_food(payload: FoodCreate, db: Session = Depends(get_db), scope: Scope = Depends(scope_for(*COACH_ROLES))):
    return NutritionService(db).create_food(scope.gym_id, payload.model_dump(), scope.user)


@router.patch("/foods/{food_id}", response_model=FoodOut)
def update_food(food_id: str, payload: FoodUpdate, db: Session = Depends(get_db), scope: Scope = Depends(scope_for(*COACH_ROLES))):
    """Correct one of your gym's foods. Past logs keep the numbers they were saved with."""
    return NutritionService(db).update_food(scope.gym_id, food_id, payload.model_dump(exclude_unset=True), scope.user)


@router.delete("/foods/{food_id}", status_code=status.HTTP_204_NO_CONTENT)
def delete_food(food_id: str, db: Session = Depends(get_db), scope: Scope = Depends(scope_for(*COACH_ROLES))):
    NutritionService(db).delete_food(scope.gym_id, food_id, scope.user)
    return Response(status_code=status.HTTP_204_NO_CONTENT)


@router.get("/day", response_model=NutritionDay)
def day(member_id: str | None = None, log_date: date | None = None, db: Session = Depends(get_db), scope: Scope = Depends(tracker_scope)):
    member = resolve_member(db, scope, member_id)
    return NutritionService(db).day(member, log_date or gym_today(scope.gym.timezone))


@router.get("/trend", response_model=list[NutritionTrendDay])
def trend(member_id: str | None = None, days: int = Query(7, ge=1, le=90), db: Session = Depends(get_db), scope: Scope = Depends(tracker_scope)):
    member = resolve_member(db, scope, member_id)
    return NutritionService(db).trend(member, gym_today(scope.gym.timezone), days)


@router.post("/logs", response_model=FoodLogOut, status_code=status.HTTP_201_CREATED)
def add_log(payload: FoodLogCreate, db: Session = Depends(get_db), scope: Scope = Depends(tracker_scope)):
    member = resolve_member(db, scope, payload.member_id)
    entry = NutritionService(db).add_log(scope.gym, member, payload.food_id, payload.grams, payload.servings, payload.meal, payload.log_date, payload.extra_oil_tsp)
    return log_out(entry)


@router.patch("/logs/{log_id}", response_model=FoodLogOut)
def edit_log(log_id: str, payload: FoodLogUpdate, db: Session = Depends(get_db), scope: Scope = Depends(tracker_scope)):
    """Change the grams in the bowl, the extra oil or the meal; kcal and macros are recomputed."""
    service = NutritionService(db)
    entry = service.get_log(scope.gym_id, log_id)
    resolve_member(db, scope, entry.member_id)
    return log_out(service.update_log(entry, payload.grams, payload.meal, payload.extra_oil_tsp))


@router.delete("/logs/{log_id}", status_code=status.HTTP_204_NO_CONTENT)
def delete_log(log_id: str, db: Session = Depends(get_db), scope: Scope = Depends(tracker_scope)):
    service = NutritionService(db)
    entry = service.get_log(scope.gym_id, log_id)
    resolve_member(db, scope, entry.member_id)
    service.delete_log(entry)
    return Response(status_code=status.HTTP_204_NO_CONTENT)


@router.put("/target", response_model=NutritionDay)
def set_target(payload: NutritionTargetUpdate, db: Session = Depends(get_db), scope: Scope = Depends(tracker_scope)):
    member = resolve_member(db, scope, payload.member_id)
    member.daily_kcal_target = payload.daily_kcal_target
    db.commit()
    return NutritionService(db).day(member, gym_today(scope.gym.timezone))
