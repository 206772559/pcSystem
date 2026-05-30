from sqlalchemy import Column, Integer, String, Boolean, DateTime, func
from app.core.database import Base

class LineBody(Base):
    __tablename__ = "line_bodies"

    id = Column(Integer, primary_key=True, autoincrement=True)
    line_no = Column(String(30), unique=True, nullable=False)
    line_name = Column(String(100), nullable=False)
    is_active = Column(Boolean, default=True)
