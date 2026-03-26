
"""Tìm kiếm ảnh tương đồng trong không gian vector – phiên bản cải thiện.

Cải thiện:
- Feature caching: load toàn bộ vector vào RAM 1 lần
- Hỗ trợ 8 nhóm đặc trưng (thêm Gabor)
- Trọng số chuẩn hóa lại
"""

from __future__ import annotations

import numpy as np

from database_manager import get_all_features, get_flower_info

FEATURE_KEY_MAP = {
    "combined_vector": "combined",
    "color_histogram": "color_histogram",
    "dominant_colors": "dominant_colors",
    "color_moments": "color_moments",
    "hu_moments": "hu_moments",
    "edge_histogram": "edge_histogram",
    "lbp_texture": "lbp_texture",
    "spatial_layout": "spatial_layout",
    "gabor_texture": "gabor_texture",
    "glcm_texture": "glcm_texture",
    "radial_color": "radial_color",
}

DEFAULT_WEIGHTS = {
    "color_histogram": 0.13,
    "dominant_colors": 0.07,
    "color_moments": 0.10,
    "hu_moments": 0.02,
    "edge_histogram": 0.02,
    "lbp_texture": 0.18,
    "spatial_layout": 0.03,
    "gabor_texture": 0.02,
    "glcm_texture": 0.05,
    "radial_color": 0.38,
}

GROUP_MAP = {
    "S_color": ["color_histogram", "dominant_colors", "color_moments", "radial_color"],
    "S_shape": ["hu_moments", "edge_histogram"],
    "S_texture": ["lbp_texture", "gabor_texture", "glcm_texture"],
    "S_layout": ["spatial_layout"],
}

FEATURE_METRICS = {
    "color_histogram": "chi_square",
    "dominant_colors": "euclidean",
    "color_moments": "euclidean",
    "hu_moments": "euclidean",
    "edge_histogram": "chi_square",
    "lbp_texture": "chi_square",
    "spatial_layout": "euclidean",
    "gabor_texture": "cosine",
    "glcm_texture": "euclidean",
    "radial_color": "euclidean",
    "combined_vector": "cosine",
}


# ─── Feature Cache ───────────────────────────────────────────────────────────────

class _FeatureCache:
    """Cache features trong RAM để tăng tốc tìm kiếm."""

    def __init__(self) -> None:
        self._data: dict[str, list[tuple[int, str, str, np.ndarray | None]]] = {}
        self._valid = False

    def invalidate(self) -> None:
        self._data.clear()
        self._valid = False

    def get(self, feature_type: str) -> list[tuple[int, str, str, np.ndarray | None]]:
        if not self._valid or feature_type not in self._data:
            self._data[feature_type] = get_all_features(feature_type)
            self._valid = True
        return self._data[feature_type]

    def warm_up(self) -> None:
        """Load toàn bộ feature types vào RAM."""
        for ft in FEATURE_KEY_MAP:
            if ft != "combined_vector":
                self._data[ft] = get_all_features(ft)
        self._data["combined_vector"] = get_all_features("combined_vector")
        self._valid = True


_cache = _FeatureCache()


def invalidate_cache() -> None:
    """Gọi sau khi rebuild DB."""
    _cache.invalidate()


# ─── Các hàm tính similarity ─────────────────────────────────────────────────────

def cosine_similarity(v1: np.ndarray, v2: np.ndarray) -> float:
    norm = np.linalg.norm(v1) * np.linalg.norm(v2)
    if norm == 0:
        return 0.0
    return float(np.dot(v1, v2) / norm)


def euclidean_similarity(v1: np.ndarray, v2: np.ndarray) -> float:
    return float(1.0 / (1.0 + np.linalg.norm(v1 - v2)))


def chi_square_similarity(v1: np.ndarray, v2: np.ndarray) -> float:
    eps = 1e-10
    d = np.sum((v1 - v2) ** 2 / (v1 + v2 + eps))
    return float(1.0 / (1.0 + d))


def correlation_similarity(v1: np.ndarray, v2: np.ndarray) -> float:
    if np.std(v1) == 0 or np.std(v2) == 0:
        return 0.0
    corr = float(np.corrcoef(v1, v2)[0, 1])
    return (corr + 1.0) / 2.0


def _choose_similarity(metric: str):
    return {
        "cosine": cosine_similarity,
        "euclidean": euclidean_similarity,
        "chi_square": chi_square_similarity,
        "correlation": correlation_similarity,
    }.get(metric, cosine_similarity)


# ─── Tìm kiếm đơn vector ────────────────────────────────────────────────────────

def search_similar(query_features: dict, top_k: int = 5, metric: str = "cosine",
                   feature_type: str = "combined_vector") -> list[dict]:
    """Tìm theo 1 vector đặc trưng duy nhất."""
    query_key = FEATURE_KEY_MAP.get(feature_type, "combined")
    query_vector = query_features[query_key]
    sim_func = _choose_similarity(metric)

    results = []
    for flower_id, filename, filepath, db_vector in _cache.get(feature_type):
        if db_vector is None or len(db_vector) != len(query_vector):
            continue
        sim = sim_func(query_vector, db_vector)
        results.append({
            "flower_id": flower_id,
            "filename": filename,
            "filepath": filepath,
            "similarity": float(sim),
            "detail_scores": {feature_type: float(sim)},
            "group_scores": {},
            "info": get_flower_info(flower_id),
        })
    results.sort(key=lambda x: x["similarity"], reverse=True)
    return results[:top_k]


# ─── Tìm kiếm có trọng số ───────────────────────────────────────────────────────

def search_similar_weighted(query_features: dict, top_k: int = 5,
                            weights: dict | None = None) -> list[dict]:
    """Tìm theo trọng số."""
    weights = weights or DEFAULT_WEIGHTS.copy()
    all_scores: dict[int, dict] = {}

    for feature_name, weight in weights.items():
        if weight <= 0:
            continue
        query_vector = query_features[feature_name]
        metric = FEATURE_METRICS.get(feature_name, "cosine")
        sim_func = _choose_similarity(metric)

        for flower_id, filename, filepath, db_vector in _cache.get(feature_name):
            if db_vector is None or len(db_vector) != len(query_vector):
                continue
            sim = sim_func(query_vector, db_vector)
            data = all_scores.setdefault(
                flower_id,
                {
                    "filename": filename,
                    "filepath": filepath,
                    "similarity": 0.0,
                    "detail_scores": {},
                    "group_scores": {g: 0.0 for g in GROUP_MAP},
                },
            )
            data["similarity"] += weight * sim
            data["detail_scores"][feature_name] = float(sim)

    for flower_id, data in all_scores.items():
        for group_name, feature_names in GROUP_MAP.items():
            group_weight = sum(weights.get(name, 0.0) for name in feature_names)
            if group_weight <= 0:
                data["group_scores"][group_name] = 0.0
                continue
            numerator = sum(weights.get(name, 0.0) * data["detail_scores"].get(name, 0.0) for name in feature_names)
            data["group_scores"][group_name] = float(numerator / group_weight)

    ranked = sorted(all_scores.items(), key=lambda item: item[1]["similarity"], reverse=True)
    results = []
    for flower_id, data in ranked[:top_k]:
        results.append({
            "flower_id": flower_id,
            "filename": data["filename"],
            "filepath": data["filepath"],
            "similarity": float(data["similarity"]),
            "detail_scores": data["detail_scores"],
            "group_scores": data["group_scores"],
            "info": get_flower_info(flower_id),
        })
    return results


# ─── Tìm kiếm từ file ────────────────────────────────────────────────────────────

def search_from_image_file(image_path: str, top_k: int = 5, method: str = "weighted"):
    """Tìm kiếm trực tiếp từ ảnh ngoài."""
    from feature_extraction import extract_features_from_file
    query_features = extract_features_from_file(image_path)
    if method == "weighted":
        return query_features, search_similar_weighted(query_features, top_k=top_k)
    return query_features, search_similar(query_features, top_k=top_k, metric=method)
