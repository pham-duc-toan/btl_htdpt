
"""Đánh giá nhanh Precision@K + phân tích feature importance.

Sử dụng features đã lưu trong DB thay vì re-extract, nên chạy rất nhanh.
"""

from __future__ import annotations

import argparse
import json
import os
from collections import defaultdict

import numpy as np

from database_manager import get_connection, _blob_to_numpy, FEATURE_COLUMNS
from search_engine import (
    DEFAULT_WEIGHTS, GROUP_MAP, FEATURE_METRICS,
    search_similar_weighted, _choose_similarity, _cache,
)


def _load_items_with_features(limit_per_category: int | None = None) -> list[dict]:
    """Load ảnh + features đã có sẵn trong DB."""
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
        # Convert BLOBs to numpy
        for col in FEATURE_COLUMNS:
            row[col] = _blob_to_numpy(row[col])
        rows.append(row)
    conn.close()

    if limit_per_category is None:
        return rows

    grouped: dict[str, list[dict]] = defaultdict(list)
    for row in rows:
        if len(grouped[row["category"]]) < limit_per_category:
            grouped[row["category"]].append(row)
    items: list[dict] = []
    for group in grouped.values():
        items.extend(group)
    return items


def _features_from_db_row(row: dict) -> dict:
    """Chuyển DB row thành dict features giống extract_all_features()."""
    features = {}
    for col in FEATURE_COLUMNS:
        key = col
        if col == "combined_vector":
            key = "combined"
        features[key] = row[col] if row[col] is not None else np.zeros(1)
    return features


def evaluate_precision_at_k(k: int = 5, limit_per_category: int | None = 10) -> dict:
    """Đánh giá Precision@K sử dụng features đã lưu trong DB."""
    items = _load_items_with_features(limit_per_category)
    if not items:
        raise RuntimeError("DB chưa có dữ liệu để đánh giá")

    # Warm up cache
    _cache.warm_up()

    precisions: list[float] = []
    category_precisions: dict[str, list[float]] = defaultdict(list)
    details: list[dict] = []

    for item in items:
        features = _features_from_db_row(item)
        results = search_similar_weighted(features, top_k=k + 1)
        # Loại bỏ chính nó
        results = [r for r in results if r["flower_id"] != item["id"]][:k]
        if not results:
            continue

        correct = sum(1 for r in results if r.get("info", {}).get("category") == item["category"])
        precision = correct / k
        precisions.append(precision)
        category_precisions[item["category"]].append(precision)
        details.append({
            "query": item["filename"],
            "category": item["category"],
            "precision_at_k": round(precision, 4),
            "top_results": [
                {"file": r["filename"], "sim": round(r["similarity"], 4),
                 "cat": r.get("info", {}).get("category", "?"),
                 "correct": r.get("info", {}).get("category") == item["category"]}
                for r in results
            ],
        })

    mean_precision = sum(precisions) / max(len(precisions), 1)

    # Per-category breakdown
    cat_stats = {}
    for cat, precs in sorted(category_precisions.items()):
        cat_stats[cat] = {
            "count": len(precs),
            "mean_precision": round(sum(precs) / len(precs), 4),
        }

    return {
        "k": k,
        "num_queries": len(precisions),
        "mean_precision_at_k": round(mean_precision, 4),
        "per_category": cat_stats,
        "details": details,
    }


def evaluate_feature_importance(k: int = 5, limit_per_category: int | None = 5) -> dict:
    """Đánh giá từng feature riêng lẻ để xem feature nào quan trọng nhất."""
    items = _load_items_with_features(limit_per_category)
    if not items:
        raise RuntimeError("DB chưa có dữ liệu")

    _cache.warm_up()

    feature_names = [f for f in DEFAULT_WEIGHTS.keys()]
    results_by_feature: dict[str, list[float]] = {f: [] for f in feature_names}

    for item in items:
        features = _features_from_db_row(item)

        for feature_name in feature_names:
            # Search using only this one feature
            single_weights = {f: (1.0 if f == feature_name else 0.0) for f in feature_names}
            results = search_similar_weighted(features, top_k=k + 1, weights=single_weights)
            results = [r for r in results if r["flower_id"] != item["id"]][:k]
            if not results:
                continue
            correct = sum(1 for r in results if r.get("info", {}).get("category") == item["category"])
            results_by_feature[feature_name].append(correct / k)

    # Tính Precision@K trung bình cho từng feature
    feature_scores = {}
    for feature_name, precs in results_by_feature.items():
        mean_p = sum(precs) / max(len(precs), 1)
        feature_scores[feature_name] = round(mean_p, 4)

    # Sắp xếp giảm dần
    ranked = sorted(feature_scores.items(), key=lambda x: x[1], reverse=True)

    return {
        "k": k,
        "num_queries": len(items),
        "feature_importance_precision": dict(ranked),
    }


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description="Đánh giá Precision@K + Feature Importance")
    parser.add_argument("--k", type=int, default=5)
    parser.add_argument("--limit-per-category", type=int, default=10)
    parser.add_argument("--feature-importance", action="store_true", help="Đánh giá feature importance")
    args = parser.parse_args()

    print("=" * 60)
    print(f"ĐÁNH GIÁ PRECISION@{args.k}")
    print("=" * 60)
    report = evaluate_precision_at_k(k=args.k, limit_per_category=args.limit_per_category)

    # In tổng quan
    print(f"\nSố truy vấn: {report['num_queries']}")
    print(f"Mean Precision@{args.k}: {report['mean_precision_at_k']}")

    print(f"\n--- Per-category ---")
    for cat, stats in report["per_category"].items():
        print(f"  {cat}: P@{args.k} = {stats['mean_precision']:.4f} (n={stats['count']})")

    # Lưu report
    with open(os.path.join(os.path.dirname(__file__), "results", "evaluation_report.json"), "w", encoding="utf-8") as f:
        json.dump(report, f, ensure_ascii=False, indent=2)
    print(f"\nChi tiết đã lưu vào results/evaluation_report.json")

    if args.feature_importance:
        print(f"\n{'=' * 60}")
        print("ĐÁNH GIÁ FEATURE IMPORTANCE")
        print(f"{'=' * 60}")
        fi_report = evaluate_feature_importance(k=args.k, limit_per_category=5)
        print(f"\nSố truy vấn: {fi_report['num_queries']}")
        print(f"\nP@{args.k} nếu chỉ dùng 1 feature:")
        for fname, score in fi_report["feature_importance_precision"].items():
            bar = "█" * int(score * 40)
            print(f"  {fname:20s} : {score:.4f}  {bar}")

        with open(os.path.join(os.path.dirname(__file__), "results", "feature_importance.json"), "w", encoding="utf-8") as f:
            json.dump(fi_report, f, ensure_ascii=False, indent=2)
        print(f"\nChi tiết đã lưu vào results/feature_importance.json")
