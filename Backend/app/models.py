from datetime import datetime, date
import uuid

from sqlalchemy import Boolean, Date, DateTime, ForeignKey, Index, Integer, Numeric, String, Text, func
from sqlalchemy.orm import Mapped, mapped_column, relationship

from app.core.database import Base


def new_id() -> str:
    return str(uuid.uuid4())


class TimestampMixin:
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), server_default=func.now())
    updated_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), server_default=func.now(), onupdate=func.now())


class Gym(Base, TimestampMixin):
    __tablename__ = "gyms"
    id: Mapped[str] = mapped_column(String(36), primary_key=True, default=new_id)
    name: Mapped[str] = mapped_column(String(160), nullable=False)
    owner_name: Mapped[str] = mapped_column(String(120), nullable=False)
    email: Mapped[str] = mapped_column(String(180), unique=True, nullable=False)
    mobile: Mapped[str] = mapped_column(String(30), nullable=False)
    address: Mapped[str | None] = mapped_column(Text)
    status: Mapped[str] = mapped_column(String(30), default="active")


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
    gym = relationship("Gym")
    role = relationship("Role")


class Member(Base, TimestampMixin):
    __tablename__ = "members"
    id: Mapped[str] = mapped_column(String(36), primary_key=True, default=new_id)
    gym_id: Mapped[str] = mapped_column(String(36), ForeignKey("gyms.id"), index=True, nullable=False)
    user_id: Mapped[str | None] = mapped_column(String(36), ForeignKey("users.id"), nullable=True)
    name: Mapped[str] = mapped_column(String(140), nullable=False, index=True)
    mobile_number: Mapped[str] = mapped_column(String(30), nullable=False, index=True)
    email: Mapped[str | None] = mapped_column(String(180), index=True)
    address: Mapped[str | None] = mapped_column(Text)
    emergency_contact: Mapped[str | None] = mapped_column(String(80))
    join_date: Mapped[date] = mapped_column(Date, nullable=False)
    status: Mapped[str] = mapped_column(String(30), default="active", index=True)
    qr_token: Mapped[str] = mapped_column(String(80), unique=True, default=new_id)
    gym = relationship("Gym")
    user = relationship("User")


class MembershipPlan(Base, TimestampMixin):
    __tablename__ = "membership_plans"
    id: Mapped[str] = mapped_column(String(36), primary_key=True, default=new_id)
    gym_id: Mapped[str] = mapped_column(String(36), ForeignKey("gyms.id"), index=True, nullable=False)
    name: Mapped[str] = mapped_column(String(80), nullable=False)
    duration_months: Mapped[int] = mapped_column(Integer, nullable=False)
    price: Mapped[float] = mapped_column(Numeric(10, 2), nullable=False)
    is_active: Mapped[bool] = mapped_column(Boolean, default=True)


class Membership(Base, TimestampMixin):
    __tablename__ = "memberships"
    id: Mapped[str] = mapped_column(String(36), primary_key=True, default=new_id)
    gym_id: Mapped[str] = mapped_column(String(36), ForeignKey("gyms.id"), index=True, nullable=False)
    member_id: Mapped[str] = mapped_column(String(36), ForeignKey("members.id"), index=True, nullable=False)
    plan_id: Mapped[str] = mapped_column(String(36), ForeignKey("membership_plans.id"), nullable=False)
    start_date: Mapped[date] = mapped_column(Date, nullable=False)
    expiry_date: Mapped[date] = mapped_column(Date, index=True, nullable=False)
    status: Mapped[str] = mapped_column(String(30), default="active", index=True)
    member = relationship("Member")
    plan = relationship("MembershipPlan")


class AttendanceRecord(Base, TimestampMixin):
    __tablename__ = "attendance_records"
    id: Mapped[str] = mapped_column(String(36), primary_key=True, default=new_id)
    gym_id: Mapped[str] = mapped_column(String(36), ForeignKey("gyms.id"), index=True, nullable=False)
    member_id: Mapped[str] = mapped_column(String(36), ForeignKey("members.id"), index=True, nullable=False)
    check_in_time: Mapped[datetime] = mapped_column(DateTime(timezone=True), nullable=False, index=True)
    check_out_time: Mapped[datetime | None] = mapped_column(DateTime(timezone=True))
    duration_minutes: Mapped[int | None] = mapped_column(Integer)
    source_type: Mapped[str] = mapped_column(String(40), default="qr_code")
    member = relationship("Member")


class Invoice(Base, TimestampMixin):
    __tablename__ = "invoices"
    id: Mapped[str] = mapped_column(String(36), primary_key=True, default=new_id)
    gym_id: Mapped[str] = mapped_column(String(36), ForeignKey("gyms.id"), index=True, nullable=False)
    member_id: Mapped[str] = mapped_column(String(36), ForeignKey("members.id"), index=True, nullable=False)
    invoice_number: Mapped[str] = mapped_column(String(60), unique=True, nullable=False)
    amount: Mapped[float] = mapped_column(Numeric(10, 2), nullable=False)
    due_amount: Mapped[float] = mapped_column(Numeric(10, 2), nullable=False)
    status: Mapped[str] = mapped_column(String(30), default="pending")


class Payment(Base, TimestampMixin):
    __tablename__ = "payments"
    id: Mapped[str] = mapped_column(String(36), primary_key=True, default=new_id)
    gym_id: Mapped[str] = mapped_column(String(36), ForeignKey("gyms.id"), index=True, nullable=False)
    member_id: Mapped[str] = mapped_column(String(36), ForeignKey("members.id"), index=True, nullable=False)
    invoice_id: Mapped[str | None] = mapped_column(String(36), ForeignKey("invoices.id"))
    amount: Mapped[float] = mapped_column(Numeric(10, 2), nullable=False)
    paid_amount: Mapped[float] = mapped_column(Numeric(10, 2), nullable=False)
    due_amount: Mapped[float] = mapped_column(Numeric(10, 2), nullable=False)
    payment_date: Mapped[date] = mapped_column(Date, nullable=False, index=True)
    payment_method: Mapped[str] = mapped_column(String(40), nullable=False)
    note: Mapped[str | None] = mapped_column(Text)
    member = relationship("Member")
    invoice = relationship("Invoice")


class Notification(Base, TimestampMixin):
    __tablename__ = "notifications"
    id: Mapped[str] = mapped_column(String(36), primary_key=True, default=new_id)
    gym_id: Mapped[str] = mapped_column(String(36), ForeignKey("gyms.id"), index=True, nullable=False)
    member_id: Mapped[str | None] = mapped_column(String(36), ForeignKey("members.id"), index=True)
    channel: Mapped[str] = mapped_column(String(40), default="in_app")
    notification_type: Mapped[str] = mapped_column(String(60), nullable=False)
    title: Mapped[str] = mapped_column(String(160), nullable=False)
    message: Mapped[str] = mapped_column(Text, nullable=False)
    status: Mapped[str] = mapped_column(String(30), default="pending")
    scheduled_for: Mapped[datetime | None] = mapped_column(DateTime(timezone=True))


class AuditLog(Base):
    __tablename__ = "audit_logs"
    id: Mapped[str] = mapped_column(String(36), primary_key=True, default=new_id)
    gym_id: Mapped[str | None] = mapped_column(String(36), ForeignKey("gyms.id"), index=True)
    actor_user_id: Mapped[str | None] = mapped_column(String(36), ForeignKey("users.id"))
    action: Mapped[str] = mapped_column(String(120), nullable=False)
    entity_type: Mapped[str] = mapped_column(String(80), nullable=False)
    entity_id: Mapped[str | None] = mapped_column(String(36))
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), server_default=func.now())


Index("ix_members_gym_search", Member.gym_id, Member.name, Member.mobile_number, Member.email)
Index("ix_memberships_gym_expiry", Membership.gym_id, Membership.expiry_date, Membership.status)
Index("ix_attendance_gym_checkin", AttendanceRecord.gym_id, AttendanceRecord.check_in_time)
Index("ix_payments_gym_date", Payment.gym_id, Payment.payment_date)
