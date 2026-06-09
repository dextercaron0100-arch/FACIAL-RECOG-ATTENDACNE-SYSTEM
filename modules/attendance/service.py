"""Attendance recording, duplicate prevention, and status calculation."""
import logging
from datetime import date, datetime, timedelta
from typing import Optional, Tuple

from sqlalchemy.orm import Session

from app.config import settings
from models.attendance import AttendanceLog
from models.user import Shift, User

logger = logging.getLogger(__name__)


def _shift_for_user(db: Session, user_id: int) -> Optional[Shift]:
    user = db.query(User).filter(User.id == user_id).first()
    return user.shift if user and user.shift_id else None


def _calculate_status(db: Session, user_id: int, time_in: datetime) -> Tuple[str, int]:
    shift = _shift_for_user(db, user_id)
    if not shift:
        return "present", 0

    shift_start_dt = datetime.strptime(shift.start_time, "%H:%M")
    grace_end_dt = shift_start_dt + timedelta(minutes=shift.grace_period_minutes)

    actual = datetime.combine(date.today(), time_in.time())
    shift_start = datetime.combine(date.today(), shift_start_dt.time())
    grace_end = datetime.combine(date.today(), grace_end_dt.time())

    if actual <= grace_end:
        return "present", 0

    late_minutes = int((actual - shift_start).total_seconds() / 60)
    return "late", late_minutes


def _shift_end_for_timeout(db: Session, user_id: int, time_in: datetime) -> Optional[datetime]:
    shift = _shift_for_user(db, user_id)
    if not shift:
        return None

    shift_start = datetime.strptime(shift.start_time, "%H:%M").time()
    shift_end = datetime.strptime(shift.end_time, "%H:%M").time()
    shift_start_dt = datetime.combine(time_in.date(), shift_start)
    shift_end_dt = datetime.combine(time_in.date(), shift_end)

    if shift_end_dt <= shift_start_dt:
        shift_end_dt += timedelta(days=1)

    if time_in.tzinfo is not None and time_in.utcoffset() is not None:
        shift_end_dt = shift_end_dt.replace(tzinfo=time_in.tzinfo)

    return shift_end_dt


def _is_early_out(db: Session, user_id: int, time_in: datetime, time_out: datetime) -> bool:
    shift_end = _shift_end_for_timeout(db, user_id, time_in)
    if not shift_end:
        return False

    if time_out.tzinfo is not None and time_out.utcoffset() is not None:
        shift_end = shift_end.replace(tzinfo=time_out.tzinfo)

    return time_out < shift_end


def _now_for(existing_time: Optional[datetime] = None) -> datetime:
    if existing_time and existing_time.tzinfo is not None and existing_time.utcoffset() is not None:
        return datetime.now(existing_time.tzinfo)
    return datetime.now()


def record_attendance(
    db: Session,
    user_id: int,
    confidence_score: float = None,
    device_id: int = None,
) -> Tuple[Optional[AttendanceLog], str]:
    """
    Time-in / Time-out logic:
    - First scan of the day  → create record (time_in)
    - Second scan (≥60 min after time_in) → update time_out
    - Already has time_out   → reject (fully recorded)
    - Second scan < 60 min   → reject (too soon for timeout)
    """
    now = _now_for()
    today = now.date()

    existing = (
        db.query(AttendanceLog)
        .filter(AttendanceLog.user_id == user_id, AttendanceLog.date == today)
        .first()
    )

    if existing:
        now = _now_for(existing.time_in)
        if existing.time_out is not None:
            return None, "Attendance already completed for today."
        elapsed_min = (now - existing.time_in).total_seconds() / 60
        if elapsed_min < settings.DUPLICATE_SCAN_COOLDOWN_SECONDS / 60:
            return None, "Duplicate scan ignored. Please wait a moment before scanning again."
        existing.time_out = now
        if _is_early_out(db, user_id, existing.time_in, now):
            existing.status = "early_out"
        existing.updated_at = now
        db.commit()
        db.refresh(existing)
        logger.info("Time-out recorded: user=%d status=%s", user_id, existing.status)
        if existing.status == "early_out":
            return existing, "Early time-out recorded."
        return existing, "Time-out recorded successfully."

    status, late_min = _calculate_status(db, user_id, now)
    record = AttendanceLog(
        user_id=user_id,
        date=today,
        time_in=now,
        status=status,
        late_minutes=late_min,
        device_id=device_id,
        confidence_score=confidence_score,
        is_manual=False,
    )
    db.add(record)
    db.commit()
    db.refresh(record)
    logger.info("Time-in recorded: user=%d status=%s", user_id, status)
    return record, f"Time-in recorded — {status.title()}" + (f" ({late_min} min late)" if late_min else ".")


def manual_correction(
    db: Session,
    attendance_id: int,
    time_in: Optional[datetime],
    time_out: Optional[datetime],
    status: str,
    reason: str,
    admin_id: int,
) -> AttendanceLog:
    record = db.query(AttendanceLog).filter(AttendanceLog.id == attendance_id).first()
    if not record:
        raise ValueError("Attendance record not found")
    if time_in:
        record.time_in = time_in
    if time_out:
        record.time_out = time_out
    record.status = status
    record.is_manual = True
    record.manual_reason = reason
    record.corrected_by = admin_id
    record.updated_at = datetime.now()
    db.commit()
    db.refresh(record)
    return record


def get_daily_summary(db: Session, target_date: date, department_id: int = None) -> dict:
    from models.user import User as U

    q = db.query(AttendanceLog).filter(AttendanceLog.date == target_date)
    if department_id:
        q = q.join(U).filter(U.department_id == department_id)
    records = q.all()
    total = len(records)
    present = sum(1 for r in records if r.status in ("present", "late", "early_out"))
    late = sum(1 for r in records if r.status == "late")
    absent = sum(1 for r in records if r.status == "absent")
    return {
        "date": target_date,
        "total": total,
        "present": present,
        "late": late,
        "absent": absent,
        "rate": round(present / total * 100, 1) if total else 0,
    }
