from sqlalchemy import Column, Integer, String, DateTime, JSON, ForeignKey, func
from app.core.database import Base

class OperationLog(Base):
    __tablename__ = "operation_logs"

    id = Column(Integer, primary_key=True, autoincrement=True)
    user_id = Column(Integer, ForeignKey("users.id"))
    action = Column(String(50))
    target = Column(String(100))
    detail = Column(JSON)
    ip = Column(String(50))
    created_at = Column(DateTime, server_default=func.now())
