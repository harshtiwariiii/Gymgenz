from datetime import date, datetime
from decimal import Decimal
from typing import Annotated, Literal

from pydantic import BaseModel, ConfigDict, EmailStr, Field, field_validator, model_validator

Money = Annotated[Decimal, Field(max_digits=10, decimal_places=2, ge=0)]
Grams = Annotated[Decimal, Field(gt=0, le=5000, max_digits=7, decimal_places=1)]
OilTsp = Annotated[Decimal, Field(ge=0, le=10, max_digits=3, decimal_places=1)]
Muscle = Literal["chest", "back", "shoulders", "biceps", "triceps", "forearms", "quads", "hamstrings", "glutes", "calves", "core"]
Meal = Literal["breakfast", "lunch", "dinner", "snack"]
PaymentMethod = Literal["cash", "upi", "card", "bank"]
MemberStatus = Literal["active", "inactive", "archived"]
PlanName = Literal["Monthly", "Quarterly", "Half Yearly", "Annual"]


class ORMModel(BaseModel):
    model_config = ConfigDict(from_attributes=True)


class Page(BaseModel):
    limit: int
    offset: int


# --- Auth --------------------------------------------------------------------

class Token(BaseModel):
    """Browser logins get token_type "cookie" and no tokens in the body."""

    access_token: str | None = None
    refresh_token: str | None = None
    token_type: str = "bearer"


class LoginRequest(BaseModel):
    email: EmailStr
    password: str


class RefreshRequest(BaseModel):
    refresh_token: str | None = None


class RoleOut(ORMModel):
    id: str
    name: str


class GymBrief(ORMModel):
    id: str
    name: str
    timezone: str
    language: str
    subscription_tier: str


class UserOut(ORMModel):
    id: str
    gym_id: str | None
    name: str
    email: EmailStr
    is_active: bool
    role: RoleOut
    gym: GymBrief | None = None


# --- Gyms (tenants) ----------------------------------------------------------

class GymCreate(BaseModel):
    name: str = Field(min_length=2, max_length=160)
    owner_name: str = Field(min_length=2, max_length=120)
    email: EmailStr
    mobile: str = Field(min_length=6, max_length=30)
    address: str | None = None
    city: str | None = None
    timezone: str = "Asia/Kolkata"
    language: Literal["en", "hi"] = "en"
    upi_id: str | None = None
    subscription_tier: Literal["free", "basic", "pro"] = "free"


class GymOnboard(GymCreate):
    owner_email: EmailStr
    owner_password: str = Field(min_length=8)
    create_default_plans: bool = True


class GymUpdate(BaseModel):
    name: str | None = Field(default=None, min_length=2, max_length=160)
    mobile: str | None = None
    address: str | None = None
    city: str | None = None
    timezone: str | None = None
    language: Literal["en", "hi"] | None = None
    upi_id: str | None = None


class GymOut(ORMModel):
    id: str
    name: str
    owner_name: str
    email: EmailStr
    mobile: str
    address: str | None
    city: str | None
    status: str
    timezone: str
    language: str
    upi_id: str | None
    subscription_tier: str
    subscription_valid_until: date | None = None


class GymStats(GymOut):
    member_count: int
    active_memberships: int


class TierOut(BaseModel):
    code: str
    name: str
    price_inr_per_month: int
    member_limit: int | None
    staff_limit: int | None
    features: list[str]


class SubscriptionStatus(BaseModel):
    tier: str
    tier_name: str
    effective_tier: str
    valid_until: date | None
    days_left: int | None
    member_count: int
    member_limit: int | None
    staff_count: int
    staff_limit: int | None
    features: list[str]
    pay_links: dict[str, str]


class SubscriptionPaymentCreate(BaseModel):
    tier: Literal["basic", "pro"]
    months: int = Field(ge=1, le=24)
    amount: Money
    paid_on: date
    reference: str | None = Field(default=None, max_length=120)


class SubscriptionPaymentOut(ORMModel):
    id: str
    gym_id: str
    tier: str
    months: int
    amount: Decimal
    paid_on: date
    reference: str | None
    valid_until: date


# --- Members -----------------------------------------------------------------

class MemberBase(BaseModel):
    name: str = Field(min_length=1, max_length=140)
    mobile_number: str = Field(min_length=6, max_length=30)
    email: EmailStr | None = None
    address: str | None = None
    emergency_contact: str | None = None
    join_date: date
    status: MemberStatus = "active"
    whatsapp_consent: bool = False
    daily_kcal_target: int | None = Field(default=None, ge=800, le=6000)
    body_weight_kg: Decimal | None = Field(default=None, gt=20, lt=400)


class MemberCreate(MemberBase):
    pass


REQUIRED_MEMBER_FIELDS = ("name", "mobile_number", "join_date", "status", "whatsapp_consent")


class MemberUpdate(BaseModel):
    """Partial update. Sending null clears an optional field (B7); required fields
    can't be cleared."""

    name: str | None = Field(default=None, min_length=1, max_length=140)
    mobile_number: str | None = Field(default=None, min_length=6, max_length=30)
    email: EmailStr | None = None
    address: str | None = None
    emergency_contact: str | None = None
    join_date: date | None = None
    status: MemberStatus | None = None
    whatsapp_consent: bool | None = None
    daily_kcal_target: int | None = Field(default=None, ge=800, le=6000)
    body_weight_kg: Decimal | None = Field(default=None, gt=20, lt=400)

    @model_validator(mode="after")
    def required_fields_not_null(self):
        for name in REQUIRED_MEMBER_FIELDS:
            if name in self.model_fields_set and getattr(self, name) is None:
                raise ValueError(f"{name} cannot be null")
        return self


class MemberLoginCreate(BaseModel):
    """Front desk gives a member their own login for the member app."""

    email: EmailStr
    password: str = Field(min_length=8, max_length=128)


class MemberLoginUpdate(BaseModel):
    password: str | None = Field(default=None, min_length=8, max_length=128)
    is_active: bool | None = None


class MemberOut(ORMModel, MemberBase):
    id: str
    has_login: bool = False
    login_active: bool | None = None
    gym_id: str
    qr_token: str


# --- Plans and memberships ---------------------------------------------------

class PlanCreate(BaseModel):
    name: PlanName
    duration_months: int = Field(ge=1, le=24)
    price: Money
    is_active: bool = True


class PlanOut(ORMModel, PlanCreate):
    id: str
    gym_id: str


class MembershipCreate(BaseModel):
    member_id: str
    plan_id: str
    start_date: date
    expiry_date: date | None = None


class MembershipOut(ORMModel):
    id: str
    gym_id: str
    member_id: str
    plan_id: str
    start_date: date
    expiry_date: date
    status: str


class MembershipDetail(MembershipOut):
    member_name: str
    plan_name: str
    days_left: int


# --- Attendance --------------------------------------------------------------

class AttendanceCheckIn(BaseModel):
    qr_token: str
    source_type: Literal["qr_code", "manual", "kiosk"] = "qr_code"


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


class CheckInResult(AttendanceOut):
    member_name: str
    membership_status: str
    expiry_date: date | None


# --- Payments ----------------------------------------------------------------

class PaymentCreate(BaseModel):
    """due_amount is computed by the server; clients never send it."""

    member_id: str
    membership_id: str | None = None
    invoice_id: str | None = None
    amount: Money
    paid_amount: Money
    payment_date: date
    payment_method: PaymentMethod
    reference: str | None = Field(default=None, max_length=120)
    note: str | None = None

    @model_validator(mode="after")
    def paid_not_more_than_amount(self):
        if self.paid_amount > self.amount:
            raise ValueError("paid_amount cannot exceed amount")
        return self


class PaymentSettle(BaseModel):
    """Collect (part of) the due left on an earlier payment."""

    paid_amount: Money = Field(gt=0)
    payment_date: date
    payment_method: PaymentMethod
    reference: str | None = Field(default=None, max_length=120)
    note: str | None = None


class InvoiceOut(ORMModel):
    id: str
    member_id: str
    membership_id: str | None
    invoice_number: str
    issued_on: date | None
    amount: Decimal
    due_amount: Decimal
    status: str
    member_name: str


class AuditOut(BaseModel):
    id: str
    action: str
    entity_type: str
    entity_id: str | None
    detail: str | None
    actor_name: str | None
    created_at: datetime | None


class PaymentOut(ORMModel):
    id: str
    gym_id: str
    member_id: str
    membership_id: str | None
    invoice_id: str | None
    settles_payment_id: str | None = None
    amount: Decimal
    paid_amount: Decimal
    due_amount: Decimal
    payment_date: date
    payment_method: str
    reference: str | None
    note: str | None


class UpiLink(BaseModel):
    upi_uri: str
    amount: Decimal
    payee: str


# --- Notifications -----------------------------------------------------------

class NotificationCreate(BaseModel):
    member_id: str | None = None
    channel: Literal["in_app", "whatsapp", "sms"] = "in_app"
    notification_type: str = Field(min_length=1, max_length=60)
    title: str = Field(min_length=1, max_length=160)
    message: str = Field(min_length=1)
    scheduled_for: datetime | None = None


class NotificationOut(ORMModel):
    id: str
    gym_id: str
    member_id: str | None
    channel: str
    notification_type: str
    title: str
    message: str
    status: str
    scheduled_for: datetime | None
    created_at: datetime | None = None
    whatsapp_link: str | None = None


class NotificationStatusUpdate(BaseModel):
    status: Literal["pending", "sent", "failed", "dismissed"]


# --- Dashboard ---------------------------------------------------------------

class DashboardSummary(BaseModel):
    total_members: int
    active_members: int
    expiring_memberships: int
    revenue: Decimal
    revenue_this_month: Decimal
    dues_outstanding: Decimal
    todays_attendance: int
    inactive_members: int


# --- Member self-service (B12) -------------------------------------------------

class MyProfile(BaseModel):
    member: MemberOut
    gym: GymBrief
    membership: MembershipDetail | None


# --- Nutrition -----------------------------------------------------------------

class FoodCreate(BaseModel):
    name: str = Field(min_length=2, max_length=120)
    name_hi: str | None = None
    category: str = "other"
    kcal_per_100g: Decimal = Field(ge=0, le=950)
    protein_per_100g: Decimal = Field(default=Decimal("0"), ge=0, le=100)
    carbs_per_100g: Decimal = Field(default=Decimal("0"), ge=0, le=100)
    fat_per_100g: Decimal = Field(default=Decimal("0"), ge=0, le=100)
    serving_name: str = "bowl"
    serving_grams: Grams = Decimal("150")


class FoodUpdate(BaseModel):
    name: str | None = Field(default=None, min_length=2, max_length=120)
    name_hi: str | None = None
    category: str | None = None
    kcal_per_100g: Decimal | None = Field(default=None, ge=0, le=950)
    protein_per_100g: Decimal | None = Field(default=None, ge=0, le=100)
    carbs_per_100g: Decimal | None = Field(default=None, ge=0, le=100)
    fat_per_100g: Decimal | None = Field(default=None, ge=0, le=100)
    serving_name: str | None = None
    serving_grams: Grams | None = None


class FoodOut(ORMModel, FoodCreate):
    id: str
    gym_id: str | None


class FoodLogCreate(BaseModel):
    member_id: str | None = None
    food_id: str
    grams: Grams | None = None
    servings: Decimal | None = Field(default=None, gt=0, le=20)
    extra_oil_tsp: OilTsp = Decimal("0")
    meal: Meal = "lunch"
    log_date: date | None = None


class FoodLogUpdate(BaseModel):
    grams: Grams | None = None
    extra_oil_tsp: OilTsp | None = None
    meal: Meal | None = None


class FoodLogOut(ORMModel):
    id: str
    member_id: str
    food_id: str
    food_name: str
    food_name_hi: str | None
    serving_name: str
    serving_grams: Decimal
    log_date: date
    meal: str
    grams: Decimal
    extra_oil_tsp: Decimal
    kcal: Decimal
    protein_g: Decimal
    carbs_g: Decimal
    fat_g: Decimal


class NutritionTotals(BaseModel):
    kcal: Decimal
    protein_g: Decimal
    carbs_g: Decimal
    fat_g: Decimal


class NutritionDay(BaseModel):
    member_id: str
    log_date: date
    target_kcal: int | None
    totals: NutritionTotals
    by_meal: dict[str, NutritionTotals]
    entries: list[FoodLogOut]


class NutritionTrendDay(BaseModel):
    log_date: date
    kcal: Decimal
    protein_g: Decimal


class NutritionTargetUpdate(BaseModel):
    member_id: str | None = None
    daily_kcal_target: int | None = Field(default=None, ge=800, le=6000)


# --- Strength ------------------------------------------------------------------

Equipment = Literal["barbell", "dumbbell", "machine", "cable", "bodyweight", "kettlebell", "band", "other"]


def _split_muscles(value):
    return [m for m in value.split(",") if m] if isinstance(value, str) else value


class ExerciseCreate(BaseModel):
    name: str = Field(min_length=2, max_length=120)
    name_hi: str | None = None
    primary_muscle: Muscle
    secondary_muscles: list[Muscle] = Field(default_factory=list, max_length=4)
    equipment: Equipment = "barbell"

    @field_validator("secondary_muscles", mode="before")
    @classmethod
    def split(cls, v):
        return _split_muscles(v)


class ExerciseUpdate(BaseModel):
    name: str | None = Field(default=None, min_length=2, max_length=120)
    name_hi: str | None = None
    primary_muscle: Muscle | None = None
    secondary_muscles: list[Muscle] | None = Field(default=None, max_length=4)
    equipment: Equipment | None = None

    @field_validator("secondary_muscles", mode="before")
    @classmethod
    def split(cls, v):
        return _split_muscles(v)


class ExerciseOut(ORMModel):
    id: str
    gym_id: str | None
    name: str
    name_hi: str | None
    primary_muscle: str
    secondary_muscles: list[str]
    equipment: str

    @field_validator("secondary_muscles", mode="before")
    @classmethod
    def split(cls, v):
        return _split_muscles(v)


class WorkoutSetCreate(BaseModel):
    member_id: str | None = None
    exercise_id: str
    weight_kg: Decimal = Field(ge=0, le=500, max_digits=6, decimal_places=2)
    reps: int = Field(ge=1, le=50)
    performed_on: date | None = None
    sets: int = Field(default=1, ge=1, le=10, description="Log the same weight x reps this many times")

    @field_validator("weight_kg")
    @classmethod
    def plate_precision(cls, v: Decimal) -> Decimal:
        return v.quantize(Decimal("0.01"))


class WorkoutSetOut(ORMModel):
    id: str
    member_id: str
    exercise_id: str
    exercise_name: str
    primary_muscle: str
    performed_on: date
    weight_kg: Decimal
    reps: int
    e1rm_kg: Decimal


class ExerciseWeek(BaseModel):
    week_start: date
    best_e1rm_kg: Decimal
    top_weight_kg: Decimal
    volume_kg: Decimal
    sets: int
    change_kg: Decimal | None
    change_pct: Decimal | None


class ExerciseProgress(BaseModel):
    exercise_id: str
    exercise_name: str
    primary_muscle: str
    weeks: list[ExerciseWeek]
    first_e1rm_kg: Decimal
    latest_e1rm_kg: Decimal
    avg_weekly_gain_kg: Decimal | None
    avg_weekly_gain_pct: Decimal | None


class MuscleWeek(BaseModel):
    week_start: date
    volume_kg: Decimal
    sets: int
    avg_change_pct: Decimal | None


class MuscleProgress(BaseModel):
    muscle: str
    exercises: int
    assisting_exercises: int = 0
    weeks: list[MuscleWeek]
    avg_weekly_gain_pct: Decimal | None


class BodyWeightUpdate(BaseModel):
    member_id: str | None = None
    body_weight_kg: Decimal = Field(gt=20, lt=400, max_digits=4, decimal_places=1)


class BodyWeightOut(BaseModel):
    member_id: str
    body_weight_kg: Decimal | None


class StrengthProgress(BaseModel):
    member_id: str
    body_weight_kg: Decimal | None = None
    from_week: date
    to_week: date
    exercises: list[ExerciseProgress]
    muscles: list[MuscleProgress]
