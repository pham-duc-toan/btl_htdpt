
"""Quản lý SQLite cho ảnh hoa và vector đặc trưng."""

from __future__ import annotations

import sqlite3
from typing import Any

import numpy as np

from config import DB_PATH, ensure_directories

FEATURE_COLUMNS = [
    "color_histogram",
    "dominant_colors",
    "color_moments",
    "hu_moments",
    "edge_histogram",
    "lbp_texture",
    "spatial_layout",
    "gabor_texture",
    "glcm_texture",
    "radial_color",
    "combined_vector",
]


def get_connection() -> sqlite3.Connection:
    ensure_directories()
    conn = sqlite3.connect(DB_PATH)
    conn.execute("PRAGMA journal_mode=WAL")
    return conn


def init_database() -> None:
    conn = get_connection()
    cur = conn.cursor()
    cur.executescript(
        """
        CREATE TABLE IF NOT EXISTS flowers (
            id INTEGER PRIMARY KEY AUTOINCREMENT,
            filename TEXT NOT NULL UNIQUE,
            filepath TEXT NOT NULL,
            width INTEGER,
            height INTEGER,
            file_size_kb REAL,
            category TEXT DEFAULT 'unknown',
            flower_area_ratio REAL DEFAULT 0,
            center_x REAL DEFAULT 0,
            center_y REAL DEFAULT 0,
            bbox_x INTEGER DEFAULT 0,
            bbox_y INTEGER DEFAULT 0,
            bbox_w INTEGER DEFAULT 0,
            bbox_h INTEGER DEFAULT 0,
            date_added TEXT DEFAULT (datetime('now','localtime'))
        );

        CREATE TABLE IF NOT EXISTS features (
            flower_id INTEGER PRIMARY KEY,
            color_histogram BLOB,
            dominant_colors BLOB,
            color_moments BLOB,
            hu_moments BLOB,
            edge_histogram BLOB,
            lbp_texture BLOB,
            spatial_layout BLOB,
            gabor_texture BLOB,
            glcm_texture BLOB,
            radial_color BLOB,
            combined_vector BLOB,
            feature_dim INTEGER,
            FOREIGN KEY (flower_id) REFERENCES flowers(id) ON DELETE CASCADE
        );

        CREATE INDEX IF NOT EXISTS idx_flowers_filename ON flowers(filename);
        CREATE INDEX IF NOT EXISTS idx_flowers_category ON flowers(category);
        """
    )
    conn.commit()
    conn.close()


def _numpy_to_blob(arr: np.ndarray | None) -> bytes | None:
    if arr is None:
        return None
    return np.asarray(arr, dtype=np.float32).tobytes()


def _blob_to_numpy(blob: bytes | None) -> np.ndarray | None:
    if blob is None:
        return None
    return np.frombuffer(blob, dtype=np.float32)


def clear_database() -> None:
    conn = get_connection()
    cur = conn.cursor()
    cur.execute("DELETE FROM features")
    cur.execute("DELETE FROM flowers")
    conn.commit()
    conn.close()


def insert_flower(filename: str, filepath: str, width: int, height: int, file_size_kb: float,
                  features_dict: dict[str, Any], category: str = "unknown") -> int:
    """Thêm hoặc cập nhật 1 ảnh vào DB."""
    conn = get_connection()
    cur = conn.cursor()
    bbox = features_dict.get("bbox", (0, 0, 0, 0))
    spatial = features_dict.get("spatial_layout", np.zeros(14, dtype=np.float32))
    flower_area_ratio = float(spatial[0]) if len(spatial) > 0 else 0.0
    cx, cy = features_dict.get("center", (0.0, 0.0))

    try:
        cur.execute(
            """
            INSERT OR IGNORE INTO flowers (
                filename, filepath, width, height, file_size_kb, category,
                flower_area_ratio, center_x, center_y, bbox_x, bbox_y, bbox_w, bbox_h
            ) VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?)
            """,
            (filename, filepath, width, height, file_size_kb, category,
             flower_area_ratio, cx, cy, bbox[0], bbox[1], bbox[2], bbox[3]),
        )
        flower_id = cur.lastrowid
        if flower_id == 0:
            cur.execute("SELECT id FROM flowers WHERE filename = ?", (filename,))
            flower_id = cur.fetchone()[0]
            cur.execute(
                """
                UPDATE flowers
                SET filepath=?, width=?, height=?, file_size_kb=?, category=?, flower_area_ratio=?,
                    center_x=?, center_y=?, bbox_x=?, bbox_y=?, bbox_w=?, bbox_h=?
                WHERE id=?
                """,
                (filepath, width, height, file_size_kb, category, flower_area_ratio,
                 cx, cy, bbox[0], bbox[1], bbox[2], bbox[3], flower_id),
            )
            cur.execute("DELETE FROM features WHERE flower_id = ?", (flower_id,))

        combined = features_dict["combined"]
        cur.execute(
            """
            INSERT INTO features (
                flower_id, color_histogram, dominant_colors, color_moments,
                hu_moments, edge_histogram, lbp_texture, spatial_layout,
                gabor_texture, glcm_texture, radial_color,
                combined_vector, feature_dim
            ) VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?)
            """,
            (
                flower_id,
                _numpy_to_blob(features_dict["color_histogram"]),
                _numpy_to_blob(features_dict["dominant_colors"]),
                _numpy_to_blob(features_dict["color_moments"]),
                _numpy_to_blob(features_dict["hu_moments"]),
                _numpy_to_blob(features_dict["edge_histogram"]),
                _numpy_to_blob(features_dict["lbp_texture"]),
                _numpy_to_blob(features_dict["spatial_layout"]),
                _numpy_to_blob(features_dict["gabor_texture"]),
                _numpy_to_blob(features_dict["glcm_texture"]),
                _numpy_to_blob(features_dict["radial_color"]),
                _numpy_to_blob(combined),
                int(len(combined)),
            ),
        )
        conn.commit()
        return int(flower_id)
    except Exception:
        conn.rollback()
        raise
    finally:
        conn.close()


def get_all_features(feature_type: str = "combined_vector") -> list[tuple[int, str, str, np.ndarray | None]]:
    if feature_type not in FEATURE_COLUMNS:
        raise ValueError(f"feature_type không hợp lệ: {feature_type}")
    conn = get_connection()
    cur = conn.cursor()
    cur.execute(
        f"""
        SELECT f.flower_id, fl.filename, fl.filepath, f.{feature_type}
        FROM features f
        JOIN flowers fl ON f.flower_id = fl.id
        """
    )
    rows = [(fid, fn, fp, _blob_to_numpy(blob)) for fid, fn, fp, blob in cur.fetchall()]
    conn.close()
    return rows


def get_flower_info(flower_id: int) -> dict | None:
    conn = get_connection()
    conn.row_factory = sqlite3.Row
    cur = conn.cursor()
    cur.execute("SELECT * FROM flowers WHERE id = ?", (flower_id,))
    row = cur.fetchone()
    conn.close()
    return dict(row) if row else None


def get_total_count() -> int:
    conn = get_connection()
    cur = conn.cursor()
    cur.execute("SELECT COUNT(*) FROM flowers")
    count = int(cur.fetchone()[0])
    conn.close()
    return count


def get_category_distribution() -> dict[str, int]:
    conn = get_connection()
    cur = conn.cursor()
    cur.execute("SELECT category, COUNT(*) FROM flowers GROUP BY category ORDER BY COUNT(*) DESC")
    rows = cur.fetchall()
    conn.close()
    return {str(category): int(count) for category, count in rows}
