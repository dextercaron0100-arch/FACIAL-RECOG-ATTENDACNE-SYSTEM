"""Face enrollment and recognition using InsightFace."""
import logging
import os
import time
from datetime import datetime
from typing import Dict, List, Optional, Tuple

import cv2
import numpy as np
from sqlalchemy.orm import Session

from app.config import settings
from models.face_profile import FaceProfile
from modules.face_recognition.encoder import detect_and_encode, to_bytes
from modules.face_recognition.liveness import check_liveness
from modules.face_recognition.matcher import build_index, match_face

logger = logging.getLogger(__name__)

# ── In-memory face index ────────────────────────────────────────────────────
_cache: Dict = {"embeddings": [], "user_ids": [], "ts": 0.0}
_CACHE_TTL = 60  # seconds


def _refresh(db: Session):
    profiles = db.query(FaceProfile).filter(FaceProfile.is_active == True).all()
    embs, ids = build_index(profiles)
    _cache.update({"embeddings": embs, "user_ids": ids, "ts": time.time()})
    logger.info("Face cache refreshed: %d profiles", len(embs))


def _get_cache(db: Session) -> Tuple[List[np.ndarray], List[int]]:
    if time.time() - _cache["ts"] > _CACHE_TTL:
        _refresh(db)
    return _cache["embeddings"], _cache["user_ids"]


def invalidate_cache():
    _cache["ts"] = 0.0


# ── Enrollment ──────────────────────────────────────────────────────────────

def enroll_face_from_frame(
    db: Session, user_id: int, frame: np.ndarray
) -> Tuple[bool, str]:
    """Enroll one face captured from camera."""
    pairs = detect_and_encode(frame)

    if not pairs:
        return False, "No face detected. Please look directly at the camera."
    if len(pairs) > 1:
        return False, "Multiple faces detected. Only one person should be in frame."

    bbox, embedding = pairs[0]
    x1, y1, x2, y2 = bbox

    # Persist face crop image
    os.makedirs(settings.UPLOAD_DIR, exist_ok=True)
    ts = datetime.now().strftime("%Y%m%d_%H%M%S")
    img_path = os.path.join(settings.UPLOAD_DIR, f"user_{user_id}_{ts}.jpg")
    cv2.imwrite(img_path, frame[max(0,y1):y2, max(0,x1):x2])

    # Deactivate existing active profile
    db.query(FaceProfile).filter(
        FaceProfile.user_id == user_id, FaceProfile.is_active == True
    ).update({"is_active": False})

    profile = FaceProfile(
        user_id=user_id,
        face_embedding=to_bytes(embedding),
        face_image_path=img_path,
        is_active=True,
    )
    db.add(profile)
    db.commit()
    invalidate_cache()
    logger.info("Face enrolled for user %d → %s", user_id, img_path)
    return True, "Face enrolled successfully."


# ── Recognition ─────────────────────────────────────────────────────────────

def recognize_from_frame(
    frame: np.ndarray, db: Session
) -> Tuple[Optional[int], float, bool]:
    """
    Returns (user_id | None, confidence, liveness_passed).
    Confidence is cosine similarity in [0, 1].
    """
    pairs = detect_and_encode(frame)
    if not pairs:
        return None, 0.0, False

    bbox, embedding = pairs[0]  # use primary (largest) face
    x1, y1, x2, y2 = bbox

    # Liveness check uses (top, right, bottom, left) — convert bbox format
    live, _ = check_liveness(frame, (y1, x2, y2, x1))

    embs, ids = _get_cache(db)
    user_id, confidence = match_face(embedding, embs, ids)
    return user_id, confidence, live
