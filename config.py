
"""Cấu hình chung của project."""

from __future__ import annotations

import os

ROOT_DIR = os.path.dirname(os.path.abspath(__file__))
DATABASE_DIR = os.path.join(ROOT_DIR, "database")
DB_PATH = os.path.join(DATABASE_DIR, "flower_db.sqlite")
RESULTS_DIR = os.path.join(ROOT_DIR, "results")

DATASET_DIR = os.path.join(ROOT_DIR, "dataset", "flowers")
LEGACY_DATASET_DIR = os.path.join(ROOT_DIR, "flowers")
QUERY_DIR = os.path.join(ROOT_DIR, "dataset", "query")

TARGET_SIZE = (256, 256)
SUPPORTED_EXTS = (".jpg", ".jpeg", ".png", ".bmp", ".tiff", ".webp")

def ensure_directories() -> None:
    """Tạo thư mục cần thiết nếu chưa có."""
    for path in [DATABASE_DIR, RESULTS_DIR, os.path.join(ROOT_DIR, "dataset"), QUERY_DIR]:
        os.makedirs(path, exist_ok=True)
