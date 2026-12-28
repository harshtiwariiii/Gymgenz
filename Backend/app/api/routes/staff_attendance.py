"""Staff clock in and out; the owner sees the month and corrects it."""

from fastapi import APIRouter, Depends, HTTPException, Response, status
from sqlalchemy.orm import Session

from app.api.deps import Scope, scope_for
from app.core.database import get_db
from app.schemas import MyShifts, StaffBoard, StaffShiftCreate, StaffShiftOut, StaffShiftUpdate
from app.services.staff_attendance_service import StaffAttendanceService

router = APIRouter()
staff_scope = scope_for("receptionist", "trainer")
owner_scope = scope_for("gym_owner")


def _own(scope: Scope) -> Scope:
    """The platform operator passes every guard, but has no shifts of their own."""
    if scope.role == "super_admin":
        raise HTTPException(status_code=status.HTTP_403_FORBIDDEN, detail="Only the gym's staff clock in")
    return scope


@router.get("/me", response_model=MyShifts)
def my_shifts(month: str | None = None, db: Session = Depends(get_db), scope: Scope = Depends(staff_scope)):
    return StaffAttendanceService(db).mine(scope.gym, _own(scope).user, month)


@router.post("/clock-in", response_model=StaffShiftOut)
def clock_in(db: Session = Depends(get_db), scope: Scope = Depends(staff_scope)):
    return StaffAttendanceService(db).clock_in(scope.gym, _own(scope).user)


@router.post("/clock-out", response_model=StaffShiftOut)
def clock_out(db: Session = Depends(get_db), scope: Scope = Depends(staff_scope)):
    return StaffAttendanceService(db).clock_out(scope.gym, _own(scope).user)


@router.get("", response_model=StaffBoard)
def board(month: str | None = None, db: Session = Depends(get_db), scope: Scope = Depends(owner_scope)):
    return StaffAttendanceService(db).board(scope.gym, month)


@router.get("/staff/{user_id}", response_model=list[StaffShiftOut])
def one_person(user_id: str, month: str | None = None, db: Session = Depends(get_db), scope: Scope = Depends(owner_scope)):
    return StaffAttendanceService(db).of_person(scope.gym, user_id, month)


@router.post("/shifts", response_model=StaffShiftOut, status_code=status.HTTP_201_CREATED)
def add_shift(payload: StaffShiftCreate, db: Session = Depends(get_db), scope: Scope = Depends(owner_scope)):
    return StaffAttendanceService(db).add(scope.gym, payload.model_dump(), scope.user)


@router.patch("/shifts/{shift_id}", response_model=StaffShiftOut)
def change_shift(shift_id: str, payload: StaffShiftUpdate, db: Session = Depends(get_db), scope: Scope = Depends(owner_scope)):
    return StaffAttendanceService(db).change(scope.gym, shift_id, payload.model_dump(exclude_unset=True), scope.user)


@router.delete("/shifts/{shift_id}", status_code=status.HTTP_204_NO_CONTENT)
def remove_shift(shift_id: str, db: Session = Depends(get_db), scope: Scope = Depends(owner_scope)):
    StaffAttendanceService(db).remove(scope.gym, shift_id, scope.user)
    return Response(status_code=status.HTTP_204_NO_CONTENT)
