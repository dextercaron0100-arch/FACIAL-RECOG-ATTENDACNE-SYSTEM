from typing import Optional

from fastapi import APIRouter, Depends, Form, Request
from fastapi.responses import HTMLResponse, JSONResponse, RedirectResponse
from fastapi.templating import Jinja2Templates
from sqlalchemy.orm import Session

from app.database import get_db
from app.security import get_current_admin
from models.admin import Admin
from modules.devices.schemas import DeviceCreate
from modules.devices.service import create_device, delete_device, get_devices, probe_camera, update_status

router = APIRouter()
templates = Jinja2Templates(directory="templates")


@router.get("/", response_class=HTMLResponse)
async def devices_page(
    request: Request,
    db: Session = Depends(get_db),
    current_admin: Admin = Depends(get_current_admin),
):
    devices = get_devices(db)
    return templates.TemplateResponse(
        "devices/list.html",
        {"request": request, "devices": devices, "current_admin": current_admin},
    )


@router.post("/new")
async def create_device_post(
    device_name: str = Form(...),
    camera_location: str = Form(...),
    camera_index: int = Form(0),
    ip_address: Optional[str] = Form(None),
    db: Session = Depends(get_db),
    current_admin: Admin = Depends(get_current_admin),
):
    create_device(db, DeviceCreate(
        device_name=device_name,
        camera_location=camera_location,
        camera_index=camera_index,
        ip_address=ip_address or None,
    ))
    return RedirectResponse(url="/devices", status_code=302)


@router.get("/{device_id}/ping")
async def ping(
    device_id: int,
    db: Session = Depends(get_db),
    current_admin: Admin = Depends(get_current_admin),
):
    from models.device import Device
    device = db.query(Device).filter(Device.id == device_id).first()
    if not device:
        return JSONResponse({"ok": False, "message": "Device not found"}, status_code=404)
    online = probe_camera(device.camera_index)
    status = "online" if online else "offline"
    update_status(db, device_id, status)
    return JSONResponse({"ok": True, "status": status, "device_id": device_id})


@router.post("/{device_id}/delete")
async def delete_device_post(
    device_id: int,
    db: Session = Depends(get_db),
    current_admin: Admin = Depends(get_current_admin),
):
    delete_device(db, device_id)
    return RedirectResponse(url="/devices", status_code=302)
