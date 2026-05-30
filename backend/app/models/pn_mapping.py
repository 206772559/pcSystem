from sqlalchemy import Column, Integer, String, DateTime, func
from app.core.database import Base

class PnFinishMapping(Base):
    __tablename__ = "pn_finish_mapping"

    id = Column(Integer, primary_key=True, autoincrement=True)
    customer_pn = Column(String(100), nullable=False, index=True)
    finish_material = Column(String(100), nullable=False)
    customer = Column(String(100))
    model = Column(String(100))
    project = Column(String(100))
    status = Column(Integer, default=1)
    created_at = Column(DateTime, server_default=func.now())

class FinishSubMapping(Base):
    __tablename__ = "finish_sub_mapping"

    id = Column(Integer, primary_key=True, autoincrement=True)
    finish_material = Column(String(100), nullable=False, index=True)
    sub_material = Column(String(100), nullable=False)
    usage_qty = Column(Integer, nullable=False, default=1)
    unit = Column(String(10), default="个")
    status = Column(Integer, default=1)
    created_at = Column(DateTime, server_default=func.now())
