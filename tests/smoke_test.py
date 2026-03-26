"""Kiểm tra nhanh các thành phần chính của project."""

from __future__ import annotations

import glob
import os
import sys
from pathlib import Path

sys.path.append(str(Path(__file__).resolve().parents[1]))

from build_database import resolve_dataset_dir
from database_manager import get_total_count, init_database
from feature_extraction import extract_features_from_file
from search_engine import search_similar_weighted


def main() -> None:
    init_database()
    dataset_dir = resolve_dataset_dir()
    files = sorted(glob.glob(os.path.join(dataset_dir, "*.jpg")))
    if not files:
        raise RuntimeError("Không có ảnh mẫu để test")
    features = extract_features_from_file(files[0])
    assert len(features["combined"]) == 256, "Vector combined phải có 256 chiều"
    print("[OK] Combined vector = 256 chiều")
    print(f"[INFO] Số ảnh hiện có trong DB: {get_total_count()}")
    if get_total_count() > 0:
        results = search_similar_weighted(features, top_k=3)
        print(f"[OK] Tìm được {len(results)} kết quả")
    else:
        print("[WARN] DB chưa build, bỏ qua bước search")


if __name__ == "__main__":
    main()
