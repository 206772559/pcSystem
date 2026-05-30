from sqlalchemy import Column, Integer, String, Float, DateTime, func
from app.core.database import Base

class ScheduleResult(Base):
    __tablename__ = "schedule_result"

    id = Column(Integer, primary_key=True, autoincrement=True)
    task_id = Column(String(50), nullable=False, index=True)
    demand_version = Column(String(20))
    customer_pn = Column(String(100))
    finish_material = Column(String(100))
    sub_material = Column(String(100))
    finish_line = Column(String(30))
    sub_line = Column(String(30))
    schedule_date = Column(String(20))
    require_qty = Column(Integer, default=0)
    scheduled_qty = Column(Integer, default=0)
    unscheduled_qty = Column(Integer, default=0)
    need_hours = Column(Float, default=0)
    uph = Column(Float, default=0)
    labor = Column(Integer, default=1)
    line_remaining_hours = Column(Float, default=0)
    line_initial_hours = Column(Float, default=0)
    pd_version = Column(String(20))
    tlc_version = Column(String(20))
    remark = Column(String(500))
    created_at = Column(DateTime, server_default=func.now())
