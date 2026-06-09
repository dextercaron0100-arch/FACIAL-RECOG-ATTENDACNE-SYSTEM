"""Face detection helpers — wraps InsightFace detection."""
from typing import List, Tuple

import cv2
import numpy as np


def detect_faces(frame: np.ndarray) -> List[Tuple[int, int, int, int]]:
    """
    Returns list of (x1, y1, x2, y2) face bounding boxes.
    Downscales to 50% first for speed.
    """
    from modules.face_recognition.encoder import detect_and_encode

    small = cv2.resize(frame, (0, 0), fx=0.5, fy=0.5)
    pairs = detect_and_encode(small)
    # Scale back to full resolution
    return [(int(x1*2), int(y1*2), int(x2*2), int(y2*2)) for (x1, y1, x2, y2), _ in pairs]


def crop_face(frame: np.ndarray, bbox: Tuple[int, int, int, int], padding: int = 20) -> np.ndarray:
    h, w = frame.shape[:2]
    x1, y1, x2, y2 = bbox
    return frame[
        max(0, y1 - padding): min(h, y2 + padding),
        max(0, x1 - padding): min(w, x2 + padding),
    ]


def draw_boxes(
    frame: np.ndarray,
    bboxes: List[Tuple[int, int, int, int]],
    labels: List[str] = None,
    color: Tuple[int, int, int] = (0, 200, 80),
) -> np.ndarray:
    out = frame.copy()
    for i, (x1, y1, x2, y2) in enumerate(bboxes):
        cv2.rectangle(out, (x1, y1), (x2, y2), color, 2)
        if labels and i < len(labels):
            cv2.rectangle(out, (x1, y2 - 30), (x2, y2), color, cv2.FILLED)
            cv2.putText(out, labels[i], (x1 + 6, y2 - 8),
                        cv2.FONT_HERSHEY_SIMPLEX, 0.65, (255, 255, 255), 1)
    return out
