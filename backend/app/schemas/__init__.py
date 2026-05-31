from pydantic import BaseModel, Field
from datetime import datetime
from typing import Optional, Any

# ── Auth ──
class LoginRequest(BaseModel):
    username: str
    password: str

class RegisterRequest(BaseModel):
    username: str = Field(min_length=2, max_length=50)
    password: str = Field(min_length=4, max_length=100)
    confirm_password: str
    real_name: str = Field(min_length=1, max_length=50)

class TokenResponse(BaseModel):
    access_token: str
    token_type: str = "bearer"
    user: dict

class UserOut(BaseModel):
    id: int
    username: str
    real_name: str
    role_name: str
    is_active: bool
    created_at: datetime | None

    model_config = {"from_attributes": True}

class UserCreate(BaseModel):
    username: str = Field(min_length=2, max_length=50)
    password: str = Field(min_length=4, max_length=100)
    real_name: str
    role_id: int

class UserUpdate(BaseModel):
    real_name: Optional[str] = None
    role_id: Optional[int] = None
    is_active: Optional[bool] = None
    password: Optional[str] = None

# ── Materials ──
class MaterialLineBodyIn(BaseModel):
    line_body_id: int
    labor_per_line: int = 1
    uph: float = 0
    bottleneck_hours: Optional[float] = None
    balance_rate: Optional[float] = None

class MaterialCreate(BaseModel):
    material_no: str
    material_name: str
    work_stage: str
    customer: str = ""
    project: str = ""
    model: str = ""
    remark: str = ""
    line_bodies: list[MaterialLineBodyIn] = []

class MaterialUpdate(BaseModel):
    material_name: Optional[str] = None
    work_stage: Optional[str] = None
    customer: Optional[str] = None
    project: Optional[str] = None
    model: Optional[str] = None
    remark: Optional[str] = None
    line_bodies: Optional[list[MaterialLineBodyIn]] = None

# ── Lines ──
class LineCreate(BaseModel):
    line_no: str = ""
    line_name: str
    is_active: bool = True

class LineUpdate(BaseModel):
    line_name: Optional[str] = None
    is_active: Optional[bool] = None

# ── PN Mappings ──
class PnMappingCreate(BaseModel):
    customer_pn: str
    finish_material: str
    customer: str = ""
    model: str = ""
    project: str = ""

class PnMappingUpdate(BaseModel):
    finish_material: Optional[str] = None
    customer: Optional[str] = None
    model: Optional[str] = None
    project: Optional[str] = None
    status: Optional[int] = None

# ── BOM ──
class BomCreate(BaseModel):
    finish_material: str
    sub_material: str
    usage_qty: int = 1
    unit: str = "个"
    status: int = 1

class BomUpdate(BaseModel):
    usage_qty: Optional[int] = None
    unit: Optional[str] = None
    status: Optional[int] = None

# ── Production Days (Version) ──
class ProductionDayCreate(BaseModel):
    year: int
    month: int
    available_days: int
    work_hours: float = 8
    efficiency_discount: float = 1.0
    remark: str = ""

# ── Trial Line Change (Version) ──
class TrialChangeCreate(BaseModel):
    line_no: str
    plan_month: str
    trial_qty: int = 0
    trial_time_per: float = 0
    change_times: int = 0
    change_time_per: float = 0
    maintenance_time: float = 0
    remark: str = ""

# ── Demands ──
class DemandCreate(BaseModel):
    project_team: str = ""
    customer: str = ""
    project: str = ""
    model: str = ""
    customer_pn: str = ""
    version: str = ""
    dynamic_dates: list[dict] = []

# ── Schedule ──
class ScheduleRunRequest(BaseModel):
    version: str

# ── Common ──
class PaginatedResponse(BaseModel):
    items: list
    total: int
    page: int
    page_size: int

class MessageResponse(BaseModel):
    message: str
    success: bool = True
