from datetime import UTC, date, datetime, time
from decimal import Decimal
from typing import Annotated, Literal

from pydantic import AfterValidator, BaseModel, ConfigDict, EmailStr, Field, StringConstraints, field_validator, model_validator

Money = Annotated[Decimal, Field(max_digits=10, decimal_places=2, ge=0)]
Grams = Annotated[Decimal, Field(gt=0, le=5000, max_digits=7, decimal_places=1)]
OilTsp = Annotated[Decimal, Field(ge=0, le=10, max_digits=3, decimal_places=1)]
Muscle = Literal["chest", "back", "shoulders", "biceps", "triceps", "forearms", "quads", "hamstrings", "glutes", "calves", "core"]
Meal = Literal["breakfast", "lunch", "dinner", "snack"]
PaymentMethod = Literal["cash", "upi", "card", "bank"]
MemberStatus = Literal["active", "inactive", "archived"]
PlanName = Annotated[str, StringConstraints(strip_whitespace=True, min_length=2, max_length=80)]
Password = Annotated[str, Field(min_length=8, max_length=128)]


def _reference(value: str | None) -> str | None:
    """The same bank number typed as "7123 4567 8901" or "712345678901" is one reference,
    so a payment can't be saved twice by spacing. Blank means none."""
    parts = (value or "").split()
    return ("" if all(p.isdigit() for p in parts) else " ").join(parts) or None


Reference = Annotated[str | None, Field(max_length=120), AfterValidator(_reference)]
Reason = Annotated[str, StringConstraints(strip_whitespace=True, min_length=2, max_length=255)]
# GSTIN: 2-digit state code, 10-character PAN, entity number, Z, check character.
GSTIN_PATTERN = r"^[0-9]{2}[A-Z]{5}[0-9]{4}[A-Z][1-9A-Z]Z[0-9A-Z]$"


class ORMModel(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    @field_validator("*", mode="after")
    @classmethod
    def _utc(cls, value):
        """Times are stored in UTC. SQLite (dev, tests) returns them without a zone, which
        browsers would read as local time; mark them UTC so every database answers alike."""
        if isinstance(value, datetime) and value.tzinfo is None:
            return value.replace(tzinfo=UTC)
        return value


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


class PasswordChange(BaseModel):
    current_password: str = Field(min_length=1, max_length=128)
    new_password: Password


class PasswordForgot(BaseModel):
    email: EmailStr


class PasswordReset(BaseModel):
    token: str = Field(min_length=20, max_length=200)
    new_password: Password


class OwnerPasswordReset(BaseModel):
    new_password: Password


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
    language: Literal["en", "hi"] | None = None
    photo_id: str | None = None
    # The member record this login trains as (members, and staff who train here too).
    member_id: str | None = None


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
    owner_password: Password
    create_default_plans: bool = True


class GymSignup(BaseModel):
    """Self sign-up from the website: a gym owner creates their gym and login."""

    gym_name: str = Field(min_length=2, max_length=160)
    city: str = Field(min_length=2, max_length=80)
    owner_name: str = Field(min_length=2, max_length=120)
    mobile: str = Field(min_length=10, max_length=20, pattern=r"^[0-9+\-\s()]+$")
    email: EmailStr
    password: Password
    language: Literal["en", "hi"] = "hi"
    accept_terms: Literal[True]
    # Honeypot: hidden on the website, so only bots fill it.
    website: str | None = Field(default=None, max_length=200)

    @field_validator("gym_name", "city", "owner_name", "mobile")
    @classmethod
    def strip(cls, v: str) -> str:
        v = v.strip()
        if len(v) < 2:
            raise ValueError("too short")
        return v


class GymUpdate(BaseModel):
    name: str | None = Field(default=None, min_length=2, max_length=160)
    mobile: str | None = None
    address: str | None = None
    city: str | None = None
    timezone: str | None = None
    language: Literal["en", "hi"] | None = None
    upi_id: str | None = None
    gstin: str | None = Field(default=None, pattern=GSTIN_PATTERN)
    gst_rate: Decimal | None = Field(default=None, ge=0, le=28, max_digits=4, decimal_places=2)
    prices_include_gst: bool | None = None
    block_expired_checkin: bool | None = None

    @field_validator("gstin", mode="before")
    @classmethod
    def upper_gstin(cls, v):
        return v.strip().upper() or None if isinstance(v, str) else v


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
    gstin: str | None = None
    gst_rate: Decimal = Decimal("18.00")
    prices_include_gst: bool = True
    block_expired_checkin: bool = False
    join_enabled: bool = False


class GymStats(GymOut):
    member_count: int
    active_memberships: int
    created_at: datetime | None = None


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
    # False during the pilot: no plans or prices are shown and every feature is on.
    pricing_enabled: bool


class SubscriptionPaymentCreate(BaseModel):
    tier: Literal["basic", "pro"]
    months: int = Field(ge=1, le=24)
    amount: Money
    paid_on: date
    reference: Reference = None


class SubscriptionPaymentOut(ORMModel):
    id: str
    gym_id: str
    tier: str
    months: int
    amount: Decimal
    paid_on: date
    reference: str | None
    valid_until: date
    credit_days: int = 0


# --- Members -----------------------------------------------------------------

class MemberBase(BaseModel):
    name: str = Field(min_length=1, max_length=140)
    mobile_number: str = Field(min_length=6, max_length=30)
    email: EmailStr | None = None
    address: str | None = Field(default=None, max_length=1000)
    emergency_contact: str | None = Field(default=None, max_length=80)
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
    address: str | None = Field(default=None, max_length=1000)
    emergency_contact: str | None = Field(default=None, max_length=80)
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
    password: Password


class MemberLoginUpdate(BaseModel):
    password: Password | None = None
    is_active: bool | None = None


class MemberOut(ORMModel, MemberBase):
    id: str
    has_login: bool = False
    login_active: bool | None = None
    # A staff login (owner, trainer, receptionist) training here too: the front desk
    # can't reset its password or switch it off from the member record.
    login_role: str | None = None
    staff_login: bool = False
    photo_id: str | None = None
    gym_id: str
    qr_token: str
    erasure_requested_at: datetime | None = None
    erased_at: datetime | None = None


# --- Bringing members over from Excel --------------------------------------------

class ImportRequest(BaseModel):
    """text: a CSV file, or cells copied from Excel. dry_run only checks it."""

    text: str = Field(min_length=1, max_length=500_000)
    dry_run: bool = True
    default_plan_id: str | None = None
    whatsapp_consent: bool = False


class ImportRow(BaseModel):
    line: int
    name: str
    mobile_number: str
    plan: str | None
    expiry_date: date | None
    due: Decimal | None
    status: Literal["ok", "duplicate", "error"]
    message: str | None


class ImportResult(BaseModel):
    columns: list[str]
    ignored_columns: list[str]
    rows: list[ImportRow]
    ok: int
    duplicates: int
    errors: int
    saved: bool


# --- Joining form --------------------------------------------------------------

class JoinPlan(ORMModel):
    id: str
    name: str
    duration_months: int
    price: Decimal


class JoinForm(BaseModel):
    """What anyone with the gym's poster can see."""

    gym_name: str
    city: str | None
    language: str
    plans: list[JoinPlan]


class JoinSubmit(BaseModel):
    name: Annotated[str, StringConstraints(strip_whitespace=True, min_length=2, max_length=140)]
    mobile_number: str = Field(max_length=20, pattern=r"^[0-9+\-\s()]+$")
    address: str | None = Field(default=None, max_length=300)
    emergency_contact: str | None = Field(default=None, max_length=80)
    weight_goal: Literal["gain", "lose", "maintain"] | None = None
    plan_id: str | None = None
    whatsapp_consent: bool = False
    # Both or neither: the login for the member app.
    email: EmailStr | None = None
    password: Password | None = None
    accept_privacy: Literal[True]
    # Honeypot: hidden on the page, so only bots fill it.
    website: str | None = Field(default=None, max_length=200)

    @field_validator("mobile_number")
    @classmethod
    def ten_digits(cls, v: str) -> str:
        digits = "".join(c for c in v if c.isdigit())
        if len(digits) == 12 and digits.startswith("91"):
            digits = digits[2:]
        elif len(digits) == 11 and digits.startswith("0"):
            digits = digits[1:]
        if len(digits) != 10:
            raise ValueError("Enter a 10-digit mobile number")
        return digits

    @field_validator("address", "emergency_contact")
    @classmethod
    def blank_is_none(cls, v: str | None) -> str | None:
        return (v or "").strip() or None

    @model_validator(mode="after")
    def login_is_whole(self):
        if (self.email is None) != (self.password is None):
            raise ValueError("To make a login, give both an email and a password")
        return self


class JoinRequestOut(ORMModel):
    id: str
    name: str
    mobile_number: str
    address: str | None
    emergency_contact: str | None
    weight_goal: str | None
    plan_id: str | None
    whatsapp_consent: bool
    email: str | None
    created_at: datetime
    # Warnings for the desk: this mobile already belongs to a member, this email to a login.
    existing_member_id: str | None = None
    existing_member_name: str | None = None
    email_taken: bool = False


class JoinApprove(BaseModel):
    """plan_id sells the membership; paid_amount also records the money taken now."""

    name: str | None = Field(default=None, min_length=2, max_length=140)
    plan_id: str | None = None
    start_date: date | None = None
    create_login: bool = True
    paid_amount: Money | None = None
    payment_method: PaymentMethod = "cash"
    reference: Reference = None

    @model_validator(mode="after")
    def paid_needs_plan(self):
        if self.paid_amount and not self.plan_id:
            raise ValueError("Pick a plan to record a payment for it")
        return self


class JoinApproved(BaseModel):
    member: MemberOut
    login_created: bool
    invoice_id: str | None = None
    due_amount: Decimal | None = None


class JoinSettings(BaseModel):
    enabled: bool
    code: str | None
    url: str | None
    pending: int


class JoinSettingsUpdate(BaseModel):
    enabled: bool


# --- Plans and memberships ---------------------------------------------------

class PlanCreate(BaseModel):
    name: PlanName
    duration_months: int = Field(ge=1, le=24)
    price: Money
    is_active: bool = True


class PlanUpdate(BaseModel):
    """Fields left out stay as they are."""

    name: PlanName | None = None
    price: Money | None = None
    is_active: bool | None = None

    @model_validator(mode="after")
    def not_null(self):
        for name in self.model_fields_set:
            if getattr(self, name) is None:
                raise ValueError(f"{name} cannot be null")
        return self


class PlanOut(ORMModel, PlanCreate):
    id: str
    gym_id: str


class MembershipCreate(BaseModel):
    """Leave start_date empty to renew: it starts the day after the current membership ends."""

    member_id: str
    plan_id: str
    start_date: date | None = None
    expiry_date: date | None = None
    # Rupees off the plan's price; only the owner can give one.
    discount: Money | None = None


class MembershipCancel(BaseModel):
    reason: str = Field(min_length=2, max_length=255)


class MembershipFreeze(BaseModel):
    days: int = Field(ge=1, le=90)
    start_date: date | None = None


class MembershipOut(ORMModel):
    id: str
    gym_id: str
    member_id: str
    plan_id: str
    start_date: date
    expiry_date: date
    status: str
    frozen_from: date | None = None
    frozen_until: date | None = None
    cancelled_on: date | None = None
    cancel_reason: str | None = None


class MembershipDetail(MembershipOut):
    member_name: str
    plan_name: str
    days_left: int


# --- Attendance --------------------------------------------------------------

class AttendanceCheckIn(BaseModel):
    """The scanned card, or the member picked by name when the phone was left at home."""

    qr_token: str | None = Field(default=None, min_length=1, max_length=80)
    member_id: str | None = None
    source_type: Literal["qr_code", "manual", "kiosk"] = "qr_code"

    @model_validator(mode="after")
    def one_of(self):
        if (self.qr_token is None) == (self.member_id is None):
            raise ValueError("Give qr_token or member_id")
        return self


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
    auto_closed: bool = False
    member_name: str | None = None
    member_photo_id: str | None = None  # so the desk can match the face to the card


class CheckInResult(AttendanceOut):
    member_name: str
    membership_status: str
    expiry_date: date | None


class StaffShiftOut(ORMModel):
    id: str
    user_id: str
    day: date  # the gym's calendar day it started on
    started_at: datetime
    ended_at: datetime | None
    minutes: int | None
    missed_out: bool
    source: str


class StaffShiftCreate(BaseModel):
    """The owner adds a shift somebody forgot to clock. Times are on the gym's clock; an end
    earlier than the start means the shift ran past midnight."""

    user_id: str
    day: date
    start: time
    end: time


class StaffShiftUpdate(BaseModel):
    day: date | None = None
    start: time | None = None
    end: time | None = None


class StaffMonth(BaseModel):
    user_id: str
    name: str
    role: str
    photo_id: str | None = None
    is_active: bool
    days: int
    minutes: int
    shifts: int
    missed_outs: int
    open_shift: StaffShiftOut | None = None


class StaffBoard(BaseModel):
    month: str  # YYYY-MM
    today: date
    staff: list[StaffMonth]


class MyShifts(BaseModel):
    month: str
    today: date
    open_shift: StaffShiftOut | None
    minutes_today: int
    days: int
    minutes: int
    missed_outs: int
    shifts: list[StaffShiftOut]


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
    reference: Reference = None
    note: str | None = None

    @model_validator(mode="after")
    def paid_not_more_than_amount(self):
        if self.paid_amount > self.amount:
            raise ValueError("paid_amount cannot exceed amount")
        return self


class PaymentVoid(BaseModel):
    """refunded=true when the money was given back; false when it was entered by mistake."""

    reason: Reason
    refunded: bool = False


class PaymentSettle(BaseModel):
    """Collect (part of) the due left on an earlier payment."""

    paid_amount: Money = Field(gt=0)
    payment_date: date
    payment_method: PaymentMethod
    reference: Reference = None
    note: str | None = None


class InvoiceWriteOff(BaseModel):
    reason: Reason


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
    gst_rate: Decimal | None = None
    taxable_amount: Decimal | None = None
    tax_amount: Decimal | None = None
    description: str | None = None


class InvoiceParty(BaseModel):
    name: str
    address: str | None = None
    city: str | None = None
    mobile: str | None = None
    mobile_number: str | None = None
    email: str | None = None
    gstin: str | None = None


class InvoiceDetail(InvoiceOut):
    gym: InvoiceParty
    member: InvoiceParty
    line: str
    sac: str
    cgst: Decimal | None = None
    sgst: Decimal | None = None
    payments: list["PaymentOut"]


class AuditOut(ORMModel):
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
    status: str = "ok"
    void_reason: str | None = None
    refunded: bool = False
    voided_at: datetime | None = None
    member_name: str


class Receipt(BaseModel):
    """whatsapp_link is empty without the member's consent; the message can still be copied."""

    message: str
    whatsapp_link: str | None


class UpiLink(BaseModel):
    upi_uri: str
    qr_svg: str
    amount: Decimal
    payee: str


class BillInvoice(ORMModel):
    id: str
    invoice_number: str
    issued_on: date | None
    description: str | None
    amount: Decimal
    due_amount: Decimal


class BillPlan(BaseModel):
    """amount is what the member pays, with GST added when the gym adds it on top."""

    id: str
    name: str
    duration_months: int
    amount: Decimal
    starts_on: date


class ClaimOut(ORMModel):
    id: str
    invoice_id: str | None
    plan_id: str | None
    what: str
    amount: Decimal
    reference: str
    paid_on: date
    status: str
    reject_reason: str | None
    created_at: datetime | None


class DeskClaim(ClaimOut):
    member_id: str
    member_name: str
    mobile_number: str


class MyBilling(BaseModel):
    """can_pay is false when the gym has no UPI id: the member pays at the desk."""

    can_pay: bool
    due: Decimal
    invoices: list[BillInvoice]
    plans: list[BillPlan]
    claims: list[ClaimOut]


class PayTarget(BaseModel):
    """What the member wants to pay for. amount: part of an invoice; the server sets it for a plan."""

    invoice_id: str | None = None
    plan_id: str | None = None
    amount: Annotated[Decimal, Field(gt=0, max_digits=10, decimal_places=2)] | None = None

    @model_validator(mode="after")
    def one_target(self):
        if (self.invoice_id is None) == (self.plan_id is None):
            raise ValueError("Give invoice_id or plan_id")
        return self


class PayLink(BaseModel):
    upi_uri: str
    qr_svg: str
    amount: Decimal
    payee: str
    upi_id: str


class ClaimCreate(PayTarget):
    reference: str = Field(max_length=30)

    @field_validator("reference")
    @classmethod
    def twelve_digits(cls, v: str) -> str:
        digits = "".join(v.split())
        if not (digits.isascii() and digits.isdigit() and len(digits) == 12):
            raise ValueError("The UPI reference (UTR) has 12 digits. Your UPI app shows it on the payment.")
        return digits


class ClaimReject(BaseModel):
    reason: Reason


class ClaimConfirmed(BaseModel):
    claim: DeskClaim
    payment: PaymentOut
    membership_ends: date | None = None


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


class MyNotification(ORMModel):
    id: str
    notification_type: str
    title: str
    message: str
    created_at: datetime | None = None
    read_at: datetime | None = None


# --- Dashboard ---------------------------------------------------------------

class DashboardSummary(BaseModel):
    total_members: int
    active_members: int
    expiring_memberships: int
    # Empty for trainers: the gym's money is the owner's and the front desk's business.
    revenue: Decimal | None
    revenue_this_month: Decimal | None
    dues_outstanding: Decimal | None
    todays_attendance: int
    inactive_members: int


class TodayReason(BaseModel):
    kind: Literal["ended", "ending", "due", "missing"]
    on: date | None = None  # ended, ending: the plan's last day; missing: the last visit
    amount: Decimal | None = None


class TodayPerson(BaseModel):
    member_id: str
    name: str
    mobile_number: str
    photo_id: str | None
    reasons: list[TodayReason]
    whatsapp_link: str | None


class OnDuty(BaseModel):
    user_id: str
    name: str
    role: str
    since: datetime


class TodayBoard(BaseModel):
    today: date
    people: list[TodayPerson]
    people_total: int
    join_requests: int
    payment_claims: int
    on_duty: list[OnDuty]


class MoneyMonth(BaseModel):
    month: str  # YYYY-MM
    total: Decimal
    by_method: dict[str, Decimal]
    joined: int


class DayMoney(BaseModel):
    """One day's money, to count the cash box against."""

    day: date
    today: date
    total: Decimal
    by_method: dict[str, Decimal]
    payments: int
    voided: int  # entries for this day that were cancelled
    refunded: Decimal  # given back on this day; already taken off total and by_method


class PlanShare(BaseModel):
    plan_id: str
    name: str
    active_members: int
    sold_90_days: int


class MoneyReport(BaseModel):
    months: list[MoneyMonth]
    plans: list[PlanShare]


# --- Member self-service (B12) -------------------------------------------------

class MyProfile(BaseModel):
    member: MemberOut
    gym: GymBrief
    membership: MembershipDetail | None


class MyCheckIn(BaseModel):
    checked_in_at: datetime | None


class HomeVisits(BaseModel):
    total_days: int
    week_days: list[date]
    days_target: int | None
    streak_weeks: int
    days_this_month: int


class HomeWeight(BaseModel):
    weight_kg: Decimal | None
    logged_on: date | None
    next_on: date


class HomeStrengthPoint(BaseModel):
    week_start: date
    best_e1rm_kg: Decimal


class HomeStrength(BaseModel):
    exercise_id: str
    exercise_name: str
    latest_e1rm_kg: Decimal
    change_kg: Decimal | None
    steady: bool
    points: list[HomeStrengthPoint]


class HomeFood(BaseModel):
    target_kcal: int | None
    eaten_kcal: Decimal


class MyHome(BaseModel):
    today: date
    checked_in_at: datetime | None
    visits: HomeVisits
    membership_state: Literal["active", "frozen", "not_started", "expired", "none"]
    weight: HomeWeight
    strength: HomeStrength | None
    food: HomeFood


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
    member_id: str | None = None  # set = the member's own exercise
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
    reps_left: int | None = Field(default=None, ge=0, le=3, description="How many more reps the member could do: 0 to 3 (3 = 3 or more); empty = not asked")
    performed_on: date | None = None
    sets: int = Field(default=1, ge=1, le=10, description="Log the same weight x reps this many times")

    @field_validator("weight_kg")
    @classmethod
    def plate_precision(cls, v: Decimal) -> Decimal:
        return v.quantize(Decimal("0.01"))


class WorkoutSetUpdate(BaseModel):
    """Edit a saved set. Fields left out stay as they are; reps_left null clears the answer."""

    weight_kg: Decimal | None = Field(default=None, ge=0, le=500, max_digits=6, decimal_places=2)
    reps: int | None = Field(default=None, ge=1, le=50)
    reps_left: int | None = Field(default=None, ge=0, le=3, description="0 to 3 (3 = 3 or more); null clears it")

    @field_validator("weight_kg", "reps", mode="before")
    @classmethod
    def not_empty(cls, v):
        if v is None:
            raise ValueError("can't be empty; leave it out to keep the saved value")
        return v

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
    load_kg: Decimal | None = None
    reps: int
    reps_left: int | None = None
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


# --- Body log ------------------------------------------------------------------

BodyKg = Annotated[Decimal, Field(gt=20, lt=400, max_digits=4, decimal_places=1)]
WeightGoal = Literal["gain", "lose", "maintain"]


class BodyLogCreate(BaseModel):
    """One day's entry. Fields sent replace that day's values; fields left out stay."""

    member_id: str | None = None
    logged_on: date | None = None
    weight_kg: BodyKg | None = None
    waist_cm: Decimal | None = Field(default=None, ge=30, le=250, max_digits=4, decimal_places=1)
    chest_cm: Decimal | None = Field(default=None, ge=40, le=250, max_digits=4, decimal_places=1)
    arm_cm: Decimal | None = Field(default=None, ge=10, le=80, max_digits=3, decimal_places=1)
    thigh_cm: Decimal | None = Field(default=None, ge=20, le=120, max_digits=4, decimal_places=1)

    @model_validator(mode="after")
    def something_to_save(self):
        if all(getattr(self, f) is None for f in ("weight_kg", "waist_cm", "chest_cm", "arm_cm", "thigh_cm")):
            raise ValueError("Enter a weight or at least one measurement")
        return self


class BodyLogOut(ORMModel):
    id: str
    member_id: str
    logged_on: date
    weight_kg: Decimal | None
    waist_cm: Decimal | None
    chest_cm: Decimal | None
    arm_cm: Decimal | None
    thigh_cm: Decimal | None


class WeightGoalUpdate(BaseModel):
    member_id: str | None = None
    weight_goal: WeightGoal | None = None
    target_weight_kg: BodyKg | None = None


class WeightPoint(BaseModel):
    logged_on: date
    weight_kg: Decimal
    avg7_kg: Decimal


class MeasurementChange(BaseModel):
    field: str
    latest: Decimal
    latest_on: date
    first: Decimal
    first_on: date
    change: Decimal


class BodySummary(BaseModel):
    member_id: str
    goal: str | None
    target_weight_kg: Decimal | None
    latest_weight_kg: Decimal | None
    latest_on: date | None
    avg7_kg: Decimal | None
    change_7d_kg: Decimal | None
    change_30d_kg: Decimal | None
    weekly_rate_kg: Decimal | None
    weekly_rate_pct: Decimal | None
    pace: str
    advice: str
    weeks_to_target: int | None
    protein_g_per_day: Decimal | None
    protein_days: int
    protein_g_per_kg: Decimal | None
    protein_advice: str | None
    points: list[WeightPoint]
    measurements: list[MeasurementChange]
    entries: list[BodyLogOut]


# --- Quick typed logging and insights ------------------------------------------

class QuickLogRequest(BaseModel):
    member_id: str | None = None
    text: str = Field(min_length=1, max_length=4000)
    performed_on: date | None = None
    dry_run: bool = True


class QuickSet(BaseModel):
    weight_kg: Decimal
    reps: int
    load_kg: Decimal
    e1rm_kg: Decimal


class QuickLine(BaseModel):
    line_no: int
    text: str
    kind: str
    performed_on: date
    exercise_id: str | None
    exercise_name: str | None
    primary_muscle: str | None
    sets: list[QuickSet]
    body: dict[str, Decimal] | None
    note: str | None
    error: str | None
    last: str | None
    next: str | None
    new_pr: bool


class QuickLogResult(BaseModel):
    lines: list[QuickLine]
    saved: bool
    sets_saved: int
    body_saved: int
    errors: int
    new_prs: list[str]


class LastWorkout(BaseModel):
    performed_on: date | None
    text: str


class LastTimeSet(BaseModel):
    weight_kg: Decimal
    reps: int


class ExerciseLastTime(BaseModel):
    """One exercise for one member: the sets of the last day before today, and the best
    e1RM before today (null the first time, so there is no record to beat)."""

    performed_on: date | None
    sets: list[LastTimeSet]
    best_e1rm_kg: Decimal | None


class NextHint(BaseModel):
    weight_kg: Decimal
    reps: int
    text: str
    alt: str | None


class PersonalRecord(BaseModel):
    exercise_id: str
    exercise_name: str
    primary_muscle: str
    equipment: str
    best_e1rm_kg: Decimal
    best_on: date
    best_set: str
    heaviest_kg: Decimal
    heaviest_reps: int
    heaviest_on: date
    first_e1rm_kg: Decimal
    first_on: date
    gain_pct: Decimal | None
    sessions: int
    last_on: date
    last_sets: str
    next: NextHint | None
    new_pr: bool
    plateau: bool
    relative_to_bw: Decimal | None
    level: str | None = None
    next_level: str | None = None
    next_level_kg: Decimal | None = None


class WeekSets(BaseModel):
    week_start: date
    sets: Decimal


class MuscleSets(BaseModel):
    muscle: str
    weeks: list[WeekSets]
    this_week: Decimal
    avg_4w: Decimal | None
    status: str | None


class Balance(BaseModel):
    name: str
    a: int
    b: int
    ratio: Decimal | None
    tone: str
    text: str


class TrainingDay(BaseModel):
    day: date
    sets: int


class NeglectedMuscle(BaseModel):
    muscle: str
    last_on: date | None
    days_ago: int | None


class MonthSummary(BaseModel):
    month: str
    training_days: int
    sets: int
    volume_kg: Decimal
    prs: int


class Tip(BaseModel):
    kind: str
    tone: str
    text: str


class TrainingProfile(BaseModel):
    """What the member told us about themselves, so a coach sees who they are coaching."""

    experience: str | None
    sex: str | None
    age: int | None
    height_cm: int | None
    training_days_per_week: int | None
    weight_goal: str | None


class StrengthInsights(BaseModel):
    member_id: str
    body_weight_kg: Decimal | None
    records: list[PersonalRecord]
    muscle_sets: list[MuscleSets]
    target_sets: list[int]
    balance: list[Balance]
    calendar: list[TrainingDay]
    calendar_from: date
    streak_weeks: int
    days_target: int | None = None
    profile: TrainingProfile | None = None
    days_this_week: int
    avg_days_per_week: Decimal
    last_trained: date | None
    neglected: list[NeglectedMuscle]
    monthly: list[MonthSummary]
    tips: list[Tip]


# --- Public website and apps ---------------------------------------------------

class AppMeta(BaseModel):
    api_version: str
    min_app_version: str
    latest_app_version: str
    platform_name: str
    pricing_enabled: bool
    signup_enabled: bool


class LeadCreate(BaseModel):
    name: str = Field(min_length=2, max_length=120)
    gym_name: str = Field(min_length=2, max_length=160)
    city: str = Field(min_length=2, max_length=80)
    phone: str = Field(min_length=10, max_length=30, pattern=r"^[0-9+\-\s()]+$")
    email: EmailStr | None = None
    members: int | None = Field(default=None, ge=0, le=100000)
    message: str | None = Field(default=None, max_length=2000)
    # Honeypot: hidden on the website, so only bots fill it.
    website: str | None = Field(default=None, max_length=200)


class LeadOut(ORMModel):
    id: str
    name: str
    gym_name: str
    city: str
    phone: str
    email: str | None
    members: int | None
    message: str | None
    status: str
    created_at: datetime


class LeadUpdate(BaseModel):
    status: Literal["new", "contacted", "won", "lost"]


class DeviceRegister(BaseModel):
    platform: Literal["android", "ios", "web"]
    push_token: str = Field(min_length=10, max_length=512)
    app_version: str | None = Field(default=None, max_length=20)


class DeviceOut(ORMModel):
    id: str
    platform: str
    app_version: str | None
    created_at: datetime
    last_seen_at: datetime


# --- My account ------------------------------------------------------------------

Sex = Literal["female", "male"]
Experience = Literal["beginner", "intermediate", "advanced"]


class AccountMember(ORMModel):
    """The member record behind this login: contact details and training profile."""

    id: str
    name: str
    mobile_number: str
    email: str | None
    address: str | None
    emergency_contact: str | None
    whatsapp_consent: bool
    join_date: date
    status: str
    body_weight_kg: Decimal | None
    weight_goal: str | None
    target_weight_kg: Decimal | None
    daily_kcal_target: int | None
    height_cm: int | None
    birth_year: int | None
    sex: str | None
    experience: str | None
    training_days_per_week: int | None


class SuggestedTargets(BaseModel):
    kcal: int | None
    resting_kcal: int | None
    maintenance_kcal: int | None
    protein_g: int | None
    protein_low_g: int | None
    protein_high_g: int | None
    missing: list[str]
    basis: str | None


class AccountOut(BaseModel):
    user: UserOut
    member: AccountMember | None
    # Staff of a gym with no member record yet can start training here too.
    can_train_here: bool
    suggested: SuggestedTargets | None


class AccountUpdate(BaseModel):
    """Partial update of my own account. null clears an optional field. Everything but
    language needs a member record (members always have one; staff link one first)."""

    language: Literal["en", "hi"] | None = None
    mobile_number: str | None = Field(default=None, min_length=6, max_length=30)
    address: str | None = Field(default=None, max_length=300)
    emergency_contact: str | None = Field(default=None, max_length=80)
    whatsapp_consent: bool | None = None
    height_cm: int | None = Field(default=None, ge=100, le=250)
    birth_year: int | None = Field(default=None, ge=1900, le=2100)
    sex: Sex | None = None
    experience: Experience | None = None
    training_days_per_week: int | None = Field(default=None, ge=1, le=7)

    @model_validator(mode="after")
    def required_not_null(self):
        for name in ("mobile_number", "whatsapp_consent"):
            if name in self.model_fields_set and getattr(self, name) is None:
                raise ValueError(f"{name} cannot be null")
        return self


class TrainHereRequest(BaseModel):
    """Staff start tracking their own training: link an existing member record that has
    no login (for example one they added for themselves), or make a new one."""

    member_id: str | None = None
    mobile_number: str | None = Field(default=None, min_length=6, max_length=30)

    @model_validator(mode="after")
    def one_of(self):
        if not self.member_id and not self.mobile_number:
            raise ValueError("Give member_id to use an existing record, or mobile_number for a new one")
        return self


class SessionOut(BaseModel):
    """A signed-in phone or computer."""

    id: str
    device: str
    last_active: datetime
    expires_at: datetime
    current: bool


InvoiceDetail.model_rebuild()
