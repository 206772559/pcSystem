from sqlalchemy import Column, Integer, String, Float, DateTime, ForeignKey, func
from app.core.database import Base

class MaterialInfo(Base):
    __tablename__ = "material_info"

    id = Column(Integer, primary_key=True, autoincrement=True)
    material_no = Column(String(100), unique=True, nullable=False, index=True)
    material_name = Column(String(200), nullable=False)
    work_stage = Column(String(20), nullable=False)
    uph = Column(Float, nullable=False, default=0)
    standard_hours = Column(Float)
    customer = Column(String(100))
    project = Column(String(100))
    model = Column(String(100))
    remark = Column(String(500))
    bottleneck_hours = Column(Float)
    balance_rate = Column(Float)
    created_at = Column(DateTime, server_default=func.now())

class MaterialLineBody(Base):
    __tablename__ = "material_line_bodies"

    id = Column(Integer, primary_key=True, autoincrement=True)
    material_id = Column(Integer, ForeignKey("material_info.id", ondelete="CASCADE"), nullable=False)
    line_body_id = Column(Integer, ForeignKey("line_bodies.id"), nullable=False)
    labor_per_line = Column(Integer, nullable=False, default=1)
    uph = Column(Float, default=0)
    bottleneck_hours = Column(Float)
    balance_rate = Column(Float)
