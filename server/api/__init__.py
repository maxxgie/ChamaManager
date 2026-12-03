"""API package: FastAPI routers."""
from server.api.auth import router as auth_router
from server.api.members import router as members_router
from server.api.contributions import router as contributions_router
from server.api.loans import router as loans_router
from server.api.dividends import router as dividends_router
from server.api.payments import router as payments_router
from server.api.sync import router as sync_router
from server.api.activities import router as activities_router
from server.api.reports import router as reports_router

routers = [
    auth_router,
    members_router,
    contributions_router,
    loans_router,
    dividends_router,
    payments_router,
    sync_router,
    activities_router,
    reports_router,
]

__all__ = ["routers"]