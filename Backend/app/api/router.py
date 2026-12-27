from fastapi import APIRouter

from app.api.routes import (
    account,
    attendance,
    audit,
    auth,
    dashboard,
    gyms,
    join_requests,
    me,
    members,
    memberships,
    notifications,
    nutrition,
    payment_claims,
    payments,
    public,
    reports,
    staff_attendance,
    strength,
    users,
)

api_router = APIRouter()
api_router.include_router(auth.router, prefix="/auth", tags=["auth"])
api_router.include_router(account.router, prefix="/account", tags=["my account"])
api_router.include_router(gyms.router, prefix="/gyms", tags=["gyms"])
api_router.include_router(users.router, prefix="/users", tags=["users"])
api_router.include_router(members.router, prefix="/members", tags=["members"])
api_router.include_router(join_requests.router, prefix="/join-requests", tags=["joining forms"])
api_router.include_router(memberships.router, prefix="/membership-plans", tags=["membership-plans"])
api_router.include_router(memberships.membership_router, prefix="/memberships", tags=["memberships"])
api_router.include_router(attendance.router, prefix="/attendance", tags=["attendance"])
api_router.include_router(staff_attendance.router, prefix="/staff-attendance", tags=["staff attendance"])
api_router.include_router(payment_claims.my_router, prefix="/me", tags=["member self-service"])
api_router.include_router(payment_claims.router, prefix="/payment-claims", tags=["payments"])
api_router.include_router(payments.router, prefix="/payments", tags=["payments"])
api_router.include_router(payments.invoice_router, prefix="/invoices", tags=["invoices"])
api_router.include_router(notifications.router, prefix="/notifications", tags=["notifications"])
api_router.include_router(dashboard.router, prefix="/dashboard", tags=["dashboard"])
api_router.include_router(reports.router, prefix="/reports", tags=["reports"])
api_router.include_router(me.router, prefix="/me", tags=["member self-service"])
api_router.include_router(nutrition.router, prefix="/nutrition", tags=["nutrition"])
api_router.include_router(strength.router, prefix="/strength", tags=["strength"])
api_router.include_router(audit.router, prefix="/audit", tags=["audit"])
api_router.include_router(public.router, prefix="/public", tags=["public website and apps"])
api_router.include_router(join_requests.public_router, prefix="/public/join", tags=["joining forms"])
api_router.include_router(public.leads_router, prefix="/leads", tags=["leads"])
