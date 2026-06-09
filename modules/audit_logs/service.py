from typing import Optional
from sqlalchemy.orm import Session

from models.audit_log import AuditLog
import logging

logger = logging.getLogger(__name__)


def log_action(
    db: Session,
    admin_id: Optional[int],
    action: str,
    entity_type: str,
    entity_id: Optional[int],
    description: str,
    ip_address: Optional[str] = None,
):
    try:
        entry = AuditLog(
            admin_id=admin_id,
            action=action,
            entity_type=entity_type,
            entity_id=entity_id,
            description=description,
            ip_address=ip_address,
        )
        db.add(entry)
        db.commit()
    except Exception as exc:
        logger.error("Failed to write audit log: %s", exc)


def get_audit_logs(db: Session, admin_id: Optional[int] = None, limit: int = 200):
    q = db.query(AuditLog)
    if admin_id:
        q = q.filter(AuditLog.admin_id == admin_id)
    return q.order_by(AuditLog.created_at.desc()).limit(limit).all()
