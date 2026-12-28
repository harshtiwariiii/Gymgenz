import uuid
from datetime import UTC, date, datetime
from decimal import Decimal

from sqlalchemy import Boolean, CheckConstraint, Date, DateTime, ForeignKey, Index, Integer, LargeBinary, Numeric, String, Text, UniqueConstraint, false, func, text, true
from sqlalchemy.orm import Mapped, mapped_column, relationship

from app.core.database import Base


def new_id() -> str:
    return str(uuid.uuid4())


class TimestampMixin:
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), server_default=func.now())
    updated_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), server_default=func.now(), onupdate=func.now())


# --- Tenants, users, roles -------------------------------------------------

class Gym(Base, TimestampMixin):
    __tablename__ = "gyms"
    id: Mapped[str] = mapped_column(String(36), primary_key=True, default=new_id)
    name: Mapped[str] = mapped_column(String(160), nullable=False)
    owner_name: Mapped[str] = mapped_column(String(120), nullable=False)
    email: Mapped[str] = mapped_column(String(180), unique=True, nullable=False)
    mobile: Mapped[str] = mapped_column(String(30), nullable=False)
    address: Mapped[str | None] = mapped_column(Text)
    city: Mapped[str | None] = mapped_column(String(80))
    status: Mapped[str] = mapped_column(String(30), default="active")
    timezone: Mapped[str] = mapped_column(String(64), default="Asia/Kolkata", server_default="Asia/Kolkata")
    language: Mapped[str] = mapped_column(String(8), default="en", server_default="en")
    upi_id: Mapped[str | None] = mapped_column(String(80))
    subscription_tier: Mapped[str] = mapped_column(String(20), default="free", server_default="free")
    # Paid tiers run until this date (inclusive); None = no end (free tier, or set by hand).
    subscription_valid_until: Mapped[date | None] = mapped_column(Date)
    # GST: invoices show tax only when the gym has a GSTIN. Prices are usually quoted GST-inclusive.
    gstin: Mapped[str | None] = mapped_column(String(15))
    gst_rate: Mapped[Decimal] = mapped_column(Numeric(4, 2), default=Decimal("18.00"), server_default="18.00", nullable=False)
    prices_include_gst: Mapped[bool] = mapped_column(Boolean, default=True, server_default=true(), nullable=False)
    # False: the desk lets an expired member in and shows a warning. True: check-in is refused.
    block_expired_checkin: Mapped[bool] = mapped_column(Boolean, default=False, server_default=false(), nullable=False)
    # GST rules: invoice numbers run in one series per financial year (April to March), at most 16 characters.
    invoice_fy: Mapped[str | None] = mapped_column(String(5))
    invoice_seq: Mapped[int] = mapped_column(Integer, default=0, server_default="0", nullable=False)
    # The gym's own joining form at /join/<join_code>. The code is on a poster, not a secret;
    # a new one makes old posters stop working.
    join_code: Mapped[str | None] = mapped_column(String(12))
    join_enabled: Mapped[bool] = mapped_column(Boolean, default=False, server_default=false(), nullable=False)


class Role(Base):
    __tablename__ = "roles"
    id: Mapped[str] = mapped_column(String(36), primary_key=True, default=new_id)
    name: Mapped[str] = mapped_column(String(50), unique=True, nullable=False)
    description: Mapped[str | None] = mapped_column(Text)


class User(Base, TimestampMixin):
    __tablename__ = "users"
    id: Mapped[str] = mapped_column(String(36), primary_key=True, default=new_id)
    gym_id: Mapped[str | None] = mapped_column(String(36), ForeignKey("gyms.id"), nullable=True, index=True)
    role_id: Mapped[str] = mapped_column(String(36), ForeignKey("roles.id"), nullable=False)
    name: Mapped[str] = mapped_column(String(120), nullable=False)
    email: Mapped[str] = mapped_column(String(180), unique=True, nullable=False, index=True)
    password_hash: Mapped[str] = mapped_column(String(220), nullable=False)
    is_active: Mapped[bool] = mapped_column(Boolean, default=True)
    # Bumped on logout or password reset; tokens carrying an older value stop working.
    token_version: Mapped[int] = mapped_column(Integer, default=0, server_default="0", nullable=False)
    # The person's own app language (en | hi); None follows the gym's language.
    language: Mapped[str | None] = mapped_column(String(5))
    # Id of the login's own row in profile_photos (None = none). Staff keep their photo
    # here; a member's photo lives on their member record (see photo_id below). It
    # changes with every upload, so it doubles as the photo's version in image URLs.
    own_photo_id: Mapped[str | None] = mapped_column("photo_id", String(36))
    gym = relationship("Gym")
    role = relationship("Role", lazy="joined")
    # The member record this login trains as: a member's own record, or the one a
    # gym owner, trainer or receptionist linked to train at their own gym.
    member = relationship("Member", back_populates="user", uselist=False)

    @property
    def member_id(self) -> str | None:
        return self.member.id if self.member else None

    @property
    def photo_id(self) -> str | None:
        """The photo shown for this login: a member's is the one on their member record
        (the front desk may have added it), staff keep their own."""
        if self.role.name == "member" and self.member is not None:
            return self.member.own_photo_id
        return self.own_photo_id


# --- Members and memberships ----------------------------------------------

class Member(Base, TimestampMixin):
    __tablename__ = "members"
    id: Mapped[str] = mapped_column(String(36), primary_key=True, default=new_id)
    gym_id: Mapped[str] = mapped_column(String(36), ForeignKey("gyms.id"), index=True, nullable=False)
    user_id: Mapped[str | None] = mapped_column(String(36), ForeignKey("users.id"), nullable=True, unique=True)
    name: Mapped[str] = mapped_column(String(140), nullable=False, index=True)
    mobile_number: Mapped[str] = mapped_column(String(30), nullable=False, index=True)
    email: Mapped[str | None] = mapped_column(String(180), index=True)
    address: Mapped[str | None] = mapped_column(Text)
    emergency_contact: Mapped[str | None] = mapped_column(String(80))
    join_date: Mapped[date] = mapped_column(Date, nullable=False)
    status: Mapped[str] = mapped_column(String(30), default="active", index=True)
    qr_token: Mapped[str] = mapped_column(String(80), unique=True, default=new_id)
    whatsapp_consent: Mapped[bool] = mapped_column(Boolean, default=False, server_default=false())
    daily_kcal_target: Mapped[int | None] = mapped_column(Integer)
    # The latest weigh-in, kept in step with body_logs so lists and forms can show it.
    body_weight_kg: Mapped[Decimal | None] = mapped_column(Numeric(5, 1))
    # What the member is aiming for: gain | lose | maintain (None = not set).
    weight_goal: Mapped[str | None] = mapped_column(String(10))
    target_weight_kg: Mapped[Decimal | None] = mapped_column(Numeric(5, 1))
    # Training profile, all optional: calorie and protein suggestions, strength levels,
    # and the weekly training target behind the streak.
    height_cm: Mapped[int | None] = mapped_column(Integer)
    birth_year: Mapped[int | None] = mapped_column(Integer)
    sex: Mapped[str | None] = mapped_column(String(10))  # female | male
    experience: Mapped[str | None] = mapped_column(String(15))  # beginner | intermediate | advanced
    training_days_per_week: Mapped[int | None] = mapped_column(Integer)
    # Id of the record's row in profile_photos: added by the member on My account or by
    # the front desk, one photo either way. Staff who train here keep theirs on the login.
    own_photo_id: Mapped[str | None] = mapped_column("photo_id", String(36))
    # DPDP Act: a member can ask for their data to be erased; the owner carries it out.
    erasure_requested_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True))
    erased_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True))
    gym = relationship("Gym")
    user = relationship("User", lazy="selectin", back_populates="member")

    @property
    def has_login(self) -> bool:
        return self.user_id is not None

    @property
    def login_active(self) -> bool | None:
        return self.user.is_active if self.user else None

    @property
    def login_role(self) -> str | None:
        """member, or a staff role when an owner, trainer or receptionist trains here too."""
        return self.user.role.name if self.user else None

    @property
    def staff_login(self) -> bool:
        return self.user is not None and self.user.role.name != "member"

    @property
    def photo_id(self) -> str | None:
        if self.staff_login:
            return self.user.own_photo_id
        return self.own_photo_id


class JoinRequest(Base):
    """A joining form somebody filled in on their own phone, waiting for the front desk.
    Approving makes the member and deletes this row; rejecting deletes it; the daily job
    deletes what nobody answered. So personal details of people who never joined don't pile up."""

    __tablename__ = "join_requests"
    __table_args__ = (Index("ix_join_requests_gym_created", "gym_id", "created_at"),)
    id: Mapped[str] = mapped_column(String(36), primary_key=True, default=new_id)
    gym_id: Mapped[str] = mapped_column(String(36), ForeignKey("gyms.id"), nullable=False)
    name: Mapped[str] = mapped_column(String(140), nullable=False)
    mobile_number: Mapped[str] = mapped_column(String(30), nullable=False)
    address: Mapped[str | None] = mapped_column(String(300))
    emergency_contact: Mapped[str | None] = mapped_column(String(80))
    weight_goal: Mapped[str | None] = mapped_column(String(10))
    plan_id: Mapped[str | None] = mapped_column(String(36), ForeignKey("membership_plans.id"))
    whatsapp_consent: Mapped[bool] = mapped_column(Boolean, default=False, server_default=false(), nullable=False)
    # The login they chose for the member app; made only when the desk approves.
    email: Mapped[str | None] = mapped_column(String(180))
    password_hash: Mapped[str | None] = mapped_column(String(220))
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=lambda: datetime.now(UTC), nullable=False)


class MembershipPlan(Base, TimestampMixin):
    __tablename__ = "membership_plans"
    id: Mapped[str] = mapped_column(String(36), primary_key=True, default=new_id)
    gym_id: Mapped[str] = mapped_column(String(36), ForeignKey("gyms.id"), index=True, nullable=False)
    name: Mapped[str] = mapped_column(String(80), nullable=False)
    duration_months: Mapped[int] = mapped_column(Integer, nullable=False)
    price: Mapped[Decimal] = mapped_column(Numeric(10, 2), nullable=False)
    is_active: Mapped[bool] = mapped_column(Boolean, default=True)


class Membership(Base, TimestampMixin):
    __tablename__ = "memberships"
    id: Mapped[str] = mapped_column(String(36), primary_key=True, default=new_id)
    gym_id: Mapped[str] = mapped_column(String(36), ForeignKey("gyms.id"), index=True, nullable=False)
    member_id: Mapped[str] = mapped_column(String(36), ForeignKey("members.id"), index=True, nullable=False)
    plan_id: Mapped[str] = mapped_column(String(36), ForeignKey("membership_plans.id"), nullable=False)
    start_date: Mapped[date] = mapped_column(Date, nullable=False)
    expiry_date: Mapped[date] = mapped_column(Date, index=True, nullable=False)
    status: Mapped[str] = mapped_column(String(30), default="active", index=True)  # active | expired | cancelled
    # A freeze pauses the membership: expiry_date moves out by the frozen days.
    frozen_from: Mapped[date | None] = mapped_column(Date)
    frozen_until: Mapped[date | None] = mapped_column(Date)
    cancelled_on: Mapped[date | None] = mapped_column(Date)
    cancel_reason: Mapped[str | None] = mapped_column(String(255))
    member = relationship("Member")
    plan = relationship("MembershipPlan")


# --- Attendance --------------------------------------------------------------

class AttendanceRecord(Base, TimestampMixin):
    __tablename__ = "attendance_records"
    id: Mapped[str] = mapped_column(String(36), primary_key=True, default=new_id)
    gym_id: Mapped[str] = mapped_column(String(36), ForeignKey("gyms.id"), index=True, nullable=False)
    member_id: Mapped[str] = mapped_column(String(36), ForeignKey("members.id"), index=True, nullable=False)
    check_in_time: Mapped[datetime] = mapped_column(DateTime(timezone=True), nullable=False, index=True)
    check_out_time: Mapped[datetime | None] = mapped_column(DateTime(timezone=True))
    duration_minutes: Mapped[int | None] = mapped_column(Integer)
    source_type: Mapped[str] = mapped_column(String(40), default="qr_code")
    # Closed by the system because the member never checked out (duration unknown).
    auto_closed: Mapped[bool] = mapped_column(Boolean, default=False, server_default=false(), nullable=False)
    member = relationship("Member")


class StaffShift(Base, TimestampMixin):
    """One stretch of work by a receptionist or trainer. A day can hold several (morning and
    evening batches); it belongs to the gym's calendar day it started on."""

    __tablename__ = "staff_shifts"
    __table_args__ = (
        # A person can be on duty only once, whatever two taps at the same moment do.
        Index("ux_staff_shifts_one_open", "user_id", unique=True, sqlite_where=text("ended_at IS NULL"), postgresql_where=text("ended_at IS NULL")),
        Index("ix_staff_shifts_gym_started", "gym_id", "started_at"),
    )
    id: Mapped[str] = mapped_column(String(36), primary_key=True, default=new_id)
    gym_id: Mapped[str] = mapped_column(String(36), ForeignKey("gyms.id"), nullable=False)
    user_id: Mapped[str] = mapped_column(String(36), ForeignKey("users.id"), index=True, nullable=False)
    started_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), nullable=False)
    ended_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True))
    # None while open, and when nobody clocked out (missed_out): the hours are unknown, not zero.
    minutes: Mapped[int | None] = mapped_column(Integer)
    missed_out: Mapped[bool] = mapped_column(Boolean, default=False, server_default=false(), nullable=False)
    # self = tapped by the person; owner = typed or corrected by the owner.
    source: Mapped[str] = mapped_column(String(10), default="self", server_default="self", nullable=False)
    user = relationship("User")


# --- Money -------------------------------------------------------------------

class Invoice(Base, TimestampMixin):
    """Issued automatically for every new membership; payments linked to it reduce due_amount."""

    __tablename__ = "invoices"
    id: Mapped[str] = mapped_column(String(36), primary_key=True, default=new_id)
    gym_id: Mapped[str] = mapped_column(String(36), ForeignKey("gyms.id"), index=True, nullable=False)
    member_id: Mapped[str] = mapped_column(String(36), ForeignKey("members.id"), index=True, nullable=False)
    membership_id: Mapped[str | None] = mapped_column(String(36), ForeignKey("memberships.id"), index=True)
    invoice_number: Mapped[str] = mapped_column(String(60), nullable=False)  # unique per gym
    issued_on: Mapped[date | None] = mapped_column(Date)
    amount: Mapped[Decimal] = mapped_column(Numeric(10, 2), nullable=False)
    due_amount: Mapped[Decimal] = mapped_column(Numeric(10, 2), nullable=False)
    status: Mapped[str] = mapped_column(String(30), default="pending")  # pending | partial | paid | void | cancelled | written_off
    # GST snapshot at issue time (None when the gym had no GSTIN). amount = taxable + tax.
    gst_rate: Mapped[Decimal | None] = mapped_column(Numeric(4, 2))
    taxable_amount: Mapped[Decimal | None] = mapped_column(Numeric(10, 2))
    tax_amount: Mapped[Decimal | None] = mapped_column(Numeric(10, 2))
    gstin: Mapped[str | None] = mapped_column(String(15))
    description: Mapped[str | None] = mapped_column(String(255))
    member = relationship("Member")
    membership = relationship("Membership")


class Payment(Base, TimestampMixin):
    __tablename__ = "payments"
    id: Mapped[str] = mapped_column(String(36), primary_key=True, default=new_id)
    gym_id: Mapped[str] = mapped_column(String(36), ForeignKey("gyms.id"), index=True, nullable=False)
    member_id: Mapped[str] = mapped_column(String(36), ForeignKey("members.id"), index=True, nullable=False)
    invoice_id: Mapped[str | None] = mapped_column(String(36), ForeignKey("invoices.id"))
    membership_id: Mapped[str | None] = mapped_column(String(36), ForeignKey("memberships.id"))
    amount: Mapped[Decimal] = mapped_column(Numeric(10, 2), nullable=False)
    paid_amount: Mapped[Decimal] = mapped_column(Numeric(10, 2), nullable=False)
    due_amount: Mapped[Decimal] = mapped_column(Numeric(10, 2), nullable=False)
    payment_date: Mapped[date] = mapped_column(Date, nullable=False, index=True)
    payment_method: Mapped[str] = mapped_column(String(40), nullable=False)
    reference: Mapped[str | None] = mapped_column(String(120))
    note: Mapped[str | None] = mapped_column(Text)
    # Set on a payment that clears (part of) an earlier payment's due.
    settles_payment_id: Mapped[str | None] = mapped_column(String(36), ForeignKey("payments.id"), index=True)
    # A wrong or refunded payment is voided, never deleted: it stays in the history. A
    # refund counts as money out on the day of voided_at; a mistake doesn't count at all.
    status: Mapped[str] = mapped_column(String(20), default="ok", server_default="ok", nullable=False)  # ok | void
    voided_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True))
    voided_by: Mapped[str | None] = mapped_column(String(36), ForeignKey("users.id"))
    void_reason: Mapped[str | None] = mapped_column(String(255))
    refunded: Mapped[bool] = mapped_column(Boolean, default=False, server_default=false(), nullable=False)
    member = relationship("Member")
    invoice = relationship("Invoice")

    @property
    def member_name(self) -> str:
        return self.member.name


class PaymentClaim(Base, TimestampMixin):
    """A member paid the gym by UPI from their app and typed the 12-digit reference. The money
    is already in the gym's bank; the desk checks it there and confirms, which records the
    payment (and, for a plan, the membership). It counts for nothing until then."""

    __tablename__ = "payment_claims"
    __table_args__ = (
        CheckConstraint("(invoice_id IS NULL) <> (plan_id IS NULL)", name="ck_payment_claims_one_target"),
        # One live claim per bank reference in a gym; a rejected one can be sent again.
        Index("ux_payment_claims_reference", "gym_id", "reference", unique=True,
              sqlite_where=text("status <> 'rejected'"), postgresql_where=text("status <> 'rejected'")),
        Index("ix_payment_claims_gym_status", "gym_id", "status", "created_at"),
    )
    id: Mapped[str] = mapped_column(String(36), primary_key=True, default=new_id)
    gym_id: Mapped[str] = mapped_column(String(36), ForeignKey("gyms.id"), nullable=False)
    member_id: Mapped[str] = mapped_column(String(36), ForeignKey("members.id"), index=True, nullable=False)
    # What it pays for: an open invoice, or a new membership on a plan.
    invoice_id: Mapped[str | None] = mapped_column(String(36), ForeignKey("invoices.id"))
    plan_id: Mapped[str | None] = mapped_column(String(36), ForeignKey("membership_plans.id"))
    # The plan's price when the member paid: a later price change doesn't touch them.
    plan_price: Mapped[Decimal | None] = mapped_column(Numeric(10, 2))
    amount: Mapped[Decimal] = mapped_column(Numeric(10, 2), nullable=False)
    reference: Mapped[str] = mapped_column(String(120), nullable=False)
    paid_on: Mapped[date] = mapped_column(Date, nullable=False)
    status: Mapped[str] = mapped_column(String(20), default="pending", server_default="pending", nullable=False)  # pending | confirmed | rejected
    reject_reason: Mapped[str | None] = mapped_column(String(255))
    payment_id: Mapped[str | None] = mapped_column(String(36), ForeignKey("payments.id"))
    decided_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True))
    decided_by: Mapped[str | None] = mapped_column(String(36), ForeignKey("users.id"))
    member = relationship("Member")
    invoice = relationship("Invoice")
    plan = relationship("MembershipPlan")


# --- Notifications and audit ----------------------------------------------

class Notification(Base, TimestampMixin):
    __tablename__ = "notifications"
    id: Mapped[str] = mapped_column(String(36), primary_key=True, default=new_id)
    gym_id: Mapped[str] = mapped_column(String(36), ForeignKey("gyms.id"), index=True, nullable=False)
    member_id: Mapped[str | None] = mapped_column(String(36), ForeignKey("members.id"), index=True)
    channel: Mapped[str] = mapped_column(String(40), default="in_app")
    notification_type: Mapped[str] = mapped_column(String(60), nullable=False)
    title: Mapped[str] = mapped_column(String(160), nullable=False)
    message: Mapped[str] = mapped_column(Text, nullable=False)
    status: Mapped[str] = mapped_column(String(30), default="pending")  # pending | sent | failed | dismissed (by a person) | withdrawn (by the daily job)
    scheduled_for: Mapped[datetime | None] = mapped_column(DateTime(timezone=True))
    # Set by scheduled jobs so a re-run never creates the same reminder twice.
    dedupe_key: Mapped[str | None] = mapped_column(String(160), unique=True)
    # When the member opened it in the app.
    read_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True))
    member = relationship("Member")


class AuditLog(Base):
    __tablename__ = "audit_logs"
    id: Mapped[str] = mapped_column(String(36), primary_key=True, default=new_id)
    gym_id: Mapped[str | None] = mapped_column(String(36), ForeignKey("gyms.id"), index=True)
    actor_user_id: Mapped[str | None] = mapped_column(String(36), ForeignKey("users.id"))
    action: Mapped[str] = mapped_column(String(120), nullable=False)
    entity_type: Mapped[str] = mapped_column(String(80), nullable=False)
    entity_id: Mapped[str | None] = mapped_column(String(36))
    detail: Mapped[str | None] = mapped_column(String(255))
    # Set in Python (microseconds) so entries made in the same second keep their order.
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=lambda: datetime.now(UTC), server_default=func.now(), index=True)
    actor = relationship("User")


class LoginFailure(Base):
    """Failed logins, in the database so every API replica sees the same count."""

    __tablename__ = "login_failures"
    id: Mapped[str] = mapped_column(String(36), primary_key=True, default=new_id)
    key: Mapped[str] = mapped_column(String(255), nullable=False)
    failed_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), nullable=False)


class SubscriptionPayment(Base, TimestampMixin):
    """A gym paying GymFlow for a paid tier (recorded by the platform operator)."""

    __tablename__ = "subscription_payments"
    id: Mapped[str] = mapped_column(String(36), primary_key=True, default=new_id)
    gym_id: Mapped[str] = mapped_column(String(36), ForeignKey("gyms.id"), index=True, nullable=False)
    tier: Mapped[str] = mapped_column(String(20), nullable=False)
    months: Mapped[int] = mapped_column(Integer, nullable=False)
    amount: Mapped[Decimal] = mapped_column(Numeric(10, 2), nullable=False)
    paid_on: Mapped[date] = mapped_column(Date, nullable=False)
    reference: Mapped[str | None] = mapped_column(String(120), unique=True)
    valid_until: Mapped[date] = mapped_column(Date, nullable=False)
    # Days added for paid time left on the previous tier when the gym changed tier.
    credit_days: Mapped[int] = mapped_column(Integer, default=0, server_default="0", nullable=False)
    recorded_by: Mapped[str | None] = mapped_column(String(36), ForeignKey("users.id"))


# --- Nutrition: calorie tracker ---------------------------------------------

class Food(Base, TimestampMixin):
    """A food with nutrition per 100 g. gym_id NULL = the shared catalogue every gym sees."""

    __tablename__ = "foods"
    __table_args__ = (UniqueConstraint("gym_id", "name", name="uq_foods_gym_name"),)
    id: Mapped[str] = mapped_column(String(36), primary_key=True, default=new_id)
    gym_id: Mapped[str | None] = mapped_column(String(36), ForeignKey("gyms.id"), index=True)
    name: Mapped[str] = mapped_column(String(120), nullable=False)
    name_hi: Mapped[str | None] = mapped_column(String(120))
    category: Mapped[str] = mapped_column(String(40), default="other")
    kcal_per_100g: Mapped[Decimal] = mapped_column(Numeric(7, 2), nullable=False)
    protein_per_100g: Mapped[Decimal] = mapped_column(Numeric(6, 2), default=0)
    carbs_per_100g: Mapped[Decimal] = mapped_column(Numeric(6, 2), default=0)
    fat_per_100g: Mapped[Decimal] = mapped_column(Numeric(6, 2), default=0)
    serving_name: Mapped[str] = mapped_column(String(40), default="bowl")
    serving_grams: Mapped[Decimal] = mapped_column(Numeric(7, 1), default=150)


class FoodLog(Base, TimestampMixin):
    """One eaten portion. Nutrition is stored as a snapshot so later catalogue edits
    don't rewrite history."""

    __tablename__ = "food_logs"
    id: Mapped[str] = mapped_column(String(36), primary_key=True, default=new_id)
    gym_id: Mapped[str] = mapped_column(String(36), ForeignKey("gyms.id"), index=True, nullable=False)
    member_id: Mapped[str] = mapped_column(String(36), ForeignKey("members.id"), index=True, nullable=False)
    food_id: Mapped[str] = mapped_column(String(36), ForeignKey("foods.id"), nullable=False)
    log_date: Mapped[date] = mapped_column(Date, nullable=False)
    meal: Mapped[str] = mapped_column(String(20), nullable=False, default="lunch")
    grams: Mapped[Decimal] = mapped_column(Numeric(7, 1), nullable=False)
    # Home cooking varies most in oil: each teaspoon (5 g) adds 45 kcal and 5 g fat.
    extra_oil_tsp: Mapped[Decimal] = mapped_column(Numeric(3, 1), default=0, server_default="0", nullable=False)
    kcal: Mapped[Decimal] = mapped_column(Numeric(8, 1), nullable=False)
    protein_g: Mapped[Decimal] = mapped_column(Numeric(7, 1), nullable=False)
    carbs_g: Mapped[Decimal] = mapped_column(Numeric(7, 1), nullable=False)
    fat_g: Mapped[Decimal] = mapped_column(Numeric(7, 1), nullable=False)
    food = relationship("Food", lazy="joined")


# --- Strength tracker --------------------------------------------------------

class Exercise(Base, TimestampMixin):
    """Three kinds:
    shared   gym_id NULL                     the catalogue every gym sees; nobody changes it
    gym      gym_id set, member_id NULL      the gym's list; its owner and trainers change it
    private  gym_id and member_id both set   one member's own; seen by the member, and by the
                                             owner and trainers when they open that member
    Names are unique (in the database exactly, in the app ignoring case) within the gym's
    list and within each member's own; a private name may match the gym's or another member's.
    """

    __tablename__ = "exercises"
    __table_args__ = (
        Index("ux_exercises_gym_name", "gym_id", "name", unique=True, sqlite_where=text("member_id IS NULL"), postgresql_where=text("member_id IS NULL")),
        Index("ux_exercises_member_name", "member_id", "name", unique=True,
              sqlite_where=text("member_id IS NOT NULL"), postgresql_where=text("member_id IS NOT NULL")),
    )
    id: Mapped[str] = mapped_column(String(36), primary_key=True, default=new_id)
    gym_id: Mapped[str | None] = mapped_column(String(36), ForeignKey("gyms.id"), index=True)
    member_id: Mapped[str | None] = mapped_column(String(36), ForeignKey("members.id"), index=True)
    name: Mapped[str] = mapped_column(String(120), nullable=False)
    name_hi: Mapped[str | None] = mapped_column(String(120))
    primary_muscle: Mapped[str] = mapped_column(String(30), nullable=False, index=True)
    # Comma-separated helper muscles, e.g. "triceps,shoulders" for bench press.
    secondary_muscles: Mapped[str] = mapped_column(String(120), default="", server_default="", nullable=False)
    equipment: Mapped[str] = mapped_column(String(30), default="barbell")

    @property
    def secondary_list(self) -> list[str]:
        return [m for m in (self.secondary_muscles or "").split(",") if m]


class WorkoutSet(Base, TimestampMixin):
    __tablename__ = "workout_sets"
    id: Mapped[str] = mapped_column(String(36), primary_key=True, default=new_id)
    gym_id: Mapped[str] = mapped_column(String(36), ForeignKey("gyms.id"), index=True, nullable=False)
    member_id: Mapped[str] = mapped_column(String(36), ForeignKey("members.id"), index=True, nullable=False)
    exercise_id: Mapped[str] = mapped_column(String(36), ForeignKey("exercises.id"), nullable=False)
    performed_on: Mapped[date] = mapped_column(Date, nullable=False)
    weight_kg: Mapped[Decimal] = mapped_column(Numeric(6, 2), nullable=False)
    reps: Mapped[int] = mapped_column(Integer, nullable=False)
    # "How many more could you do?" after the set: 0 to 3 (3 = 3 or more). None = not asked,
    # which counts as 0.
    reps_left: Mapped[int | None] = mapped_column(Integer)
    # Estimated one-rep max (mean of Epley and Brzycki over reps + reps_left, at most 12;
    # see strength_service), stored so progress queries don't recompute it.
    e1rm_kg: Mapped[Decimal] = mapped_column(Numeric(7, 2), nullable=False)
    # Weight actually moved: weight_kg, plus body weight for bodyweight exercises. Volume uses it.
    load_kg: Mapped[Decimal] = mapped_column(Numeric(6, 2), nullable=False)
    exercise = relationship("Exercise", lazy="joined")


class BodyLog(Base, TimestampMixin):
    """One day's weigh-in and tape measurements. Any field may be empty: a member can
    weigh in daily and measure once a month. One row per member per day."""

    __tablename__ = "body_logs"
    __table_args__ = (UniqueConstraint("member_id", "logged_on", name="uq_body_logs_member_day"),)
    id: Mapped[str] = mapped_column(String(36), primary_key=True, default=new_id)
    gym_id: Mapped[str] = mapped_column(String(36), ForeignKey("gyms.id"), index=True, nullable=False)
    member_id: Mapped[str] = mapped_column(String(36), ForeignKey("members.id"), index=True, nullable=False)
    logged_on: Mapped[date] = mapped_column(Date, nullable=False)
    weight_kg: Mapped[Decimal | None] = mapped_column(Numeric(5, 1))
    waist_cm: Mapped[Decimal | None] = mapped_column(Numeric(5, 1))
    chest_cm: Mapped[Decimal | None] = mapped_column(Numeric(5, 1))
    arm_cm: Mapped[Decimal | None] = mapped_column(Numeric(5, 1))
    thigh_cm: Mapped[Decimal | None] = mapped_column(Numeric(5, 1))


# --- Sessions, password resets ------------------------------------------------

class RefreshSession(Base):
    """One row per refresh token. A refresh token works once: using it revokes the row
    and issues a new one. Using a revoked token again means it was copied, so every
    session of that user ends."""

    __tablename__ = "refresh_sessions"
    id: Mapped[str] = mapped_column(String(36), primary_key=True, default=new_id)
    user_id: Mapped[str] = mapped_column(String(36), ForeignKey("users.id"), index=True, nullable=False)
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=lambda: datetime.now(UTC), nullable=False)
    expires_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), nullable=False, index=True)
    revoked_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True))
    replaced_by: Mapped[str | None] = mapped_column(String(36))
    user_agent: Mapped[str | None] = mapped_column(String(255))


class PasswordResetToken(Base):
    __tablename__ = "password_reset_tokens"
    id: Mapped[str] = mapped_column(String(36), primary_key=True, default=new_id)
    user_id: Mapped[str] = mapped_column(String(36), ForeignKey("users.id"), index=True, nullable=False)
    token_hash: Mapped[str] = mapped_column(String(64), unique=True, nullable=False)
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=lambda: datetime.now(UTC), nullable=False)
    expires_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), nullable=False)
    used_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True))
    user = relationship("User")


# --- Website and apps ---------------------------------------------------------

class Lead(Base):
    """A gym owner asking for a demo from the public website."""

    __tablename__ = "leads"
    id: Mapped[str] = mapped_column(String(36), primary_key=True, default=new_id)
    name: Mapped[str] = mapped_column(String(120), nullable=False)
    gym_name: Mapped[str] = mapped_column(String(160), nullable=False)
    city: Mapped[str] = mapped_column(String(80), nullable=False)
    phone: Mapped[str] = mapped_column(String(30), nullable=False)
    email: Mapped[str | None] = mapped_column(String(180))
    members: Mapped[int | None] = mapped_column(Integer)
    message: Mapped[str | None] = mapped_column(Text)
    status: Mapped[str] = mapped_column(String(20), default="new", server_default="new", nullable=False)  # new | contacted | won | lost
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=lambda: datetime.now(UTC), nullable=False, index=True)


class ProfilePhoto(Base):
    """A person's photo (optional, for anyone): a member's sits on the member record, a
    staff login's on the login. Stored as a square WebP drawn again from the upload,
    so nothing of the original file survives: no EXIF, no GPS position."""

    __tablename__ = "profile_photos"
    __table_args__ = (CheckConstraint("(user_id IS NULL) <> (member_id IS NULL)", name="ck_profile_photos_one_owner"),)
    id: Mapped[str] = mapped_column(String(36), primary_key=True, default=new_id)
    user_id: Mapped[str | None] = mapped_column(String(36), ForeignKey("users.id"), unique=True)
    member_id: Mapped[str | None] = mapped_column(String(36), ForeignKey("members.id"), unique=True)
    image: Mapped[bytes] = mapped_column(LargeBinary, nullable=False)  # 512 x 512
    thumb: Mapped[bytes] = mapped_column(LargeBinary, nullable=False)  # 128 x 128
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=lambda: datetime.now(UTC), server_default=func.now(), nullable=False)


class Device(Base):
    """A phone or browser that can receive push notifications (Android, iOS, web)."""

    __tablename__ = "devices"
    id: Mapped[str] = mapped_column(String(36), primary_key=True, default=new_id)
    user_id: Mapped[str] = mapped_column(String(36), ForeignKey("users.id"), index=True, nullable=False)
    platform: Mapped[str] = mapped_column(String(20), nullable=False)  # android | ios | web
    push_token: Mapped[str] = mapped_column(String(512), unique=True, nullable=False)
    app_version: Mapped[str | None] = mapped_column(String(20))
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=lambda: datetime.now(UTC), nullable=False)
    last_seen_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=lambda: datetime.now(UTC), nullable=False)


Index("ux_gyms_join_code", Gym.join_code, unique=True)
Index("ix_members_gym_search", Member.gym_id, Member.name, Member.mobile_number, Member.email)
Index("ix_memberships_gym_expiry", Membership.gym_id, Membership.expiry_date, Membership.status)
Index("ix_attendance_gym_checkin", AttendanceRecord.gym_id, AttendanceRecord.check_in_time)
# One member's visits, newest first (check-in, the member's own page, a member's history).
# Without it the database walks the whole gym's visits by time to find that member's.
Index("ix_attendance_member_checkin", AttendanceRecord.member_id, AttendanceRecord.check_in_time)
Index("ix_payments_gym_date", Payment.gym_id, Payment.payment_date)
Index("ix_payments_member_date", Payment.member_id, Payment.payment_date)
Index("ix_notifications_gym_member", Notification.gym_id, Notification.member_id)
Index("ix_food_logs_gym_member_date", FoodLog.gym_id, FoodLog.member_id, FoodLog.log_date)
Index("ix_login_failures_key_time", LoginFailure.key, LoginFailure.failed_at)
# A bank reference counts once per gym; a voided payment frees it.
Index("ux_payments_gym_reference", Payment.gym_id, Payment.reference, unique=True,
      sqlite_where=text("status <> 'void'"), postgresql_where=text("status <> 'void'"))
Index("ix_invoices_gym_number", Invoice.gym_id, Invoice.invoice_number, unique=True)
Index("ix_payments_gym_status", Payment.gym_id, Payment.status)
Index("ix_workout_sets_gym_member_date", WorkoutSet.gym_id, WorkoutSet.member_id, WorkoutSet.performed_on)
Index("ix_body_logs_gym_member_day", BodyLog.gym_id, BodyLog.member_id, BodyLog.logged_on)
