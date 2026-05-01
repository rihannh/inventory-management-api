"""
API v1 router aggregator.

Collects all endpoint routers and exposes a single ``v1_router`` that can be
included in the FastAPI application with the ``/api/v1`` prefix.
"""

from fastapi import APIRouter

from app.api.v1.endpoints import (
    audit_logs,
    auth,
    divisions,
    items,
    reports,
    requests,
    stock_movements,
    users,
)

v1_router = APIRouter(prefix="/api/v1")

v1_router.include_router(auth.router)
v1_router.include_router(users.router)
v1_router.include_router(divisions.router)
v1_router.include_router(items.router)
v1_router.include_router(requests.router)
v1_router.include_router(stock_movements.router)
v1_router.include_router(audit_logs.router)
v1_router.include_router(reports.router)
