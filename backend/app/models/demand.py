from sqlalchemy import Column, Integer, String, DateTime, JSON, func
from app.core.database import Base

class DemandPlan(Base):
    __tablename__ = "demand_plan"

    id = Column(Integer, primary_key=True, autoincrement=True)
    project_team = Column(String(100))
    customer = Column(String(100))
    project = Column(String(100))
    model = Column(String(100))
    customer_pn = Column(String(100))
    version = Column(String(30), default="")
    dynamic_dates = Column(JSON)
    created_at = Column(DateTime, server_default=func.now())
