from fastapi import APIRouter

from app.api.v1.admin import router as admin_router
from app.api.v1.ai_config import router as ai_config_router
from app.api.v1.audit_logs import router as audit_logs_router
from app.api.v1.dashboard import router as dashboard_router
from app.api.v1.github import router as github_router
from app.api.v1.scans import router as scans_router
from app.api.v1.users import router as users_router

api_v1_router = APIRouter(prefix="/api/v1")
api_v1_router.include_router(users_router)
api_v1_router.include_router(ai_config_router)
api_v1_router.include_router(scans_router)
api_v1_router.include_router(github_router)
api_v1_router.include_router(dashboard_router)
api_v1_router.include_router(audit_logs_router)
api_v1_router.include_router(admin_router)
