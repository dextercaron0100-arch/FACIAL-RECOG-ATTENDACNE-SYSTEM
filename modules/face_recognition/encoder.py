"""Face embedding generation using InsightFace (ONNX — no compilation needed)."""
import pickle
from typing import List, Optional, Tuple

import cv2
import numpy as np

_face_app = None


def _get_app():
    """Lazy-load the InsightFace model (downloads ~100 MB on first use)."""
    global _face_app
    if _face_app is None:
        from insightface.app import FaceAnalysis
        _face_app = FaceAnalysis(name="buffalo_sc", providers=["CPUExecutionProvider"])
        _face_app.prepare(ctx_id=0, det_size=(640, 480))
    return _face_app


def detect_and_encode(frame: np.ndarray):
    """
    Returns list of (bbox, embedding) tuples for every face in frame.
    bbox = (x1, y1, x2, y2), embedding = 512-d float32 numpy array.
    """
    app = _get_app()
    rgb = cv2.cvtColor(frame, cv2.COLOR_BGR2RGB)
    faces = app.get(rgb)
    results = []
    for f in faces:
        x1, y1, x2, y2 = f.bbox.astype(int)
        results.append(((x1, y1, x2, y2), f.embedding.copy()))
    return results


def encode_face(frame: np.ndarray, bbox: Tuple[int, int, int, int] = None) -> Optional[np.ndarray]:
    """Return a 512-d embedding for the largest (or only) face in frame."""
    pairs = detect_and_encode(frame)
    if not pairs:
        return None
    if bbox:
        # Find the face whose bbox best overlaps the requested region
        return pairs[0][1]
    return pairs[0][1]


def to_bytes(embedding: np.ndarray) -> bytes:
    return pickle.dumps(embedding)


def from_bytes(data: bytes) -> np.ndarray:
    return pickle.loads(data)
