"""
Face matching using cosine similarity.
InsightFace embeddings are L2-normalized → cosine_sim = dot product.
Typical same-person threshold: ≥ 0.35  (buffalo_sc model)
"""
from typing import List, Optional, Tuple

import numpy as np


COSINE_THRESHOLD = 0.35  # tune per model; higher = stricter


def match_face(
    embedding: np.ndarray,
    known_embeddings: List[np.ndarray],
    known_user_ids: List[int],
    threshold: float = COSINE_THRESHOLD,
) -> Tuple[Optional[int], float]:
    """
    Returns (user_id, similarity_score) or (None, best_score).
    similarity_score is in [0, 1] — higher means more confident.
    """
    if not known_embeddings or embedding is None:
        return None, 0.0

    emb_norm = embedding / (np.linalg.norm(embedding) + 1e-8)
    sims = []
    for ke in known_embeddings:
        ke_norm = ke / (np.linalg.norm(ke) + 1e-8)
        sims.append(float(np.dot(emb_norm, ke_norm)))

    idx = int(np.argmax(sims))
    best = sims[idx]

    if best >= threshold:
        return known_user_ids[idx], round(best, 4)
    return None, round(best, 4)


def build_index(face_profiles) -> Tuple[List[np.ndarray], List[int]]:
    """Convert DB FaceProfile rows into parallel embedding/user_id lists."""
    from modules.face_recognition.encoder import from_bytes

    embeddings, user_ids = [], []
    for p in face_profiles:
        if p.is_active and p.face_embedding:
            embeddings.append(from_bytes(p.face_embedding))
            user_ids.append(p.user_id)
    return embeddings, user_ids
