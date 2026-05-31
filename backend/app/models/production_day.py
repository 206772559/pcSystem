from sqlalchemy import Column, Integer, String, Float, DateTime, JSON, func
from app.core.database import Base

class ProductionDay(Base):
    __tablename__ = "production_days"

    id = Column(Integer, primary_key=True, autoincrement=True)
    year = Column(Integer, nullable=False)
    month = Column(Integer, nullable=False)
    available_days = Column(Integer, nullable=False)
    work_hours = Column(Float, default=8)
    efficiency_discount = Column(Float, default=1.0)
    version = Column(String(20), unique=True, nullable=False, index=True)
    version_status = Column(Integer, default=1)
    creator = Column(String(50))
    remark = Column(String(500))
    created_at = Column(DateTime, server_default=func.now())

class ProductionDayArchive(Base):
    __tablename__ = "production_days_archive"

    id = Column(Integer, primary_key=True, autoincrement=True)
    year = Column(Integer, nullable=False)
    month = Column(Integer, nullable=False)
    available_days = Column(Integer, nullable=False)
    work_hours = Column(Float, default=8)
    efficiency_discount = Column(Float, default=1.0)
    version = Column(String(20), nullable=False)
    version_status = Column(Integer, default=0)
    creator = Column(String(50))
    remark = Column(String(500))
    created_at = Column(DateTime)

class TrialLineChange(Base):
    __tablename__ = "trial_line_change"

    id = Column(Integer, primary_key=True, autoincrement=True)
    line_no = Column(String(30), nullable=False)
    plan_month = Column(String(10), nullable=False)
    trial_qty = Column(Integer, default=0)
    trial_time_per = Column(Float, default=0)
    change_times = Column(Integer, default=0)
    change_time_per = Column(Float, default=0)
    maintenance_time = Column(Float, default=0)
    version = Column(String(20), nullable=True)
    version_status = Column(Integer, default=1)
    creator = Column(String(50))
    remark = Column(String(500))
    created_at = Column(DateTime, server_default=func.now())

class TrialLineChangeArchive(Base):
    __tablename__ = "trial_line_change_archive"

    id = Column(Integer, primary_key=True, autoincrement=True)
    line_no = Column(String(30), nullable=False)
    plan_month = Column(String(10), nullable=False)
    trial_qty = Column(Integer, default=0)
    trial_time_per = Column(Float, default=0)
    change_times = Column(Integer, default=0)
    change_time_per = Column(Float, default=0)
    maintenance_time = Column(Float, default=0)
    version = Column(String(20), nullable=False)
    version_status = Column(Integer, default=0)
    creator = Column(String(50))
    remark = Column(String(500))
    created_at = Column(DateTime)
