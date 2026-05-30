from fastapi import APIRouter
from app.api.v1 import auth, users, materials, lines, pn_mappings, bom, production_days, trial_change, demands, schedule

router = APIRouter()
router.include_router(auth.router, prefix="/auth", tags=["认证"])
router.include_router(users.router, prefix="/users", tags=["用户管理"])
router.include_router(materials.router, prefix="/materials", tags=["料号信息"])
router.include_router(lines.router, prefix="/lines", tags=["线体管理"])
router.include_router(pn_mappings.router, prefix="/pn-mappings", tags=["PN-成品对应"])
router.include_router(bom.router, prefix="/bom", tags=["成品-子料BOM"])
router.include_router(production_days.router, prefix="/production-days", tags=["排产天数"])
router.include_router(trial_change.router, prefix="/trial-changes", tags=["试产换线"])
router.include_router(demands.router, prefix="/demands", tags=["需求管理"])
router.include_router(schedule.router, prefix="/schedule", tags=["排产计算"])
