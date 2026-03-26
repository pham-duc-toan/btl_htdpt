
"""Tối ưu trọng số feature tự động bằng grid search + importance-based initialization.

Strategy:
1. Dùng feature importance scores làm baseline weights
2. Grid search xung quanh baseline với các hệ số nhân
3. Chọn bộ weights có P@5 cao nhất
"""

from __future__ import annotations

import itertools
import json
import os
import sys
from collections import defaultdict

import numpy as np

from database_manager import get_connection, _blob_to_numpy, FEATURE_COLUMNS
from search_engine import (
    GROUP_MAP, FEATURE_METRICS, _choose_similarity, _cache, invalidate_cache,
)


def _load_all_items() -> list[dict]:
    """Load toàn bộ ảnh + features từ DB."""
    conn = get_connection()
    conn.row_factory = __import__("sqlite3").Row
    cur = conn.cursor()
    feature_cols = ", ".join(f"feat.{c}" for c in FEATURE_COLUMNS)
    cur.execute(
        f"""
        SELECT fl.id, fl.filename, fl.filepath, fl.category, {feature_cols}
        FROM flowers fl
        JOIN features feat ON fl.id = feat.flower_id
        ORDER BY fl.id
        """
    )
    rows = []
    for r in cur.fetchall():
        row = dict(r)
        for col in FEATURE_COLUMNS:
            row[col] = _blob_to_numpy(row[col])
        rows.append(row)
    conn.close()
    return rows


def _features_from_row(row: dict) -> dict:
    features = {}
    for col in FEATURE_COLUMNS:
        key = "combined" if col == "combined_vector" else col
        features[key] = row[col] if row[col] is not None else np.zeros(1)
    return features


def _evaluate_weights(weights: dict, items: list[dict], all_features_cache: dict, k: int = 5) -> float:
    """Tính P@K nhanh cho một bộ trọng số."""
    precisions = []

    for item in items:
        query_features = _features_from_row(item)
        scores: dict[int, float] = {}

        for feature_name, weight in weights.items():
            if weight <= 0:
                continue
            query_vector = query_features[feature_name]
            metric = FEATURE_METRICS.get(feature_name, "cosine")
            sim_func = _choose_similarity(metric)

            for fid, db_vector in all_features_cache.get(feature_name, []):
                if db_vector is None or len(db_vector) != len(query_vector):
                    continue
                sim = sim_func(query_vector, db_vector)
                scores[fid] = scores.get(fid, 0.0) + weight * sim

        # Remove self
        scores.pop(item["id"], None)
        # Get top-K
        top_k_ids = sorted(scores.items(), key=lambda x: x[1], reverse=True)[:k]

        # Count correct
        correct = 0
        for fid, _ in top_k_ids:
            for other in items:
                if other["id"] == fid and other["category"] == item["category"]:
                    correct += 1
                    break

        precisions.append(correct / k)

    return sum(precisions) / max(len(precisions), 1)


def _build_feature_cache(items: list[dict]) -> dict:
    """Build cache nhanh cho tất cả features."""
    cache: dict[str, list[tuple[int, np.ndarray]]] = {}
    feature_names = [c for c in FEATURE_COLUMNS if c != "combined_vector"]
    for fname in feature_names:
        cache[fname] = []
        for item in items:
            vec = item.get(fname)
            if vec is not None:
                cache[fname].append((item["id"], vec))
    return cache


def optimize_weights(k: int = 5, samples_per_category: int = 8) -> dict:
    """Tìm bộ trọng số tối ưu qua grid search."""
    all_items = _load_all_items()

    # Lấy mẫu đánh giá (giới hạn để chạy nhanh)
    grouped: dict[str, list[dict]] = defaultdict(list)
    for item in all_items:
        grouped[item["category"]].append(item)

    eval_items = []
    for cat, items in grouped.items():
        eval_items.extend(items[:samples_per_category])

    print(f"Số ảnh đánh giá: {len(eval_items)} ({len(grouped)} categories)")

    # Build feature cache từ TOÀN BỘ items (DB)
    feature_cache = _build_feature_cache(all_items)

    feature_names = [c for c in FEATURE_COLUMNS if c != "combined_vector"]

    # Phase 1: Feature importance scores
    print("\n── Phase 1: Feature Importance Baseline ──")
    importance_scores = {}
    for fname in feature_names:
        single_w = {f: (1.0 if f == fname else 0.0) for f in feature_names}
        p = _evaluate_weights(single_w, eval_items, feature_cache, k)
        importance_scores[fname] = p
        print(f"  {fname:20s}: P@{k} = {p:.4f}")

    # Normalize importance as baseline weights
    total = sum(importance_scores.values())
    baseline = {f: s / total for f, s in importance_scores.items()}
    baseline_p = _evaluate_weights(baseline, eval_items, feature_cache, k)
    print(f"\nBaseline (importance-weighted): P@{k} = {baseline_p:.4f}")

    # Phase 2: Grid search with multipliers around baseline
    print("\n── Phase 2: Grid Search ──")
    # Group features for tractable search
    color_feats = ["color_histogram", "dominant_colors", "color_moments", "radial_color"]
    shape_feats = ["hu_moments", "edge_histogram"]
    texture_feats = ["lbp_texture", "gabor_texture", "glcm_texture"]
    layout_feats = ["spatial_layout"]

    multipliers = [0.5, 0.75, 1.0, 1.25, 1.5, 2.0]
    best_p = baseline_p
    best_weights = baseline.copy()
    combos_tested = 0

    for m_color in multipliers:
        for m_shape in multipliers:
            for m_texture in multipliers:
                for m_layout in multipliers:
                    test_w = {}
                    for f in color_feats:
                        test_w[f] = baseline[f] * m_color
                    for f in shape_feats:
                        test_w[f] = baseline[f] * m_shape
                    for f in texture_feats:
                        test_w[f] = baseline[f] * m_texture
                    for f in layout_feats:
                        test_w[f] = baseline[f] * m_layout

                    # Normalize
                    total_w = sum(test_w.values())
                    test_w = {f: v / total_w for f, v in test_w.items()}

                    p = _evaluate_weights(test_w, eval_items, feature_cache, k)
                    combos_tested += 1

                    if p > best_p:
                        best_p = p
                        best_weights = test_w.copy()
                        print(f"  ✓ New best P@{k} = {p:.4f} (color={m_color}, shape={m_shape}, tex={m_texture}, layout={m_layout})")

    print(f"\nGrid search: {combos_tested} combos tested")
    print(f"Best P@{k}: {best_p:.4f}")

    # Phase 3: Fine-tune individual features
    print("\n── Phase 3: Fine-tune Individual ──")
    fine_multipliers = [0.6, 0.7, 0.8, 0.9, 1.0, 1.1, 1.2, 1.3, 1.4, 1.5]
    improved = True
    while improved:
        improved = False
        for fname in feature_names:
            original_w = best_weights[fname]
            for m in fine_multipliers:
                trial = best_weights.copy()
                trial[fname] = original_w * m
                total_w = sum(trial.values())
                trial = {f: v / total_w for f, v in trial.items()}
                p = _evaluate_weights(trial, eval_items, feature_cache, k)
                if p > best_p + 0.001:
                    best_p = p
                    best_weights = trial
                    improved = True
                    print(f"  ✓ {fname} × {m}: P@{k} = {p:.4f}")

    # Round to clean values
    total_w = sum(best_weights.values())
    best_weights = {f: round(v / total_w, 4) for f, v in best_weights.items()}
    # Fix rounding
    diff = round(1.0 - sum(best_weights.values()), 4)
    max_key = max(best_weights, key=best_weights.get)
    best_weights[max_key] = round(best_weights[max_key] + diff, 4)

    result = {
        "k": k,
        "eval_items": len(eval_items),
        "baseline_precision": round(baseline_p, 4),
        "optimized_precision": round(best_p, 4),
        "improvement": round(best_p - baseline_p, 4),
        "baseline_weights": {f: round(v, 4) for f, v in baseline.items()},
        "optimized_weights": best_weights,
    }

    print(f"\n{'='*60}")
    print(f"KẾT QUẢ TỐI ƯU")
    print(f"{'='*60}")
    print(f"Baseline P@{k}: {baseline_p:.4f}")
    print(f"Optimized P@{k}: {best_p:.4f}")
    print(f"Improvement: +{best_p - baseline_p:.4f}")
    print(f"\nOptimized weights:")
    for f, w in sorted(best_weights.items(), key=lambda x: -x[1]):
        bar = "█" * int(w * 100)
        print(f"  {f:20s}: {w:.4f}  {bar}")

    return result


if __name__ == "__main__":
    result = optimize_weights(k=5, samples_per_category=8)

    out_path = os.path.join(os.path.dirname(__file__), "results", "optimized_weights.json")
    with open(out_path, "w", encoding="utf-8") as f:
        json.dump(result, f, ensure_ascii=False, indent=2)
    print(f"\nKết quả đã lưu: {out_path}")
