
"""Trích xuất đặc trưng ảnh hoa – phiên bản cải thiện v2.

Pipeline:
1. Tiền xử lý ảnh (CLAHE + denoise)
2. Tách vùng hoa (GrabCut + Otsu multi-method)
3. Trích 10 nhóm đặc trưng bậc thấp
4. Gộp thành vector đặc trưng
"""

from __future__ import annotations

import cv2
import numpy as np
from skimage.feature import graycomatrix, graycoprops, local_binary_pattern

from config import TARGET_SIZE

# LBP multi-scale parameters
LBP_SCALES = [
    (8, 1),    # P=8,  R=1 → 10 uniform bins  (fine texture)
    (16, 2),   # P=16, R=2 → 18 uniform bins  (mid texture)
    (24, 3),   # P=24, R=3 → 26 uniform bins  (coarse texture)
]

# Gabor parameters
GABOR_ORIENTATIONS = 8
GABOR_FREQUENCIES = [0.05, 0.10, 0.20, 0.40]


# ─── Tiền xử lý ────────────────────────────────────────────────────────────────

def preprocess_image(image: np.ndarray, target_size: tuple[int, int] = TARGET_SIZE) -> np.ndarray:
    """Resize, giảm nhiễu nhẹ và cân bằng sáng CLAHE."""
    image = cv2.resize(image, target_size, interpolation=cv2.INTER_AREA)
    # Giảm nhiễu nhẹ bằng bilateral filter (giữ biên)
    image = cv2.bilateralFilter(image, d=5, sigmaColor=50, sigmaSpace=50)
    lab = cv2.cvtColor(image, cv2.COLOR_BGR2LAB)
    l, a, b = cv2.split(lab)
    clahe = cv2.createCLAHE(clipLimit=2.0, tileGridSize=(8, 8))
    l = clahe.apply(l)
    return cv2.cvtColor(cv2.merge([l, a, b]), cv2.COLOR_LAB2BGR)


# ─── Tách vùng hoa (cải thiện) ──────────────────────────────────────────────────

def _otsu_saturation_mask(image: np.ndarray) -> np.ndarray:
    """Tách vùng hoa bằng Otsu trên kênh Saturation."""
    hsv = cv2.cvtColor(image, cv2.COLOR_BGR2HSV)
    _, mask = cv2.threshold(hsv[:, :, 1], 0, 255, cv2.THRESH_BINARY + cv2.THRESH_OTSU)
    return mask


def _color_range_mask(image: np.ndarray) -> np.ndarray:
    """Mask dự phòng khi các phương pháp khác thất bại."""
    hsv = cv2.cvtColor(image, cv2.COLOR_BGR2HSV)
    sat_mask = cv2.threshold(hsv[:, :, 1], 20, 255, cv2.THRESH_BINARY)[1]
    val_mask = cv2.threshold(hsv[:, :, 2], 40, 255, cv2.THRESH_BINARY)[1]
    return cv2.bitwise_and(sat_mask, val_mask)


def _grabcut_mask(image: np.ndarray) -> np.ndarray | None:
    """Thử GrabCut, trả về None nếu thất bại."""
    h, w = image.shape[:2]
    margin_x, margin_y = max(5, w // 10), max(5, h // 10)
    rect = (margin_x, margin_y, max(10, w - 2 * margin_x), max(10, h - 2 * margin_y))

    gc_mask = np.zeros((h, w), np.uint8)
    bgd_model = np.zeros((1, 65), np.float64)
    fgd_model = np.zeros((1, 65), np.float64)

    try:
        cv2.grabCut(image, gc_mask, rect, bgd_model, fgd_model, 5, cv2.GC_INIT_WITH_RECT)
        mask = np.where((gc_mask == cv2.GC_FGD) | (gc_mask == cv2.GC_PR_FGD), 255, 0).astype(np.uint8)
        if np.count_nonzero(mask) < 0.01 * h * w:
            return None
        return mask
    except cv2.error:
        return None


def _refine_mask(mask: np.ndarray) -> np.ndarray:
    """Hậu xử lý mask bằng morphology + giữ contour lớn nhất."""
    kernel = np.ones((5, 5), np.uint8)
    mask = cv2.morphologyEx(mask, cv2.MORPH_OPEN, kernel)
    mask = cv2.morphologyEx(mask, cv2.MORPH_CLOSE, kernel)

    contours, _ = cv2.findContours(mask, cv2.RETR_EXTERNAL, cv2.CHAIN_APPROX_SIMPLE)
    if contours:
        largest = max(contours, key=cv2.contourArea)
        clean = np.zeros_like(mask)
        cv2.drawContours(clean, [largest], -1, 255, thickness=-1)
        return clean
    return mask


def segment_flower(image: np.ndarray) -> dict:
    """Tách vùng hoa bằng multi-method: GrabCut → Otsu → color range."""
    h, w = image.shape[:2]

    # Thử GrabCut trước
    mask = _grabcut_mask(image)

    # Fallback 1: Otsu trên Saturation
    if mask is None or np.count_nonzero(mask) < 0.02 * h * w:
        mask = _otsu_saturation_mask(image)

    # Fallback 2: Color range
    if np.count_nonzero(mask) < 0.02 * h * w:
        mask = _color_range_mask(image)

    # Refine mask
    mask = _refine_mask(mask)

    # Tìm contour để lấy bbox + center
    contours, _ = cv2.findContours(mask, cv2.RETR_EXTERNAL, cv2.CHAIN_APPROX_SIMPLE)
    if contours:
        largest = max(contours, key=cv2.contourArea)
        x, y, bw, bh = cv2.boundingRect(largest)
        m = cv2.moments(largest)
        if m["m00"] > 0:
            cx = m["m10"] / m["m00"]
            cy = m["m01"] / m["m00"]
        else:
            cx, cy = w / 2.0, h / 2.0
    else:
        mask = np.full((h, w), 255, dtype=np.uint8)
        x, y, bw, bh = 0, 0, w, h
        cx, cy = w / 2.0, h / 2.0

    masked_bgr = cv2.bitwise_and(image, image, mask=mask)
    return {
        "mask": mask,
        "masked_bgr": masked_bgr,
        "bbox": (int(x), int(y), int(bw), int(bh)),
        "center": (float(cx), float(cy)),
    }


# ─── Hàm chuẩn hóa ──────────────────────────────────────────────────────────────

def _normalize_vector(vec: np.ndarray) -> np.ndarray:
    vec = np.asarray(vec, dtype=np.float32).flatten()
    norm = np.linalg.norm(vec)
    return vec / norm if norm > 0 else vec


def _normalize_hist(hist: np.ndarray) -> np.ndarray:
    hist = np.asarray(hist, dtype=np.float32).flatten()
    total = hist.sum()
    return hist / total if total > 0 else hist


# ─── 1. Color Histogram HSV (144 chiều) ──────────────────────────────────────────

def extract_color_histogram_hsv(image: np.ndarray, mask: np.ndarray | None = None) -> np.ndarray:
    """Histogram HSV 144 chiều: H=12, S=4, V=3."""
    hsv = cv2.cvtColor(image, cv2.COLOR_BGR2HSV)
    hist = cv2.calcHist([hsv], [0, 1, 2], mask, [12, 4, 3], [0, 180, 0, 256, 0, 256])
    return _normalize_hist(hist)


# ─── 2. Dominant Colors (20 chiều) ───────────────────────────────────────────────

def extract_dominant_colors(image: np.ndarray, mask: np.ndarray | None = None, k: int = 5) -> np.ndarray:
    """5 màu chủ đạo trong HSV + tỉ lệ => 20 chiều."""
    hsv = cv2.cvtColor(image, cv2.COLOR_BGR2HSV)
    pixels = hsv.reshape(-1, 3)
    if mask is not None:
        pixels = pixels[mask.reshape(-1) > 0]
    if len(pixels) == 0:
        return np.zeros(20, dtype=np.float32)

    pixels = np.float32(pixels)
    k = min(k, len(pixels))
    criteria = (cv2.TERM_CRITERIA_EPS + cv2.TERM_CRITERIA_MAX_ITER, 30, 0.2)
    _, labels, centers = cv2.kmeans(pixels, k, None, criteria, 5, cv2.KMEANS_PP_CENTERS)
    counts = np.bincount(labels.flatten(), minlength=k).astype(np.float32)
    ratios = counts / counts.sum()
    order = np.argsort(-ratios)

    feature: list[float] = []
    for idx in order:
        h, s, v = centers[idx]
        feature.extend([float(h / 180.0), float(s / 255.0), float(v / 255.0), float(ratios[idx])])
    while len(feature) < 20:
        feature.extend([0.0, 0.0, 0.0, 0.0])
    return np.array(feature[:20], dtype=np.float32)


# ─── 3. Color Moments (9 chiều) ──────────────────────────────────────────────────

def extract_color_moments(image: np.ndarray, mask: np.ndarray | None = None) -> np.ndarray:
    """Mean, std, skewness trên 3 kênh HSV => 9 chiều."""
    hsv = cv2.cvtColor(image, cv2.COLOR_BGR2HSV).astype(np.float32)
    values: list[float] = []
    for c, denom in zip(range(3), [180.0, 255.0, 255.0]):
        channel = hsv[:, :, c]
        data = channel[mask > 0] if mask is not None else channel.reshape(-1)
        if data.size == 0:
            values.extend([0.0, 0.0, 0.0])
            continue
        mean = float(np.mean(data)) / denom
        std = float(np.std(data)) / denom
        centered = data - np.mean(data)
        skew = float(np.cbrt(np.mean(centered ** 3))) / denom
        values.extend([mean, std, skew])
    return np.array(values, dtype=np.float32)


# ─── 4. Hu Moments (7 chiều) ─────────────────────────────────────────────────────

def extract_hu_moments(mask: np.ndarray) -> np.ndarray:
    """7 Hu moments từ mask vùng hoa."""
    moments = cv2.moments(mask)
    hu = cv2.HuMoments(moments).flatten()
    hu = -np.sign(hu) * np.log10(np.abs(hu) + 1e-10)
    return hu.astype(np.float32)


# ─── 5. Edge Histogram (36 chiều) ────────────────────────────────────────────────

def extract_edge_histogram(image: np.ndarray, mask: np.ndarray | None = None, bins: int = 36) -> np.ndarray:
    """Histogram hướng cạnh 36 chiều trên vùng hoa."""
    gray = cv2.cvtColor(image, cv2.COLOR_BGR2GRAY)
    gx = cv2.Sobel(gray, cv2.CV_32F, 1, 0, ksize=3)
    gy = cv2.Sobel(gray, cv2.CV_32F, 0, 1, ksize=3)
    mag, ang = cv2.cartToPolar(gx, gy, angleInDegrees=True)
    valid = mag > np.mean(mag)
    if mask is not None:
        valid &= mask > 0
    if not np.any(valid):
        return np.zeros(bins, dtype=np.float32)
    hist, _ = np.histogram(ang[valid], bins=bins, range=(0, 360), weights=mag[valid])
    return _normalize_hist(hist)


# ─── 6. LBP Texture – Multi-scale (54 chiều) ─────────────────────────────────────

def extract_lbp_texture(image: np.ndarray, mask: np.ndarray | None = None) -> np.ndarray:
    """Multi-scale LBP: 3 scales (P=8,R=1 + P=16,R=2 + P=24,R=3) = 10+18+26 = 54 chiều."""
    gray = cv2.cvtColor(image, cv2.COLOR_BGR2GRAY)
    all_hists: list[np.ndarray] = []

    for P, R in LBP_SCALES:
        lbp = local_binary_pattern(gray, P=P, R=R, method="uniform")
        n_bins = P + 2  # uniform LBP gives P+2 bins
        data = lbp[mask > 0] if mask is not None else lbp.reshape(-1)
        hist, _ = np.histogram(data, bins=np.arange(0, n_bins + 1), range=(0, n_bins))
        all_hists.append(_normalize_hist(hist))

    return np.concatenate(all_hists).astype(np.float32)


# ─── 7. Spatial / Layout Features (14 chiều) ─────────────────────────────────────

def _estimate_center_region(mask: np.ndarray, center: tuple[float, float], radius_scale: float = 0.22) -> np.ndarray:
    """Ước lượng vùng tâm hoa bằng hình tròn nhỏ quanh tâm."""
    ys, xs = np.where(mask > 0)
    if len(xs) == 0:
        return np.zeros_like(mask)
    min_x, max_x = xs.min(), xs.max()
    min_y, max_y = ys.min(), ys.max()
    radius = max(4, int(min(max_x - min_x, max_y - min_y) * radius_scale))
    center_mask = np.zeros_like(mask)
    cv2.circle(center_mask, (int(center[0]), int(center[1])), radius, 255, thickness=-1)
    return cv2.bitwise_and(center_mask, mask)


def _radial_distances(mask: np.ndarray, center: tuple[float, float], num_dirs: int = 8) -> np.ndarray:
    """Khoảng cách từ tâm tới biên theo nhiều hướng."""
    h, w = mask.shape
    cx, cy = center
    max_radius = np.hypot(w, h)
    distances = []
    for i in range(num_dirs):
        angle = 2.0 * np.pi * i / num_dirs
        distance = 0.0
        for r in np.linspace(0, max_radius, 200):
            x = int(round(cx + r * np.cos(angle)))
            y = int(round(cy + r * np.sin(angle)))
            if x < 0 or x >= w or y < 0 or y >= h or mask[y, x] == 0:
                break
            distance = float(r)
        distances.append(distance / max(max_radius, 1.0))
    return np.array(distances, dtype=np.float32)


def _symmetry_scores(mask: np.ndarray) -> tuple[float, float]:
    """Độ đối xứng ngang và dọc."""
    mask01 = (mask > 0).astype(np.uint8)
    horiz = float(np.mean(mask01 == np.fliplr(mask01)))
    vert = float(np.mean(mask01 == np.flipud(mask01)))
    return horiz, vert


def extract_spatial_layout_features(mask: np.ndarray, center: tuple[float, float]) -> np.ndarray:
    """Spatial/Layout 14 chiều."""
    h, w = mask.shape
    area_ratio = float(np.count_nonzero(mask)) / float(h * w)
    center_mask = _estimate_center_region(mask, center)
    center_area_ratio = float(np.count_nonzero(center_mask)) / max(np.count_nonzero(mask), 1)
    cx, cy = center
    offset_x = (cx - (w / 2.0)) / (w / 2.0)
    offset_y = (cy - (h / 2.0)) / (h / 2.0)
    radial = _radial_distances(mask, center, 8)
    sym_h, sym_v = _symmetry_scores(mask)
    return np.array([area_ratio, center_area_ratio, offset_x, offset_y, *radial.tolist(), sym_h, sym_v], dtype=np.float32)


# ─── 8. Gabor Texture (32 chiều) ─────────────────────────────────────────────────

def extract_gabor_texture(image: np.ndarray, mask: np.ndarray | None = None) -> np.ndarray:
    """Gabor filter bank: 8 hướng × 4 tần số = 32 chiều (mean energy per filter)."""
    gray = cv2.cvtColor(image, cv2.COLOR_BGR2GRAY).astype(np.float32) / 255.0
    features: list[float] = []

    for freq in GABOR_FREQUENCIES:
        for theta_idx in range(GABOR_ORIENTATIONS):
            theta = theta_idx * np.pi / GABOR_ORIENTATIONS
            sigma = 1.0 / (2.0 * np.pi * freq)
            kernel_size = max(3, int(6 * sigma) | 1)  # đảm bảo lẻ
            kernel = cv2.getGaborKernel(
                ksize=(kernel_size, kernel_size),
                sigma=sigma,
                theta=theta,
                lambd=1.0 / freq,
                gamma=0.5,
                psi=0,
                ktype=cv2.CV_32F,
            )
            filtered = cv2.filter2D(gray, cv2.CV_32F, kernel)
            energy = filtered ** 2

            if mask is not None:
                region = energy[mask > 0]
            else:
                region = energy.flatten()

            if region.size > 0:
                features.append(float(np.mean(region)))
            else:
                features.append(0.0)

    return _normalize_vector(np.array(features, dtype=np.float32))


# ─── 9. GLCM Texture (15 chiều) – MỚI ───────────────────────────────────────────

GLCM_DISTANCES = [1, 2, 3]
GLCM_ANGLES = [0, np.pi / 4, np.pi / 2, 3 * np.pi / 4]
GLCM_PROPERTIES = ["contrast", "dissimilarity", "homogeneity", "energy", "correlation"]


def extract_glcm_texture(image: np.ndarray, mask: np.ndarray | None = None) -> np.ndarray:
    """GLCM: 5 thuộc tính × 3 khoảng cách (trung bình 4 hướng) = 15 chiều.

    Mô tả quan hệ không gian giữa các pixel lân cận, bổ sung cho LBP và Gabor.
    """
    gray = cv2.cvtColor(image, cv2.COLOR_BGR2GRAY)

    # Áp dụng mask nếu có: crop vùng hoa để tính GLCM chính xác hơn
    if mask is not None:
        ys, xs = np.where(mask > 0)
        if len(xs) == 0:
            return np.zeros(len(GLCM_DISTANCES) * len(GLCM_PROPERTIES), dtype=np.float32)
        min_x, max_x = xs.min(), xs.max()
        min_y, max_y = ys.min(), ys.max()
        roi = gray[min_y:max_y + 1, min_x:max_x + 1]
        roi_mask = mask[min_y:max_y + 1, min_x:max_x + 1]
        # Đặt nền thành giá trị trung bình để giảm nhiễu GLCM
        mean_val = int(np.mean(roi[roi_mask > 0])) if np.any(roi_mask > 0) else 128
        roi = np.where(roi_mask > 0, roi, mean_val).astype(np.uint8)
    else:
        roi = gray

    # Quantize to 64 levels to reduce GLCM size
    roi_q = (roi // 4).astype(np.uint8)

    try:
        glcm = graycomatrix(
            roi_q, distances=GLCM_DISTANCES, angles=GLCM_ANGLES,
            levels=64, symmetric=True, normed=True,
        )
        features: list[float] = []
        for prop in GLCM_PROPERTIES:
            vals = graycoprops(glcm, prop)  # shape: (n_distances, n_angles)
            for d_idx in range(len(GLCM_DISTANCES)):
                features.append(float(np.mean(vals[d_idx, :])))  # trung bình 4 hướng
        return _normalize_vector(np.array(features, dtype=np.float32))
    except Exception:
        return np.zeros(len(GLCM_DISTANCES) * len(GLCM_PROPERTIES), dtype=np.float32)


# ─── 10. Radial Color Profile (15 chiều) – MỚI ──────────────────────────────────

def extract_radial_color_profile(
    image: np.ndarray, mask: np.ndarray, center: tuple[float, float], n_rings: int = 5
) -> np.ndarray:
    """Phân bố màu HSV từ tâm hoa ra biên theo 5 vòng tròn đồng tâm = 15 chiều.

    Đặc trưng này rất đặc thù cho hoa: giúp phân biệt hoa có tâm khác màu cánh,
    hoa có gradient màu, hoặc hoa đồng nhất.
    """
    h, w = mask.shape
    cx, cy = center
    hsv = cv2.cvtColor(image, cv2.COLOR_BGR2HSV).astype(np.float32)

    # Tính khoảng cách max từ tâm đến biên vùng hoa
    ys, xs = np.where(mask > 0)
    if len(xs) == 0:
        return np.zeros(n_rings * 3, dtype=np.float32)

    dists = np.sqrt((xs - cx) ** 2 + (ys - cy) ** 2)
    max_dist = dists.max()
    if max_dist < 1.0:
        max_dist = 1.0

    # Chia thành n_rings vòng từ tâm ra biên
    features: list[float] = []
    for ring_idx in range(n_rings):
        r_inner = ring_idx / n_rings * max_dist
        r_outer = (ring_idx + 1) / n_rings * max_dist
        ring_mask = (dists >= r_inner) & (dists < r_outer)

        if np.any(ring_mask):
            ring_pixels = hsv[ys[ring_mask], xs[ring_mask]]
            mean_h = float(np.mean(ring_pixels[:, 0])) / 180.0
            mean_s = float(np.mean(ring_pixels[:, 1])) / 255.0
            mean_v = float(np.mean(ring_pixels[:, 2])) / 255.0
            features.extend([mean_h, mean_s, mean_v])
        else:
            features.extend([0.0, 0.0, 0.0])

    return np.array(features, dtype=np.float32)


# ─── Pipeline tổng hợp ──────────────────────────────────────────────────────────

def extract_all_features(image: np.ndarray) -> dict:
    """Chạy toàn bộ pipeline trích đặc trưng (10 nhóm)."""
    preprocessed = preprocess_image(image)
    seg = segment_flower(preprocessed)
    mask = seg["mask"]
    flower = seg["masked_bgr"]
    center = seg["center"]

    features = {
        "color_histogram": extract_color_histogram_hsv(flower, mask),
        "dominant_colors": extract_dominant_colors(flower, mask),
        "color_moments": extract_color_moments(flower, mask),
        "hu_moments": _normalize_vector(extract_hu_moments(mask)),
        "edge_histogram": extract_edge_histogram(flower, mask),
        "lbp_texture": extract_lbp_texture(flower, mask),
        "spatial_layout": _normalize_vector(extract_spatial_layout_features(mask, center)),
        "gabor_texture": extract_gabor_texture(flower, mask),
        "glcm_texture": extract_glcm_texture(flower, mask),
        "radial_color": extract_radial_color_profile(flower, mask, center),
        "preprocessed_bgr": preprocessed,
        "mask": mask,
        "masked_bgr": flower,
        "bbox": seg["bbox"],
        "center": center,
    }
    features["combined"] = np.concatenate([
        features["color_histogram"],
        features["dominant_colors"],
        features["color_moments"],
        features["hu_moments"],
        features["edge_histogram"],
        features["lbp_texture"],
        features["spatial_layout"],
        features["gabor_texture"],
        features["glcm_texture"],
        features["radial_color"],
    ]).astype(np.float32)
    return features


def extract_features_from_file(image_path: str) -> dict:
    """Đọc ảnh từ file rồi trích đặc trưng."""
    image = cv2.imread(image_path)
    if image is None:
        raise ValueError(f"Không thể đọc ảnh: {image_path}")
    return extract_all_features(image)
