from sqlalchemy import Column, Integer, String, Boolean, DateTime, Date, Float, ForeignKey, Text
from sqlalchemy.orm import relationship
from sqlalchemy.sql import func
from app.database import Base


class AttendanceLog(Base):
    __tablename__ = "attendance_logs"

    id = Column(Integer, primary_key=True, index=True)
    user_id = Column(Integer, ForeignKey("users.id"), nullable=False)
    date = Column(Date, nullable=False, index=True)
    time_in = Column(DateTime(timezone=True), nullable=True)
    time_out = Column(DateTime(timezone=True), nullable=True)
    status = Column(String(20), default="present")  # present, late, absent, half_day
    late_minutes = Column(Integer, default=0)
    device_id = Column(Integer, ForeignKey("devices.id"), nullable=True)
    confidence_score = Column(Float, nullable=True)
    is_manual = Column(Boolean, default=False)
    manual_reason = Column(Text, nullable=True)
    corrected_by = Column(Integer, ForeignKey("admins.id"), nullable=True)
    created_at = Column(DateTime(timezone=True), server_default=func.now())
    updated_at = Column(DateTime(timezone=True), onupdate=func.now())

    user = relationship("User", back_populates="attendance_logs")
    device = relationship("Device")
