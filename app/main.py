"""FastAPI application entry point."""
import logging
import os
from datetime import date

from fastapi import Depends, FastAPI, Request
from fastapi.responses import HTMLResponse, RedirectResponse
from fastapi.staticfiles import StaticFiles
from fastapi.templating import Jinja2Templates
from sqlalchemy.orm import Session

from app.config import settings
from app.database import SessionLocal, create_tables, get_db
from app.security import get_current_admin

# Module routers
from modules.attendance.router import router as attendance_router
from modules.audit_logs.router import router as audit_router
from modules.auth.router import router as auth_router
from modules.departments.router import router as departments_router
from modules.devices.router import router as devices_router
from modules.face_recognition.router import router as face_router
from modules.reports.router import router as reports_router
from modules.shifts.router import router as shifts_router
from modules.users.router import router as users_router

# ── Logging setup ────────────────────────────────────────────────────────────
os.makedirs(settings.LOG_DIR, exist_ok=True)
os.makedirs(settings.UPLOAD_DIR, exist_ok=True)

logging.basicConfig(
    level=logging.INFO,
    format="%(asctime)s  %(levelname)-8s  %(name)s — %(message)s",
    handlers=[
        logging.StreamHandler(),
        logging.FileHandler(os.path.join(settings.LOG_DIR, "app.log")),
    ],
)
logger = logging.getLogger(__name__)

# ── App ──────────────────────────────────────────────────────────────────────
app = FastAPI(title=settings.APP_NAME, version="1.0.0", docs_url="/api/docs")

app.mount("/static", StaticFiles(directory="static"), name="static")
app.mount("/uploads", StaticFiles(directory="uploads"), name="uploads")

templates = Jinja2Templates(directory="templates")

app.include_router(auth_router, prefix="/auth", tags=["auth"])
app.include_router(users_router, prefix="/users", tags=["users"])
app.include_router(face_router, prefix="/face", tags=["face"])
app.include_router(attendance_router, prefix="/attendance", tags=["attendance"])
app.include_router(departments_router, prefix="/departments", tags=["departments"])
app.include_router(shifts_router, prefix="/shifts", tags=["shifts"])
app.include_router(devices_router, prefix="/devices", tags=["devices"])
app.include_router(reports_router, prefix="/reports", tags=["reports"])
app.include_router(audit_router, prefix="/audit-logs", tags=["audit"])


# ── Startup ──────────────────────────────────────────────────────────────────
@app.on_event("startup")
async def startup():
    create_tables()
    _seed_default_admin()
    _seed_sample_data()
    logger.info("Application started — visit http://localhost:8000")


def _seed_default_admin():
    from models.admin import Admin
    from modules.auth.schemas import AdminCreate
    from modules.auth.service import create_admin

    db = SessionLocal()
    try:
        if not db.query(Admin).first():
            create_admin(db, AdminCreate(
                username="admin",
                email="admin@faceattend.local",
                password="admin123",
                full_name="System Administrator",
                is_superadmin=True,
            ))
            logger.warning("Default admin created -> username: admin  password: admin123  (change immediately!)")
    finally:
        db.close()


def _seed_sample_data():
    """Create sample departments and shifts if the DB is empty."""
    from models.user import Department, Shift

    db = SessionLocal()
    try:
        if not db.query(Department).first():
            for name in ["IT", "HR", "Finance", "Operations", "Sales"]:
                db.add(Department(name=name))
            db.commit()

        if not db.query(Shift).first():
            db.add(Shift(name="Morning", start_time="08:00", end_time="17:00", grace_period_minutes=15))
            db.add(Shift(name="Afternoon", start_time="14:00", end_time="23:00", grace_period_minutes=15))
            db.add(Shift(name="Night", start_time="22:00", end_time="06:00", grace_period_minutes=15))
            db.commit()
    finally:
        db.close()


# ── Routes ───────────────────────────────────────────────────────────────────
@app.get("/", response_class=HTMLResponse)
async def root():
    return RedirectResponse(url="/dashboard")


@app.get("/dashboard", response_class=HTMLResponse)
async def dashboard(
    request: Request,
    db: Session = Depends(get_db),
    current_admin=Depends(get_current_admin),
):
    import json
    from datetime import timedelta
    from models.attendance import AttendanceLog
    from models.face_profile import FaceProfile
    from models.user import User, Department
    from modules.attendance.service import get_daily_summary
    from modules.face_recognition.camera import get_camera

    today = date.today()
    yesterday = today - timedelta(days=1)

    total_users = db.query(User).filter(User.status == "active").count()
    enrolled = db.query(FaceProfile).filter(FaceProfile.is_active == True).count()
    summary = get_daily_summary(db, today)
    absent_count = max(0, total_users - summary["present"] - summary["late"])

    # Records missing time_out from yesterday = pending corrections
    pending = db.query(AttendanceLog).filter(
        AttendanceLog.date == yesterday,
        AttendanceLog.time_out == None,
        AttendanceLog.time_in != None,
    ).count()

    # Today's full attendance list
    recent = (
        db.query(AttendanceLog)
        .filter(AttendanceLog.date == today)
        .order_by(AttendanceLog.time_in.desc())
        .limit(25)
        .all()
    )
    late_today = [r for r in recent if r.status == "late"]

    # 7-day trend
    weekly_labels, weekly_present, weekly_late, weekly_absent = [], [], [], []
    for i in range(6, -1, -1):
        d = today - timedelta(days=i)
        s = get_daily_summary(db, d)
        weekly_labels.append("Today" if i == 0 else d.strftime("%a"))
        weekly_present.append(s["present"])
        weekly_late.append(s["late"])
        weekly_absent.append(s["absent"])

    # Department breakdown
    departments = db.query(Department).all()
    dept_labels, dept_present_counts, dept_totals = [], [], []
    for dept in departments:
        total_in_dept = db.query(User).filter(
            User.department_id == dept.id, User.status == "active"
        ).count()
        present_in_dept = (
            db.query(AttendanceLog)
            .join(User)
            .filter(User.department_id == dept.id, AttendanceLog.date == today)
            .count()
        )
        dept_labels.append(dept.name)
        dept_totals.append(total_in_dept)
        dept_present_counts.append(present_in_dept)

    # Camera status
    try:
        camera_online = get_camera(0).is_running
    except Exception:
        camera_online = False

    return templates.TemplateResponse(
        "dashboard.html",
        {
            "request": request,
            "current_admin": current_admin,
            "today": today,
            "total_users": total_users,
            "enrolled": enrolled,
            "summary": summary,
            "absent_count": absent_count,
            "pending": pending,
            "recent": recent,
            "late_today": late_today,
            "camera_online": camera_online,
            "weekly_labels": json.dumps(weekly_labels),
            "weekly_present": json.dumps(weekly_present),
            "weekly_late": json.dumps(weekly_late),
            "weekly_absent": json.dumps(weekly_absent),
            "dept_labels": json.dumps(dept_labels),
            "dept_present": json.dumps(dept_present_counts),
            "dept_total": json.dumps(dept_totals),
        },
    )


@app.get("/leave-requests", response_class=HTMLResponse)
async def leave_requests(
    request: Request,
    current_admin=Depends(get_current_admin),
):
    return templates.TemplateResponse(
        "stub.html",
        {"request": request, "current_admin": current_admin,
         "page_title": "Leave Requests", "page_icon": "fa-calendar-xmark"},
    )


@app.get("/settings", response_class=HTMLResponse)
async def settings(
    request: Request,
    current_admin=Depends(get_current_admin),
):
    return templates.TemplateResponse(
        "stub.html",
        {"request": request, "current_admin": current_admin,
         "page_title": "Settings", "page_icon": "fa-gear"},
    )


@app.exception_handler(401)
async def auth_redirect(request: Request, exc):
    return RedirectResponse(url="/auth/login")
