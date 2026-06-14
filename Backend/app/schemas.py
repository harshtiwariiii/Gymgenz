from datetime import date, datetime
from pydantic import BaseModel, EmailStr, Field


class ORMModel(BaseModel):
    class Config:
        orm_mode = True


class Token(BaseModel):
    access_token: str
    token_type: str = "bearer"


class LoginRequest(BaseModel):
    email: EmailStr
    password: str


class RoleOut(ORMModel):
    id: str
    name: str


class UserOut(ORMModel):
    id: str
    gym_id: str | None
    name: str
    email: EmailStr
    is_active: bool
    role: RoleOut


class GymCreate(BaseModel):
    name: str
    owner_name: str
    email: EmailStr
    mobile: str
    address: str | None = None


class GymOut(ORMModel, GymCreate):
    id: str
    status: str


class MemberBase(BaseModel):
    name: str
    mobile_number: str
    email: EmailStr | None = None
    address: str | None = None
    emergency_contact: str | None = None
    join_date: date
    status: str = "active"


class MemberCreate(MemberBase):
    pass


class MemberUpdate(BaseModel):
    name: str | None = None
    mobile_number: str | None = None
    email: EmailStr | None = None
    address: str | None = None
    emergency_contact: str | None = None
    join_date: date | None = None
    status: str | None = None


class MemberOut(ORMModel, MemberBase):
    id: str
    gym_id: str
    qr_token: str


class PlanCreate(BaseModel):
    name: str = Field(..., regex="^(Monthly|Quarterly|Half Yearly|Annual)$")
    duration_months: int
    price: float
    is_active: bool = True


class PlanOut(ORMModel, PlanCreate):
    id: str
    gym_id: str


class MembershipCreate(BaseModel):
    member_id: str
    plan_id: str
    start_date: date
    expiry_date: date
    status: str = "active"


class MembershipOut(ORMModel, MembershipCreate):
    id: str
    gym_id: str


class AttendanceCheckIn(BaseModel):
    qr_token: str
    source_type: str = "qr_code"


class AttendanceCheckOut(BaseModel):
    attendance_id: str


class AttendanceOut(ORMModel):
    id: str
    gym_id: str
    member_id: str
    check_in_time: datetime
    check_out_time: datetime | None
    duration_minutes: int | None
    source_type: str


class PaymentCreate(BaseModel):
    member_id: str
    amount: float
    paid_amount: float
    due_amount: float
    payment_date: date
    payment_method: str
    note: str | None = None


class PaymentOut(ORMModel, PaymentCreate):
    id: str
    gym_id: str
    invoice_id: str | None


class NotificationCreate(BaseModel):
    member_id: str | None = None
    channel: str = "in_app"
    notification_type: str
    title: str
    message: str
    status: str = "pending"
    scheduled_for: datetime | None = None


class NotificationOut(ORMModel, NotificationCreate):
    id: str
    gym_id: str


class DashboardSummary(BaseModel):
    total_members: int
    active_members: int
    expiring_memberships: int
    revenue: float
    todays_attendance: int
    inactive_members: int
