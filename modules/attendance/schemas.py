from datetime import date, datetime
from typing import Optional

from pydantic import BaseModel


class AttendanceCorrection(BaseModel):
    time_in: Optional[datetime] = None
    time_out: Optional[datetime] = None
    status: str
    manual_reason: str


class AttendanceResponse(BaseModel):
    id: int
    user_id: int
    date: date
    time_in: Optional[datetime]
    time_out: Optional[datetime]
    status: str
    late_minutes: int
    confidence_score: Optional[float]
    is_manual: bool
    manual_reason: Optional[str]

    class Config:
        from_attributes = True
