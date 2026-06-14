from fastapi import APIRouter

from app.api.routes import attendance, auth, dashboard, gyms, members, memberships, notifications, payments, reports, users


api_router = APIRouter()
api_router.include_router(auth.router, prefix="/auth", tags=["auth"])
api_router.include_router(gyms.router, prefix="/gyms", tags=["gyms"])
api_router.include_router(users.router, prefix="/users", tags=["users"])
api_router.include_router(members.router, prefix="/members", tags=["members"])
api_router.include_router(memberships.router, prefix="/membership-plans", tags=["membership-plans"])
api_router.include_router(memberships.membership_router, prefix="/memberships", tags=["memberships"])
api_router.include_router(attendance.router, prefix="/attendance", tags=["attendance"])
api_router.include_router(payments.router, prefix="/payments", tags=["payments"])
api_router.include_router(payments.invoice_router, prefix="/invoices", tags=["invoices"])
api_router.include_router(notifications.router, prefix="/notifications", tags=["notifications"])
api_router.include_router(dashboard.router, prefix="/dashboard", tags=["dashboard"])
api_router.include_router(reports.router, prefix="/reports", tags=["reports"])
