from datetime import date, datetime
from typing import Optional

from fastapi import APIRouter, Depends, HTTPException, Request, Form, Query
from fastapi.responses import HTMLResponse, RedirectResponse
from fastapi.templating import Jinja2Templates
from sqlalchemy.orm import Session, joinedload

from app.database import get_db
from app.security import get_current_admin
from models.admin import Admin
from models.attendance import AttendanceLog
from models.user import Department, User
from modules.attendance.service import get_daily_summary, manual_correction
from modules.audit_logs.service import log_action

router = APIRouter()
templates = Jinja2Templates(directory="templates")


@router.get("/", response_class=HTMLResponse)
async def attendance_list(
    request: Request,
    target_date: Optional[date] = Query(default=None),
    department_id: Optional[int] = Query(default=None),
    status: Optional[str] = Query(default=None),
    search: Optional[str] = Query(default=None),
    db: Session = Depends(get_db),
    current_admin: Admin = Depends(get_current_admin),
):
    if not target_date:
        target_date = date.today()

    q = (
        db.query(AttendanceLog)
        .options(joinedload(AttendanceLog.user).joinedload(User.department))
        .filter(AttendanceLog.date == target_date)
    )
    if department_id:
        q = q.join(User).filter(User.department_id == department_id)
    if status:
        q = q.filter(AttendanceLog.status == status)
    if search:
        q = q.join(User, isouter=True).filter(
            User.first_name.ilike(f"%{search}%")
            | User.last_name.ilike(f"%{search}%")
            | User.employee_id.ilike(f"%{search}%")
        )

    records = q.order_by(AttendanceLog.time_in.desc()).all()
    departments = db.query(Department).all()
    summary = get_daily_summary(db, target_date, department_id)

    return templates.TemplateResponse(
        "attendance/list.html",
        {
            "request": request,
            "records": records,
            "target_date": target_date,
            "departments": departments,
            "summary": summary,
            "selected_department": department_id,
            "selected_status": status,
            "current_admin": current_admin,
        },
    )


@router.post("/{attendance_id}/correct")
async def correct_attendance(
    attendance_id: int,
    time_in: Optional[str] = Form(None),
    time_out: Optional[str] = Form(None),
    status: str = Form(...),
    manual_reason: str = Form(...),
    db: Session = Depends(get_db),
    current_admin: Admin = Depends(get_current_admin),
):
    ti = datetime.fromisoformat(time_in) if time_in else None
    to = datetime.fromisoformat(time_out) if time_out else None
    record = manual_correction(db, attendance_id, ti, to, status, manual_reason, current_admin.id)
    log_action(db, current_admin.id, "MANUAL_CORRECTION", "attendance", attendance_id,
               f"Corrected record #{attendance_id}. Reason: {manual_reason}")
    return RedirectResponse(url=f"/attendance?target_date={record.date}", status_code=302)
