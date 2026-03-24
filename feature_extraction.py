"""
Module trích xuất đặc trưng ảnh bông hoa.

Các đặc trưng được trích xuất:
1. Color Histogram (HSV) - Biểu đồ màu trong không gian HSV
2. Dominant Colors (K-Means) - Màu chủ đạo của bông hoa
3. Hu Moments - Đặc trưng hình dạng bất biến
4. LBP (Local Binary Pattern) - Đặc trưng kết cấu/texture
5. Edge Histogram - Phân bố cạnh (hình dạng cánh hoa)
6. Color Moments - Các moment thống kê màu sắc (mean, std, skewness)
"""

import cv2
import numpy as np
from skimage.feature import local_binary_pattern


# ======================== 1. COLOR HISTOGRAM (HSV) ========================
def extract_color_histogram(image, bins=(8, 12, 3)):
    """
    Trích xuất biểu đồ màu trong không gian HSV.
    
    Lý do chọn HSV:
    - Tách biệt thông tin màu sắc (Hue), độ bão hòa (Saturation) và độ sáng (Value)
    - Bất biến với thay đổi ánh sáng hơn RGB
    - Phù hợp để phân biệt các loại hoa có màu sắc khác nhau
    
    Returns: vector 288 chiều (8*12*3)
    """
    hsv = cv2.cvtColor(image, cv2.COLOR_BGR2HSV)
    hist = cv2.calcHist([hsv], [0, 1, 2], None, bins,
                        [0, 180, 0, 256, 0, 256])
    hist = cv2.normalize(hist, hist).flatten()
    return hist


# ======================== 2. DOMINANT COLORS ========================
def extract_dominant_colors(image, k=5):
    """
    Trích xuất k màu chủ đạo bằng K-Means clustering.
    
    Lý do:
    - Mỗi loài hoa có bảng màu đặc trưng riêng
    - Giảm chiều dữ liệu màu sắc xuống k đại diện
    - Kết hợp tỉ lệ % mỗi màu giúp phân biệt hoa cùng màu nhưng khác tỉ lệ
    
    Returns: vector 20 chiều (5 màu * 3 kênh RGB + 5 tỉ lệ %)
    """
    pixels = image.reshape(-1, 3).astype(np.float32)
    
    # Lấy mẫu ngẫu nhiên để K-Means nhanh hơn
    if len(pixels) > 10000:
        indices = np.random.choice(len(pixels), 10000, replace=False)
        pixels = pixels[indices]
    
    criteria = (cv2.TERM_CRITERIA_EPS + cv2.TERM_CRITERIA_MAX_ITER, 100, 0.2)
    _, labels, centers = cv2.kmeans(pixels, k, None, criteria, 10,
                                     cv2.KMEANS_PP_CENTERS)
    
    # Tính tỉ lệ mỗi cluster
    unique, counts = np.unique(labels, return_counts=True)
    percentages = counts / counts.sum()
    
    # Sắp xếp theo tỉ lệ giảm dần
    order = np.argsort(-percentages)
    centers = centers[order]
    percentages = percentages[order]
    
    # Chuẩn hóa màu về [0,1]
    centers_norm = centers / 255.0
    
    feature = np.concatenate([centers_norm.flatten(), percentages])
    return feature


# ======================== 3. HU MOMENTS ========================
def extract_hu_moments(image):
    """
    Trích xuất 7 Hu Moments - đặc trưng hình dạng bất biến.
    
    Lý do:
    - Bất biến với phép tịnh tiến, xoay, co giãn
    - Mô tả hình dạng tổng thể của bông hoa (tròn, dài, bầu dục...)
    - Phân biệt hoa có số cánh khác nhau
    
    Returns: vector 7 chiều
    """
    gray = cv2.cvtColor(image, cv2.COLOR_BGR2GRAY)
    # Áp dụng threshold để tách hoa khỏi nền
    blurred = cv2.GaussianBlur(gray, (5, 5), 0)
    _, thresh = cv2.threshold(blurred, 0, 255,
                               cv2.THRESH_BINARY + cv2.THRESH_OTSU)
    
    moments = cv2.moments(thresh)
    hu = cv2.HuMoments(moments).flatten()
    
    # Log transform để giảm range giá trị
    hu = -np.sign(hu) * np.log10(np.abs(hu) + 1e-10)
    return hu


# ======================== 4. LBP TEXTURE ========================
def extract_lbp_histogram(image, radius=3, n_points=24, bins=26):
    """
    Trích xuất đặc trưng kết cấu LBP (Local Binary Pattern).
    
    Lý do:
    - Mô tả kết cấu bề mặt cánh hoa (mịn, nhăn, có gân...)
    - Bất biến với thay đổi ánh sáng đơn điệu
    - Phân biệt hoa có cánh mịn (hồng) vs cánh xếp lớp (cúc, mẫu đơn)
    
    Returns: vector 26 chiều
    """
    gray = cv2.cvtColor(image, cv2.COLOR_BGR2GRAY)
    lbp = local_binary_pattern(gray, n_points, radius, method='uniform')
    hist, _ = np.histogram(lbp.ravel(), bins=bins,
                           range=(0, n_points + 2), density=True)
    return hist.astype(np.float32)


# ======================== 5. EDGE HISTOGRAM ========================
def extract_edge_histogram(image, bins=36):
    """
    Trích xuất phân bố hướng cạnh (Edge Orientation Histogram).
    
    Lý do:
    - Mô tả hình dạng cánh hoa qua phân bố hướng cạnh
    - Phân biệt hoa có cánh nhọn vs cánh tròn
    - Bổ trợ cho Hu Moments thông tin chi tiết hơn về cấu trúc
    
    Returns: vector 36 chiều
    """
    gray = cv2.cvtColor(image, cv2.COLOR_BGR2GRAY)
    
    # Tính gradient
    gx = cv2.Sobel(gray, cv2.CV_64F, 1, 0, ksize=3)
    gy = cv2.Sobel(gray, cv2.CV_64F, 0, 1, ksize=3)
    
    magnitude = np.sqrt(gx**2 + gy**2)
    angle = np.arctan2(gy, gx) * 180 / np.pi  # [-180, 180]
    angle = angle % 360  # [0, 360)
    
    # Chỉ lấy pixel có magnitude đủ lớn
    threshold = np.mean(magnitude)
    mask = magnitude > threshold
    
    hist, _ = np.histogram(angle[mask], bins=bins, range=(0, 360),
                           weights=magnitude[mask], density=True)
    return hist.astype(np.float32)


# ======================== 6. COLOR MOMENTS ========================
def extract_color_moments(image):
    """
    Trích xuất Color Moments (mean, std, skewness) cho mỗi kênh HSV.
    
    Lý do:
    - Đặc trưng compact (chỉ 9 giá trị) nhưng hiệu quả
    - Mô tả phân bố tổng quát của màu sắc
    - Bổ trợ color histogram với thông tin thống kê bậc cao
    
    Returns: vector 9 chiều (3 kênh * 3 moments)
    """
    hsv = cv2.cvtColor(image, cv2.COLOR_BGR2HSV).astype(np.float64)
    moments = []
    
    for i in range(3):
        channel = hsv[:, :, i]
        mean = np.mean(channel)
        std = np.std(channel)
        # Skewness (moment bậc 3)
        skewness = np.cbrt(np.mean((channel - mean) ** 3))
        moments.extend([mean / 255.0, std / 255.0, skewness / 255.0])
    
    return np.array(moments, dtype=np.float32)


# ======================== TỔNG HỢP ĐẶC TRƯNG ========================
def extract_all_features(image):
    """
    Trích xuất toàn bộ đặc trưng từ một ảnh bông hoa.
    
    Tổng số chiều: 288 + 20 + 7 + 26 + 36 + 9 = 386 chiều
    
    Returns:
        dict chứa từng loại đặc trưng và vector tổng hợp
    """
    features = {}
    
    features['color_histogram'] = extract_color_histogram(image)
    features['dominant_colors'] = extract_dominant_colors(image)
    features['hu_moments'] = extract_hu_moments(image)
    features['lbp_texture'] = extract_lbp_histogram(image)
    features['edge_histogram'] = extract_edge_histogram(image)
    features['color_moments'] = extract_color_moments(image)
    
    # Vector tổng hợp
    features['combined'] = np.concatenate([
        features['color_histogram'],
        features['dominant_colors'],
        features['hu_moments'],
        features['lbp_texture'],
        features['edge_histogram'],
        features['color_moments']
    ])
    
    return features


def extract_features_from_file(image_path, target_size=(256, 256)):
    """
    Đọc ảnh từ file và trích xuất đặc trưng.
    """
    image = cv2.imread(image_path)
    if image is None:
        raise ValueError(f"Không thể đọc ảnh: {image_path}")
    
    image = cv2.resize(image, target_size)
    return extract_all_features(image)
