from datetime import datetime
from typing import List

from sqlalchemy.orm import Session

from models.device import Device
from modules.devices.schemas import DeviceCreate


def get_devices(db: Session) -> List[Device]:
    return db.query(Device).order_by(Device.device_name).all()


def create_device(db: Session, data: DeviceCreate) -> Device:
    device = Device(**data.model_dump())
    db.add(device)
    db.commit()
    db.refresh(device)
    return device


def delete_device(db: Session, device_id: int) -> bool:
    device = db.query(Device).filter(Device.id == device_id).first()
    if not device:
        return False
    db.delete(device)
    db.commit()
    return True


def probe_camera(camera_index: int) -> bool:
    """Non-blocking camera open check."""
    import cv2
    cap = cv2.VideoCapture(camera_index)
    ok = cap.isOpened()
    cap.release()
    return ok


def update_status(db: Session, device_id: int, status: str):
    device = db.query(Device).filter(Device.id == device_id).first()
    if device:
        device.status = status
        if status == "online":
            device.last_seen_at = datetime.now()
        device.updated_at = datetime.now()
        db.commit()
