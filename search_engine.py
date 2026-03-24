"""
Module tìm kiếm ảnh hoa tương đồng.

Cơ chế tìm kiếm:
1. Trích xuất đặc trưng ảnh truy vấn (query image)
2. Tải toàn bộ vector đặc trưng từ CSDL
3. Tính khoảng cách/độ tương đồng giữa query và mỗi ảnh trong DB
4. Sắp xếp và trả về top-K ảnh giống nhất

Các độ đo tương đồng hỗ trợ:
- Cosine Similarity: Đo góc giữa 2 vector, phù hợp cho histogram
- Euclidean Distance: Khoảng cách L2, trực quan nhất
- Chi-Square Distance: Chuyên dụng cho so sánh histogram
- Correlation: Tương quan Pearson giữa 2 vector
- Weighted Combined: Kết hợp nhiều độ đo với trọng số
"""

import numpy as np
import cv2
from feature_extraction import extract_all_features, extract_features_from_file
from database_manager import get_all_features, get_flower_info, get_feature_by_flower_id


# ======================== CÁC ĐỘ ĐO TƯƠNG ĐỒNG ========================

def cosine_similarity(v1, v2):
    """
    Cosine Similarity = cos(θ) = (A·B) / (||A|| * ||B||)
    Giá trị từ -1 đến 1, càng gần 1 càng giống.
    """
    dot = np.dot(v1, v2)
    norm1 = np.linalg.norm(v1)
    norm2 = np.linalg.norm(v2)
    if norm1 == 0 or norm2 == 0:
        return 0.0
    return dot / (norm1 * norm2)


def euclidean_distance(v1, v2):
    """
    Khoảng cách Euclidean (L2).
    Càng nhỏ càng giống. Chuyển sang similarity = 1/(1+d).
    """
    d = np.linalg.norm(v1 - v2)
    return 1.0 / (1.0 + d)


def chi_square_distance(v1, v2):
    """
    Khoảng cách Chi-Square cho histogram.
    χ² = Σ (a_i - b_i)² / (a_i + b_i)
    Chuyển sang similarity.
    """
    eps = 1e-10
    d = np.sum((v1 - v2) ** 2 / (v1 + v2 + eps))
    return 1.0 / (1.0 + d)


def correlation_similarity(v1, v2):
    """
    Hệ số tương quan Pearson.
    Giá trị từ -1 đến 1.
    """
    if np.std(v1) == 0 or np.std(v2) == 0:
        return 0.0
    return np.corrcoef(v1, v2)[0, 1]


# ======================== TÌM KIẾM TƯƠNG ĐỒNG ========================

def search_similar(query_features, top_k=5, metric='cosine',
                   feature_type='combined_vector'):
    """
    Tìm kiếm top_k ảnh tương đồng nhất với ảnh truy vấn.
    
    Parameters:
        query_features: dict đặc trưng của ảnh truy vấn
        top_k: Số ảnh kết quả trả về
        metric: Độ đo ('cosine', 'euclidean', 'chi_square', 'correlation')
        feature_type: Loại đặc trưng dùng để so sánh
    
    Returns:
        list of (flower_id, filename, filepath, similarity_score, flower_info)
    """
    # Chọn hàm tính độ tương đồng
    metric_funcs = {
        'cosine': cosine_similarity,
        'euclidean': euclidean_distance,
        'chi_square': chi_square_distance,
        'correlation': correlation_similarity
    }
    sim_func = metric_funcs.get(metric, cosine_similarity)
    
    # Map feature_type về key trong query_features dict
    feature_key_map = {
        'combined_vector': 'combined',
        'color_histogram': 'color_histogram',
        'dominant_colors': 'dominant_colors',
        'hu_moments': 'hu_moments',
        'lbp_texture': 'lbp_texture',
        'edge_histogram': 'edge_histogram',
        'color_moments': 'color_moments'
    }
    
    query_key = feature_key_map.get(feature_type, 'combined')
    query_vector = query_features[query_key]
    
    # Lấy toàn bộ features từ DB
    db_features = get_all_features(feature_type)
    
    # Tính similarity cho từng ảnh
    scores = []
    for flower_id, filename, filepath, db_vector in db_features:
        if db_vector is not None and len(db_vector) == len(query_vector):
            sim = sim_func(query_vector, db_vector)
            scores.append((flower_id, filename, filepath, float(sim)))
    
    # Sắp xếp giảm dần theo similarity
    scores.sort(key=lambda x: x[3], reverse=True)
    
    # Lấy top_k kết quả kèm thông tin chi tiết
    results = []
    for flower_id, filename, filepath, sim_score in scores[:top_k]:
        info = get_flower_info(flower_id)
        results.append({
            'flower_id': flower_id,
            'filename': filename,
            'filepath': filepath,
            'similarity': sim_score,
            'info': info
        })
    
    return results


def search_similar_weighted(query_features, top_k=5, weights=None):
    """
    Tìm kiếm kết hợp nhiều loại đặc trưng với trọng số.
    
    Trọng số mặc định phản ánh tầm quan trọng:
    - color_histogram: 0.30 (màu sắc quan trọng nhất với hoa)
    - dominant_colors: 0.20 (bảng màu chủ đạo)
    - hu_moments: 0.10 (hình dạng tổng thể)
    - lbp_texture: 0.15 (kết cấu cánh hoa)
    - edge_histogram: 0.10 (cấu trúc cạnh)
    - color_moments: 0.15 (thống kê phân bố màu)
    """
    if weights is None:
        weights = {
            'color_histogram': 0.30,
            'dominant_colors': 0.20,
            'hu_moments': 0.10,
            'lbp_texture': 0.15,
            'edge_histogram': 0.10,
            'color_moments': 0.15
        }
    
    feature_types = [
        ('color_histogram', 'color_histogram'),
        ('dominant_colors', 'dominant_colors'),
        ('hu_moments', 'hu_moments'),
        ('lbp_texture', 'lbp_texture'),
        ('edge_histogram', 'edge_histogram'),
        ('color_moments', 'color_moments'),
    ]
    
    # Tính similarity riêng cho từng loại đặc trưng
    all_scores = {}  # flower_id -> weighted_sum
    
    for db_col, feat_key in feature_types:
        w = weights.get(feat_key, 0)
        if w <= 0:
            continue
        
        db_features = get_all_features(db_col)
        query_vector = query_features[feat_key]
        
        for flower_id, filename, filepath, db_vector in db_features:
            if db_vector is not None and len(db_vector) == len(query_vector):
                sim = cosine_similarity(query_vector, db_vector)
                if flower_id not in all_scores:
                    all_scores[flower_id] = {
                        'filename': filename,
                        'filepath': filepath,
                        'total_score': 0.0,
                        'detail_scores': {}
                    }
                all_scores[flower_id]['total_score'] += w * sim
                all_scores[flower_id]['detail_scores'][feat_key] = float(sim)
    
    # Sắp xếp
    sorted_results = sorted(all_scores.items(),
                            key=lambda x: x[1]['total_score'], reverse=True)
    
    results = []
    for flower_id, data in sorted_results[:top_k]:
        info = get_flower_info(flower_id)
        results.append({
            'flower_id': flower_id,
            'filename': data['filename'],
            'filepath': data['filepath'],
            'similarity': data['total_score'],
            'detail_scores': data['detail_scores'],
            'info': info
        })
    
    return results


def search_from_image_file(image_path, top_k=5, method='weighted'):
    """
    Interface chính: Tìm kiếm ảnh tương đồng từ file ảnh.
    
    Parameters:
        image_path: Đường dẫn ảnh truy vấn
        top_k: Số kết quả trả về
        method: 'weighted' hoặc 'cosine'/'euclidean'/'chi_square'/'correlation'
    
    Returns:
        query_features, results
    """
    query_features = extract_features_from_file(image_path)
    
    if method == 'weighted':
        results = search_similar_weighted(query_features, top_k=top_k)
    else:
        results = search_similar(query_features, top_k=top_k, metric=method)
    
    return query_features, results
