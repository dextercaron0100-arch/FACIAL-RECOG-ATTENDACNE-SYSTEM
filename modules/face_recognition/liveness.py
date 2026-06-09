"""
Basic liveness detection to reject flat photo spoofing.

Approach: Laplacian variance (texture sharpness).  Real faces have higher
frequency texture variation than printed photos held up to a camera.
A threshold of 80 rejects very flat/blurry images; tune per environment.
"""
from typing import Tuple

import cv2
import numpy as np


LAPLACIAN_THRESHOLD = 80.0


def check_liveness(frame: np.ndarray, face_location: Tuple[int, int, int, int]) -> Tuple[bool, float]:
    """
    Returns (is_live, variance_score).
    is_live=True means the face passes the basic liveness check.
    """
    top, right, bottom, left = face_location
    roi = frame[top:bottom, left:right]
    if roi.size == 0:
        return False, 0.0

    gray = cv2.cvtColor(roi, cv2.COLOR_BGR2GRAY)
    variance = float(cv2.Laplacian(gray, cv2.CV_64F).var())
    return variance >= LAPLACIAN_THRESHOLD, round(variance, 2)
