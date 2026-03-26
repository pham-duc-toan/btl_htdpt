
"""Giao diện Streamlit cho hệ tìm kiếm ảnh hoa – phiên bản cải thiện."""

from __future__ import annotations

import os
import tempfile
import time

import cv2
import numpy as np
import pandas as pd
import streamlit as st

from config import DB_PATH
from database_manager import get_category_distribution, get_total_count
from feature_extraction import extract_features_from_file
from search_engine import DEFAULT_WEIGHTS, search_similar, search_similar_weighted

st.set_page_config(page_title="CBIR Hoa", layout="wide")
st.title("🌸 Final Product - Hệ CSDL lưu trữ và tìm kiếm ảnh bông hoa")
st.caption("Pipeline: tiền xử lý → tách vùng hoa → 8 nhóm đặc trưng → truy vấn không gian vector → top-K")


def bgr_to_rgb(img: np.ndarray) -> np.ndarray:
    return cv2.cvtColor(img, cv2.COLOR_BGR2RGB)


FEATURE_LABELS = {
    "color_histogram": "Color Histogram (HSV)",
    "dominant_colors": "Dominant Colors",
    "color_moments": "Color Moments",
    "hu_moments": "Hu Moments",
    "edge_histogram": "Edge Histogram",
    "lbp_texture": "LBP Texture",
    "spatial_layout": "Spatial / Layout",
    "gabor_texture": "Gabor Texture",
    "glcm_texture": "GLCM Texture",
    "radial_color": "Radial Color Profile",
}


def show_group_vectors(features: dict) -> None:
    dims = {}
    for key, label in FEATURE_LABELS.items():
        if key in features:
            dims[label] = len(features[key])
    dims["Combined"] = len(features["combined"])
    st.json(dims)


# ─── Sidebar ──────────────────────────────────────────────────────────────────────

with st.sidebar:
    st.header("⚙️ Cấu hình")
    st.metric("Số ảnh trong DB", get_total_count())
    st.write(f"DB: `{os.path.basename(DB_PATH)}`")
    categories = get_category_distribution()
    if categories:
        with st.expander("📊 Phân bố nhãn"):
            st.json(categories)

    top_k = st.slider("Top-K kết quả", 1, 10, 5)
    mode = st.selectbox("Cách tìm kiếm", ["weighted", "cosine", "euclidean", "chi_square", "correlation"])
    show_intermediate = st.checkbox("Hiện kết quả trung gian", value=True)

    # Slider điều chỉnh trọng số
    st.markdown("---")
    st.subheader("🎚️ Trọng số tìm kiếm")
    use_custom_weights = st.checkbox("Tùy chỉnh trọng số", value=False)

    if use_custom_weights:
        custom_weights = {}
        for key, label in FEATURE_LABELS.items():
            default_val = DEFAULT_WEIGHTS.get(key, 0.1)
            custom_weights[key] = st.slider(
                label, 0.0, 1.0, default_val, 0.01, key=f"w_{key}"
            )
        # Normalize weights to sum to 1
        total_w = sum(custom_weights.values())
        if total_w > 0:
            custom_weights = {k: v / total_w for k, v in custom_weights.items()}
        st.caption(f"Tổng (chuẩn hóa): {sum(custom_weights.values()):.2f}")
    else:
        custom_weights = None
        st.json(DEFAULT_WEIGHTS)


# ─── Main ─────────────────────────────────────────────────────────────────────────

uploaded = st.file_uploader("Chọn ảnh truy vấn", type=["jpg", "jpeg", "png", "bmp", "tiff", "webp"])

if uploaded:
    with tempfile.NamedTemporaryFile(delete=False, suffix=".png") as tmp:
        tmp.write(uploaded.read())
        query_path = tmp.name

    try:
        features = extract_features_from_file(query_path)
        query_bgr = cv2.imread(query_path)
        if query_bgr is None:
            raise ValueError("Không đọc được ảnh truy vấn")

        tab1, tab2, tab3 = st.tabs(["🖼️ Ảnh và tiền xử lý", "🔍 Kết quả tìm kiếm", "📐 Vector đặc trưng"])

        with tab1:
            col1, col2, col3, col4 = st.columns(4)
            col1.image(bgr_to_rgb(query_bgr), caption="Ảnh gốc")
            col2.image(bgr_to_rgb(features["preprocessed_bgr"]), caption="Sau tiền xử lý")
            col3.image(features["mask"], caption="Mask vùng hoa", clamp=True)
            col4.image(bgr_to_rgb(features["masked_bgr"]), caption="Vùng hoa sau tách nền")

        with tab3:
            st.subheader("Số chiều từng nhóm đặc trưng")
            show_group_vectors(features)
            st.write("**20 giá trị đầu của vector combined**")
            st.code(np.array2string(features["combined"][:20], precision=4))

        with tab2:
            if st.button("🔍 Tìm kiếm", type="primary"):
                start = time.time()
                if mode == "weighted":
                    results = search_similar_weighted(
                        features, top_k=top_k,
                        weights=custom_weights,
                    )
                else:
                    results = search_similar(features, top_k=top_k, metric=mode)
                elapsed = time.time() - start
                st.success(f"Tìm thấy {len(results)} kết quả trong {elapsed:.3f}s")

                # ── Hiển thị Top-K ──
                st.subheader(f"Top {top_k} ảnh giống nhất")
                cols = st.columns(min(top_k, 5))
                for idx, result in enumerate(results):
                    with cols[idx % len(cols)]:
                        if os.path.exists(result["filepath"]):
                            img = cv2.imread(result["filepath"])
                            if img is not None:
                                st.image(bgr_to_rgb(img), caption=f"#{idx + 1}")
                        st.write(f"**{result['filename']}**")
                        st.write(f"Similarity: **{result['similarity']:.4f}**")
                        info = result.get("info") or {}
                        st.write(f"Category: `{info.get('category', 'unknown')}`")

                # ── Radar chart so sánh ──
                if results and results[0].get("group_scores"):
                    st.markdown("---")
                    st.subheader("📊 So sánh điểm nhóm đặc trưng (Radar)")

                    group_names = list(results[0]["group_scores"].keys())
                    radar_data = {"Nhóm": group_names}
                    for idx, r in enumerate(results[:5], start=1):
                        radar_data[f"#{idx} {r['filename'][:15]}"] = [
                            round(r["group_scores"].get(g, 0), 4) for g in group_names
                        ]

                    radar_df = pd.DataFrame(radar_data)
                    st.dataframe(radar_df, width="stretch")

                    # Bar chart so sánh trực quan
                    chart_df = pd.DataFrame(
                        {f"#{i+1}": [r["group_scores"].get(g, 0) for g in group_names]
                         for i, r in enumerate(results[:5])}
                    , index=group_names)
                    st.bar_chart(chart_df)

                # ── Bảng kết quả trung gian ──
                if show_intermediate and results:
                    st.markdown("---")
                    st.subheader("📋 Bảng kết quả trung gian")
                    table = []
                    for idx, result in enumerate(results, start=1):
                        row = {"Hạng": idx, "Tên file": result["filename"], "Điểm tổng": round(result["similarity"], 4)}
                        row.update({k: round(v, 4) for k, v in result.get("group_scores", {}).items()})
                        if result.get("detail_scores"):
                            for dk, dv in result["detail_scores"].items():
                                label = FEATURE_LABELS.get(dk, dk)
                                row[label] = round(dv, 4)
                        table.append(row)
                    df = pd.DataFrame(table)
                    st.dataframe(df, use_container_width=True)
                    st.download_button(
                        "📥 Tải kết quả CSV",
                        data=df.to_csv(index=False).encode("utf-8-sig"),
                        file_name="topk_results.csv",
                        mime="text/csv",
                    )
    finally:
        if os.path.exists(query_path):
            os.unlink(query_path)
else:
    st.info("Hãy upload một ảnh hoa để bắt đầu tìm kiếm.")
