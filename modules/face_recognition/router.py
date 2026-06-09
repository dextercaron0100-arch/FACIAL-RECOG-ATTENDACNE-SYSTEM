import asyncio
import base64
import json
import logging
import time
from typing import Optional

import cv2
import numpy as np
from fastapi import APIRouter, Depends, HTTPException, Request, Form, WebSocket
from fastapi.responses import HTMLResponse, StreamingResponse
from fastapi.templating import Jinja2Templates
from sqlalchemy.orm import Session

from app.database import get_db
from app.security import get_current_admin
from models.admin import Admin
from models.user import User
from modules.attendance.service import record_attendance
from modules.audit_logs.service import log_action
from modules.face_recognition.camera import get_camera
from modules.face_recognition.service import enroll_face_from_frame, invalidate_cache, recognize_from_frame

router = APIRouter()
templates = Jinja2Templates(directory="templates")
logger = logging.getLogger(__name__)


@router.get("/scan", response_class=HTMLResponse)
async def scan_page(
    request: Request,
    db: Session = Depends(get_db),
    current_admin: Admin = Depends(get_current_admin),
):
    return templates.TemplateResponse(
        "face/scan.html", {"request": request, "current_admin": current_admin}
    )


@router.get("/stream/{camera_index}")
async def video_stream(camera_index: int = 0):
    """MJPEG stream endpoint — embed as <img src='/face/stream/0'>."""
    camera = get_camera(camera_index)
    if not camera.is_running:
        try:
            camera.start()
        except RuntimeError as exc:
            raise HTTPException(status_code=503, detail=str(exc))
    return StreamingResponse(
        camera.generate_mjpeg(),
        media_type="multipart/x-mixed-replace; boundary=frame",
    )


@router.post("/enroll/{user_id}")
async def enroll_face(
    user_id: int,
    image_data: str = Form(...),
    db: Session = Depends(get_db),
    current_admin: Admin = Depends(get_current_admin),
):
    """Receive base64 JPEG from browser, enroll face embedding."""
    try:
        raw = base64.b64decode(image_data.split(",")[-1])
        arr = np.frombuffer(raw, np.uint8)
        frame = cv2.imdecode(arr, cv2.IMREAD_COLOR)
    except Exception:
        raise HTTPException(status_code=400, detail="Invalid image data")

    success, message = enroll_face_from_frame(db, user_id, frame)
    if success:
        log_action(db, current_admin.id, "ENROLL_FACE", "user", user_id,
                   f"Face enrolled for user ID {user_id}")
    return {"success": success, "message": message}


@router.websocket("/ws/scan")
async def scan_websocket(websocket: WebSocket, db: Session = Depends(get_db)):
    """
    Real-time face recognition feed.
    Sends JSON: {detected, user_id, confidence, liveness, attendance_recorded, user_name, message}
    """
    await websocket.accept()
    camera = get_camera(0)
    if not camera.is_running:
        try:
            camera.start()
        except RuntimeError as exc:
            await websocket.send_text(json.dumps({"error": str(exc)}))
            await websocket.close()
            return

    cooldown: dict[int, float] = {}  # user_id → last scan timestamp

    try:
        while True:
            frame = camera.get_frame()
            if frame is None:
                await asyncio.sleep(0.1)
                continue

            user_id, confidence, liveness = recognize_from_frame(frame, db)

            result: dict = {
                "detected": user_id is not None,
                "user_id": user_id,
                "confidence": round(confidence, 3),
                "liveness": liveness,
                "attendance_recorded": False,
                "user_name": None,
                "message": None,
            }

            if user_id and liveness and confidence > 0.45:
                now = time.time()
                if now - cooldown.get(user_id, 0) > 30:
                    cooldown[user_id] = now
                    log_record, msg = record_attendance(db, user_id, confidence)
                    if log_record:
                        user = db.query(User).filter(User.id == user_id).first()
                        result["attendance_recorded"] = True
                        result["message"] = msg
                        result["user_name"] = f"{user.first_name} {user.last_name}" if user else "Unknown"

            await websocket.send_text(json.dumps(result))
            await asyncio.sleep(0.5)

    except Exception as exc:
        logger.error("WS scan error: %s", exc)
    finally:
        await websocket.close()


@router.get("/logs", response_class=HTMLResponse)
async def face_logs(
    request: Request,
    db: Session = Depends(get_db),
    current_admin: Admin = Depends(get_current_admin),
):
    from models.attendance import AttendanceLog
    logs = (
        db.query(AttendanceLog)
        .filter(AttendanceLog.confidence_score != None)
        .order_by(AttendanceLog.time_in.desc())
        .limit(100)
        .all()
    )
    return templates.TemplateResponse(
        "face/logs.html",
        {"request": request, "current_admin": current_admin, "logs": logs},
    )


@router.post("/enroll-from-camera/{user_id}")
async def enroll_from_camera(
    user_id: int,
    db: Session = Depends(get_db),
    current_admin: Admin = Depends(get_current_admin),
):
    """Capture the current server camera frame and enroll it as user_id's face."""
    import time as _time

    camera = get_camera(0)
    if not camera.is_running:
        try:
            camera.start()
        except RuntimeError as exc:
            return {"success": False, "message": f"Cannot open camera: {exc}"}

    # Wait up to 2 s for a valid frame
    frame = None
    for _ in range(40):
        frame = camera.get_frame()
        if frame is not None:
            break
        _time.sleep(0.05)

    if frame is None:
        return {"success": False, "message": "No frame received from camera. Is it connected?"}

    success, message = enroll_face_from_frame(db, user_id, frame)
    if success:
        log_action(db, current_admin.id, "ENROLL_FACE", "user", user_id,
                   f"Face enrolled for user ID {user_id} via server camera")
    return {"success": success, "message": message}


@router.post("/cache/refresh")
async def refresh_cache(
    db: Session = Depends(get_db),
    current_admin: Admin = Depends(get_current_admin),
):
    invalidate_cache()
    return {"message": "Face cache invalidated — will reload on next scan."}


@router.post("/camera/stop")
async def camera_stop(current_admin: Admin = Depends(get_current_admin)):
    """Stop the server-side camera so the webcam is free for browser getUserMedia."""
    camera = get_camera(0)
    if camera.is_running:
        camera.stop()
    return {"ok": True, "message": "Camera stopped"}


@router.post("/camera/start")
async def camera_start(current_admin: Admin = Depends(get_current_admin)):
    """Restart the server-side camera after enrollment is done."""
    camera = get_camera(0)
    if not camera.is_running:
        try:
            camera.start()
        except RuntimeError as exc:
            return {"ok": False, "message": str(exc)}
    return {"ok": True, "message": "Camera started"}
