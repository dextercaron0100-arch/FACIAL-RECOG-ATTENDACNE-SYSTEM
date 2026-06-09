from datetime import datetime
from typing import Optional

from pydantic import BaseModel


class DeviceCreate(BaseModel):
    device_name: str
    camera_location: str
    camera_index: int = 0
    ip_address: Optional[str] = None


class DeviceResponse(BaseModel):
    id: int
    device_name: str
    camera_location: str
    ip_address: Optional[str]
    camera_index: int
    status: str
    last_seen_at: Optional[datetime]

    class Config:
        from_attributes = True
