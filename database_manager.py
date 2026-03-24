"""
Module quản lý CSDL siêu dữ liệu ảnh bông hoa sử dụng SQLite.

Cơ sở dữ liệu lưu trữ:
- Thông tin ảnh (tên file, đường dẫn, kích thước, ngày thêm)
- Vector đặc trưng (dạng BLOB nhị phân)
- Từng loại đặc trưng riêng biệt để hỗ trợ tìm kiếm theo từng khía cạnh
"""

import sqlite3
import numpy as np
import os
from datetime import datetime


DB_PATH = os.path.join(os.path.dirname(os.path.abspath(__file__)),
                       'database', 'flower_db.sqlite')


def get_connection():
    """Tạo kết nối đến CSDL SQLite."""
    os.makedirs(os.path.dirname(DB_PATH), exist_ok=True)
    conn = sqlite3.connect(DB_PATH)
    conn.execute("PRAGMA journal_mode=WAL")
    return conn


def init_database():
    """
    Khởi tạo cấu trúc CSDL.
    
    Bảng flowers: Lưu thông tin cơ bản của ảnh
    Bảng features: Lưu vector đặc trưng dạng BLOB
    """
    conn = get_connection()
    cursor = conn.cursor()
    
    cursor.executescript("""
        CREATE TABLE IF NOT EXISTS flowers (
            id INTEGER PRIMARY KEY AUTOINCREMENT,
            filename TEXT NOT NULL UNIQUE,
            filepath TEXT NOT NULL,
            width INTEGER,
            height INTEGER,
            file_size_kb REAL,
            date_added TEXT DEFAULT (datetime('now','localtime')),
            category TEXT DEFAULT 'unknown'
        );
        
        CREATE TABLE IF NOT EXISTS features (
            id INTEGER PRIMARY KEY AUTOINCREMENT,
            flower_id INTEGER NOT NULL UNIQUE,
            color_histogram BLOB,
            dominant_colors BLOB,
            hu_moments BLOB,
            lbp_texture BLOB,
            edge_histogram BLOB,
            color_moments BLOB,
            combined_vector BLOB,
            feature_dim INTEGER,
            FOREIGN KEY (flower_id) REFERENCES flowers(id) ON DELETE CASCADE
        );
        
        CREATE INDEX IF NOT EXISTS idx_flowers_filename ON flowers(filename);
        CREATE INDEX IF NOT EXISTS idx_flowers_category ON flowers(category);
        CREATE INDEX IF NOT EXISTS idx_features_flower_id ON features(flower_id);
    """)
    
    conn.commit()
    conn.close()
    print("[DB] Khởi tạo CSDL thành công tại:", DB_PATH)


def _numpy_to_blob(arr):
    """Chuyển numpy array thành bytes để lưu vào BLOB."""
    return arr.astype(np.float32).tobytes()


def _blob_to_numpy(blob):
    """Chuyển BLOB bytes thành numpy array."""
    if blob is None:
        return None
    return np.frombuffer(blob, dtype=np.float32)


def insert_flower(filename, filepath, width, height, file_size_kb,
                  features_dict, category='unknown'):
    """
    Chèn ảnh hoa mới vào CSDL cùng vector đặc trưng.
    
    Parameters:
        filename: Tên file ảnh
        filepath: Đường dẫn đầy đủ
        width, height: Kích thước ảnh
        file_size_kb: Kích thước file (KB)
        features_dict: Dict chứa các đặc trưng từ feature_extraction
        category: Loại hoa (nếu biết)
    """
    conn = get_connection()
    cursor = conn.cursor()
    
    try:
        cursor.execute("""
            INSERT OR IGNORE INTO flowers (filename, filepath, width, height,
                                           file_size_kb, category)
            VALUES (?, ?, ?, ?, ?, ?)
        """, (filename, filepath, width, height, file_size_kb, category))
        
        flower_id = cursor.lastrowid
        if flower_id == 0:
            # File đã tồn tại, lấy id
            cursor.execute("SELECT id FROM flowers WHERE filename = ?",
                          (filename,))
            flower_id = cursor.fetchone()[0]
            # Cập nhật features
            cursor.execute("DELETE FROM features WHERE flower_id = ?",
                          (flower_id,))
        
        combined = features_dict['combined']
        cursor.execute("""
            INSERT INTO features (flower_id, color_histogram, dominant_colors,
                                  hu_moments, lbp_texture, edge_histogram,
                                  color_moments, combined_vector, feature_dim)
            VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?)
        """, (
            flower_id,
            _numpy_to_blob(features_dict['color_histogram']),
            _numpy_to_blob(features_dict['dominant_colors']),
            _numpy_to_blob(features_dict['hu_moments']),
            _numpy_to_blob(features_dict['lbp_texture']),
            _numpy_to_blob(features_dict['edge_histogram']),
            _numpy_to_blob(features_dict['color_moments']),
            _numpy_to_blob(combined),
            len(combined)
        ))
        
        conn.commit()
        return flower_id
        
    except Exception as e:
        conn.rollback()
        raise e
    finally:
        conn.close()


def get_all_features(feature_type='combined_vector'):
    """
    Lấy toàn bộ vector đặc trưng từ CSDL.
    
    Returns:
        list of (flower_id, filename, filepath, feature_vector)
    """
    conn = get_connection()
    cursor = conn.cursor()
    
    cursor.execute(f"""
        SELECT f.flower_id, fl.filename, fl.filepath, f.{feature_type}
        FROM features f
        JOIN flowers fl ON f.flower_id = fl.id
    """)
    
    results = []
    for row in cursor.fetchall():
        flower_id, filename, filepath, blob = row
        vector = _blob_to_numpy(blob)
        results.append((flower_id, filename, filepath, vector))
    
    conn.close()
    return results


def get_flower_info(flower_id):
    """Lấy thông tin chi tiết của một ảnh hoa."""
    conn = get_connection()
    cursor = conn.cursor()
    cursor.execute("SELECT * FROM flowers WHERE id = ?", (flower_id,))
    row = cursor.fetchone()
    conn.close()
    
    if row:
        return {
            'id': row[0],
            'filename': row[1],
            'filepath': row[2],
            'width': row[3],
            'height': row[4],
            'file_size_kb': row[5],
            'date_added': row[6],
            'category': row[7]
        }
    return None


def get_feature_by_flower_id(flower_id):
    """Lấy toàn bộ đặc trưng của một ảnh theo flower_id."""
    conn = get_connection()
    cursor = conn.cursor()
    cursor.execute("SELECT * FROM features WHERE flower_id = ?", (flower_id,))
    row = cursor.fetchone()
    conn.close()
    
    if row:
        return {
            'flower_id': row[1],
            'color_histogram': _blob_to_numpy(row[2]),
            'dominant_colors': _blob_to_numpy(row[3]),
            'hu_moments': _blob_to_numpy(row[4]),
            'lbp_texture': _blob_to_numpy(row[5]),
            'edge_histogram': _blob_to_numpy(row[6]),
            'color_moments': _blob_to_numpy(row[7]),
            'combined_vector': _blob_to_numpy(row[8]),
            'feature_dim': row[9]
        }
    return None


def get_total_count():
    """Đếm tổng số ảnh trong CSDL."""
    conn = get_connection()
    cursor = conn.cursor()
    cursor.execute("SELECT COUNT(*) FROM flowers")
    count = cursor.fetchone()[0]
    conn.close()
    return count


def search_by_category(category):
    """Tìm ảnh theo loại hoa."""
    conn = get_connection()
    cursor = conn.cursor()
    cursor.execute("SELECT * FROM flowers WHERE category = ?", (category,))
    rows = cursor.fetchall()
    conn.close()
    return rows


def clear_database():
    """Xóa toàn bộ dữ liệu trong CSDL."""
    conn = get_connection()
    cursor = conn.cursor()
    cursor.execute("DELETE FROM features")
    cursor.execute("DELETE FROM flowers")
    conn.commit()
    conn.close()
    print("[DB] Đã xóa toàn bộ dữ liệu.")
