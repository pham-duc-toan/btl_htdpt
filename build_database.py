
"""Script build database cho hệ truy hồi ảnh hoa."""

from __future__ import annotations

import argparse
import glob
import json
import os
import time

import cv2
from tqdm import tqdm

from config import DATASET_DIR, LEGACY_DATASET_DIR, RESULTS_DIR, SUPPORTED_EXTS, ensure_directories
from database_manager import clear_database, get_total_count, init_database, insert_flower
from feature_extraction import extract_all_features


def resolve_dataset_dir(custom_dir: str | None = None) -> str:
    if custom_dir:
        return custom_dir
    if os.path.isdir(DATASET_DIR) and os.listdir(DATASET_DIR):
        return DATASET_DIR
    return LEGACY_DATASET_DIR


def get_image_files(dataset_dir: str) -> list[str]:
    files: list[str] = []
    for ext in SUPPORTED_EXTS:
        files.extend(glob.glob(os.path.join(dataset_dir, "**", f"*{ext}"), recursive=True))
    return sorted(files)


def extract_category_from_path(filepath: str, dataset_dir: str) -> str:
    rel = os.path.relpath(filepath, dataset_dir)
    parts = rel.split(os.sep)
    return parts[0] if len(parts) > 1 else "unknown"


def build_database(dataset_dir: str | None = None, rebuild: bool = False) -> dict:
    ensure_directories()
    dataset_dir = resolve_dataset_dir(dataset_dir)
    image_files = get_image_files(dataset_dir)
    if not image_files:
        raise FileNotFoundError("Không tìm thấy ảnh. Hãy đặt ảnh vào dataset/flowers/ hoặc flowers/")

    init_database()
    if rebuild:
        clear_database()

    success = 0
    errors: list[dict] = []
    start = time.time()

    for filepath in tqdm(image_files, desc="Đang build DB"):
        try:
            image = cv2.imread(filepath)
            if image is None:
                raise ValueError("Không thể đọc ảnh")
            h, w = image.shape[:2]
            features = extract_all_features(image)
            file_size_kb = os.path.getsize(filepath) / 1024.0
            category = extract_category_from_path(filepath, dataset_dir)
            insert_flower(
                filename=os.path.basename(filepath),
                filepath=os.path.abspath(filepath),
                width=w,
                height=h,
                file_size_kb=file_size_kb,
                features_dict=features,
                category=category,
            )
            success += 1
        except Exception as exc:
            errors.append({"filepath": filepath, "error": str(exc)})

    elapsed = time.time() - start
    report = {
        "dataset_dir": os.path.abspath(dataset_dir),
        "total_files": len(image_files),
        "success": success,
        "errors": errors,
        "elapsed_seconds": round(elapsed, 3),
        "db_total": get_total_count(),
    }
    report_path = os.path.join(RESULTS_DIR, "build_report.json")
    with open(report_path, "w", encoding="utf-8") as f:
        json.dump(report, f, ensure_ascii=False, indent=2)
    return report


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description="Build SQLite database từ tập ảnh hoa")
    parser.add_argument("--dir", default=None, help="Thư mục ảnh")
    parser.add_argument("--rebuild", action="store_true", help="Xóa DB cũ rồi build lại")
    args = parser.parse_args()
    report = build_database(dataset_dir=args.dir, rebuild=args.rebuild)
    print(json.dumps(report, ensure_ascii=False, indent=2))
