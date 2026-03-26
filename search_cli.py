
"""CLI tìm kiếm ảnh tương đồng."""

from __future__ import annotations

import argparse
import json

from search_engine import search_from_image_file


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description="Tìm Top-K ảnh hoa tương đồng")
    parser.add_argument("image", help="Đường dẫn ảnh query")
    parser.add_argument("--top-k", type=int, default=5)
    parser.add_argument("--method", default="weighted", choices=["weighted", "cosine", "euclidean", "chi_square", "correlation"])
    args = parser.parse_args()

    _, results = search_from_image_file(args.image, top_k=args.top_k, method=args.method)
    print(json.dumps(results, ensure_ascii=False, indent=2))
