"""
Giao diện demo hệ thống tìm kiếm ảnh bông hoa - Streamlit Web App.

Chức năng:
1. Hiển thị thống kê CSDL
2. Upload ảnh truy vấn
3. Tìm kiếm và hiển thị top-5 ảnh tương đồng
4. Hiển thị kết quả trung gian (đặc trưng, scores)
5. So sánh trực quan query vs results
"""

import streamlit as st
import cv2
import numpy as np
import os
import sys
import time
from PIL import Image

# Thêm thư mục gốc vào path
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))

from feature_extraction import extract_all_features
from database_manager import (get_connection, get_total_count,
                               get_flower_info, get_feature_by_flower_id,
                               init_database)
from search_engine import (search_similar, search_similar_weighted,
                           cosine_similarity)


st.set_page_config(
    page_title="Hệ thống tìm kiếm ảnh bông hoa",
    page_icon="🌸",
    layout="wide"
)

st.title("🌸 Hệ thống CSDL Tìm kiếm Ảnh Bông Hoa")
st.markdown("---")


# ======================== SIDEBAR ========================
st.sidebar.header("⚙️ Cấu hình tìm kiếm")

search_method = st.sidebar.selectbox(
    "Phương pháp tìm kiếm:",
    ['weighted', 'cosine', 'euclidean', 'chi_square', 'correlation'],
    index=0,
    help="'weighted' kết hợp nhiều đặc trưng với trọng số tối ưu"
)

top_k = st.sidebar.slider("Số ảnh kết quả (top-K):", 1, 20, 5)

show_intermediate = st.sidebar.checkbox(
    "Hiển thị kết quả trung gian", value=True,
    help="Hiển thị vector đặc trưng và điểm chi tiết"
)

feature_type_display = st.sidebar.selectbox(
    "Đặc trưng hiển thị trung gian:",
    ['color_histogram', 'dominant_colors', 'hu_moments',
     'lbp_texture', 'edge_histogram', 'color_moments'],
    index=0
)

if search_method == 'weighted':
    st.sidebar.markdown("### Trọng số đặc trưng")
    w_color_hist = st.sidebar.slider("Color Histogram", 0.0, 1.0, 0.30, 0.05)
    w_dom_color = st.sidebar.slider("Dominant Colors", 0.0, 1.0, 0.20, 0.05)
    w_hu = st.sidebar.slider("Hu Moments", 0.0, 1.0, 0.10, 0.05)
    w_lbp = st.sidebar.slider("LBP Texture", 0.0, 1.0, 0.15, 0.05)
    w_edge = st.sidebar.slider("Edge Histogram", 0.0, 1.0, 0.10, 0.05)
    w_color_mom = st.sidebar.slider("Color Moments", 0.0, 1.0, 0.15, 0.05)
    
    custom_weights = {
        'color_histogram': w_color_hist,
        'dominant_colors': w_dom_color,
        'hu_moments': w_hu,
        'lbp_texture': w_lbp,
        'edge_histogram': w_edge,
        'color_moments': w_color_mom,
    }

st.sidebar.markdown("---")

# Thông tin CSDL
try:
    total = get_total_count()
    st.sidebar.metric("Tổng ảnh trong CSDL", total)
except Exception:
    st.sidebar.warning("CSDL chưa được khởi tạo. Chạy build_database.py trước.")


# ======================== MAIN AREA ========================

# Tab layout
tab1, tab2, tab3 = st.tabs([
    "🔍 Tìm kiếm ảnh", "📊 Sơ đồ hệ thống", "📋 Thông tin đặc trưng"
])


# ======================== TAB 1: TÌM KIẾM ========================
with tab1:
    st.header("Upload ảnh truy vấn")
    
    uploaded_file = st.file_uploader(
        "Chọn ảnh bông hoa cần tìm kiếm:",
        type=['jpg', 'jpeg', 'png', 'bmp', 'tiff']
    )
    
    if uploaded_file is not None:
        # Đọc ảnh
        file_bytes = np.asarray(bytearray(uploaded_file.read()), dtype=np.uint8)
        query_image = cv2.imdecode(file_bytes, cv2.IMREAD_COLOR)
        query_resized = cv2.resize(query_image, (256, 256))
        
        # Hiển thị ảnh query
        col_query, col_info = st.columns([1, 2])
        with col_query:
            st.subheader("Ảnh truy vấn")
            st.image(cv2.cvtColor(query_resized, cv2.COLOR_BGR2RGB),
                    caption=uploaded_file.name, width=256)
        
        # Trích xuất đặc trưng
        with st.spinner("Đang trích xuất đặc trưng ảnh truy vấn..."):
            start_time = time.time()
            query_features = extract_all_features(query_resized)
            extract_time = time.time() - start_time
        
        with col_info:
            st.subheader("Thông tin trích xuất")
            st.write(f"⏱️ Thời gian trích xuất: **{extract_time:.3f}s**")
            st.write(f"📐 Tổng số chiều đặc trưng: **{len(query_features['combined'])}**")
            
            feat_dims = {
                'Color Histogram': len(query_features['color_histogram']),
                'Dominant Colors': len(query_features['dominant_colors']),
                'Hu Moments': len(query_features['hu_moments']),
                'LBP Texture': len(query_features['lbp_texture']),
                'Edge Histogram': len(query_features['edge_histogram']),
                'Color Moments': len(query_features['color_moments']),
            }
            for name, dim in feat_dims.items():
                st.write(f"  - {name}: **{dim}** chiều")
        
        st.markdown("---")
        
        # Tìm kiếm
        if st.button("🔍 Tìm kiếm ảnh tương đồng", type="primary"):
            with st.spinner("Đang tìm kiếm..."):
                search_start = time.time()
                
                if search_method == 'weighted':
                    results = search_similar_weighted(
                        query_features, top_k=top_k, weights=custom_weights
                    )
                else:
                    results = search_similar(
                        query_features, top_k=top_k, metric=search_method
                    )
                
                search_time = time.time() - search_start
            
            st.success(f"Tìm thấy {len(results)} kết quả trong {search_time:.3f}s")
            
            # Hiển thị kết quả
            st.subheader(f"Top {top_k} ảnh tương đồng nhất")
            
            if results:
                cols = st.columns(min(len(results), 5))
                
                for i, result in enumerate(results):
                    col_idx = i % 5
                    with cols[col_idx]:
                        # Đọc và hiển thị ảnh kết quả
                        filepath = result['filepath']
                        if os.path.exists(filepath):
                            img = cv2.imread(filepath)
                            img_rgb = cv2.cvtColor(img, cv2.COLOR_BGR2RGB)
                            st.image(img_rgb, caption=f"#{i+1}", width=200)
                        else:
                            st.warning(f"File không tồn tại: {filepath}")
                        
                        st.write(f"**#{i+1}** - {result['filename']}")
                        st.write(f"Độ tương đồng: **{result['similarity']:.4f}**")
                        
                        if 'detail_scores' in result and result['detail_scores']:
                            with st.expander("Chi tiết"):
                                for feat_name, score in result['detail_scores'].items():
                                    st.write(f"  {feat_name}: {score:.4f}")
                
                # === KẾT QUẢ TRUNG GIAN ===
                if show_intermediate:
                    st.markdown("---")
                    st.subheader("📊 Kết quả trung gian")
                    
                    # Bảng so sánh
                    st.write("**Bảng điểm tương đồng chi tiết:**")
                    import pandas as pd
                    
                    table_data = []
                    for i, r in enumerate(results):
                        row = {
                            'Hạng': i + 1,
                            'Tên file': r['filename'],
                            'Tổng điểm': f"{r['similarity']:.4f}"
                        }
                        if 'detail_scores' in r:
                            for feat_name, score in r.get('detail_scores', {}).items():
                                row[feat_name] = f"{score:.4f}"
                        table_data.append(row)
                    
                    df = pd.DataFrame(table_data)
                    st.dataframe(df, use_container_width=True)
                    
                    # Hiển thị vector đặc trưng
                    st.write(f"**Vector đặc trưng `{feature_type_display}` của ảnh truy vấn (20 giá trị đầu):**")
                    feat_vec = query_features[feature_type_display]
                    st.code(str(feat_vec[:20].round(4)))
                    
                    # Bar chart so sánh
                    if results and 'detail_scores' in results[0] and results[0]['detail_scores']:
                        st.write("**Biểu đồ so sánh điểm đặc trưng:**")
                        chart_data = {}
                        for r in results[:5]:
                            if 'detail_scores' in r:
                                chart_data[r['filename'][:15]] = r['detail_scores']
                        
                        if chart_data:
                            chart_df = pd.DataFrame(chart_data).T
                            st.bar_chart(chart_df)
            else:
                st.warning("Không tìm thấy kết quả. Hãy đảm bảo CSDL đã được xây dựng.")


# ======================== TAB 2: SƠ ĐỒ HỆ THỐNG ========================
with tab2:
    st.header("Sơ đồ khối hệ thống")
    
    st.markdown("""
    ### Quy trình tổng quát
    
    ```
    ┌─────────────────────────────────────────────────────────────────┐
    │                    HỆ THỐNG TÌM KIẾM ẢNH HOA                  │
    └─────────────────────────────────────────────────────────────────┘
    
    ═══════════════════ GIAI ĐOẠN 1: XÂY DỰNG CSDL ═══════════════════
    
    ┌──────────┐    ┌──────────────┐    ┌──────────────┐    ┌────────┐
    │ Bộ ảnh   │───>│ Tiền xử lý   │───>│ Trích xuất   │───>│ SQLite │
    │ 500+ ảnh │    │ Resize 256x256│   │ Đặc trưng    │    │  CSDL  │
    └──────────┘    └──────────────┘    └──────────────┘    └────────┘
                                              │
                                    ┌─────────┴─────────┐
                                    │  6 loại đặc trưng  │
                                    │  (386 chiều)       │
                                    └───────────────────┘
    
    ═══════════════════ GIAI ĐOẠN 2: TÌM KIẾM ═══════════════════════
    
    ┌──────────┐    ┌──────────────┐    ┌──────────────┐    ┌────────┐
    │ Ảnh mới  │───>│ Trích xuất   │───>│ Tính khoảng  │───>│ Top-5  │
    │ (Query)  │    │ đặc trưng    │    │ cách/độ đo   │    │ kết quả│
    └──────────┘    └──────────────┘    └──────────────┘    └────────┘
                                              │                   │
                                    ┌─────────┴──────┐    ┌──────┴──────┐
                                    │ So sánh với    │    │ Sắp xếp    │
                                    │ toàn bộ DB    │    │ giảm dần    │
                                    └────────────────┘    └─────────────┘
    ```
    
    ### Chi tiết các module
    
    | Module | Chức năng | File |
    |--------|-----------|------|
    | **Feature Extraction** | Trích xuất 6 loại đặc trưng | `feature_extraction.py` |
    | **Database Manager** | Quản lý SQLite CSDL | `database_manager.py` |
    | **Search Engine** | Tính toán similarity & ranking | `search_engine.py` |
    | **Build Database** | Pipeline xây dựng CSDL | `build_database.py` |
    | **Web Demo** | Giao diện Streamlit | `app.py` |
    
    ### Quy trình tìm kiếm chi tiết
    
    1. **Input**: Người dùng upload ảnh bông hoa
    2. **Tiền xử lý**: Resize ảnh về 256×256 pixels
    3. **Trích xuất đặc trưng**: Tính 6 loại đặc trưng → vector 386 chiều
    4. **Truy vấn CSDL**: Load toàn bộ vector đặc trưng từ SQLite
    5. **Tính similarity**: So sánh query vector với mỗi ảnh trong DB
       - Sử dụng Cosine Similarity (hoặc metric khác)
       - Kết hợp weighted score từ 6 loại đặc trưng
    6. **Ranking**: Sắp xếp giảm dần theo điểm tương đồng
    7. **Output**: Trả về top-5 ảnh có điểm cao nhất
    """)


# ======================== TAB 3: THÔNG TIN ĐẶC TRƯNG ========================
with tab3:
    st.header("Bộ thuộc tính nhận diện ảnh bông hoa")
    
    features_info = [
        {
            "name": "Color Histogram (HSV)",
            "dim": 288,
            "description": "Biểu đồ phân bố màu trong không gian HSV (Hue-Saturation-Value)",
            "reason": "Màu sắc là đặc trưng quan trọng nhất của hoa. HSV tách biệt thông tin màu (Hue) khỏi độ sáng (Value), giúp nhận diện bất biến với ánh sáng.",
            "value": "Phân biệt hoa đỏ vs vàng vs tím, mô tả chi tiết phân bố màu sắc bao gồm cả vùng nhụy và cánh."
        },
        {
            "name": "Dominant Colors (K-Means)",
            "dim": 20,
            "description": "5 màu chủ đạo được trích xuất bằng K-Means clustering kèm tỉ lệ %",
            "reason": "Mỗi loài hoa có bảng màu đặc trưng. Ví dụ: hoa hướng dương có vàng + nâu, hoa hồng có đỏ/hồng + xanh lá.",
            "value": "Compact hơn histogram, cho biết CÁC MÀU NÀO có mặt và TỈ LỆ bao nhiêu. Hai loại hoa cùng màu nhưng khác tỉ lệ sẽ có vector khác nhau."
        },
        {
            "name": "Hu Moments",
            "dim": 7,
            "description": "7 moment bất biến của Hu mô tả hình dạng tổng thể",
            "reason": "Bất biến với phép tịnh tiến, xoay, và co giãn. Phù hợp cho ảnh hoa chụp thẳng từ trên xuống.",
            "value": "Phân biệt: hoa tròn (cúc) vs hoa dài (lan) vs hoa bất đối xứng. Mô tả cấu trúc hình học tổng thể của bông hoa."
        },
        {
            "name": "LBP Texture",
            "dim": 26,
            "description": "Local Binary Pattern - đặc trưng kết cấu bề mặt",
            "reason": "Kết cấu cánh hoa là dấu hiệu nhận diện: cánh mịn (hồng), cánh xếp lớp (cúc), cánh có gân (lily).",
            "value": "Bổ trợ màu sắc trong trường hợp hai hoa cùng màu nhưng khác texture. Bất biến với thay đổi ánh sáng đơn điệu."
        },
        {
            "name": "Edge Histogram",
            "dim": 36,
            "description": "Phân bố hướng cạnh (Edge Orientation Histogram)",
            "reason": "Biên cạnh mô tả hình dạng cánh hoa chi tiết hơn Hu Moments.",
            "value": "Phân biệt hoa có cánh nhọn vs tròn, số lượng cánh ít vs nhiều. Thể hiện mẫu hướng phổ biến nhất trong hình ảnh."
        },
        {
            "name": "Color Moments",
            "dim": 9,
            "description": "Mean, Std, Skewness cho 3 kênh H, S, V",
            "reason": "Đặc trưng compac nhất (9 giá trị) nhưng mô tả phân bố tổng quát của màu sắc bậc 1, 2, 3.",
            "value": "Bổ trợ histogram ở mức thống kê tổng quát. Phát hiện ảnh có phân bố màu lệch (skew) hoặc đồng đều."
        },
    ]
    
    for feat in features_info:
        with st.expander(f"**{feat['name']}** ({feat['dim']} chiều)", expanded=False):
            st.write(f"**Mô tả:** {feat['description']}")
            st.write(f"**Lý do chọn:** {feat['reason']}")
            st.write(f"**Giá trị thông tin:** {feat['value']}")
    
    st.markdown("---")
    st.markdown(f"""
    ### Tổng kết
    - **Tổng số chiều đặc trưng**: 288 + 20 + 7 + 26 + 36 + 9 = **386 chiều**
    - **Nhóm Màu sắc**: Color Histogram + Dominant Colors + Color Moments = 317 chiều (82%)
    - **Nhóm Hình dạng**: Hu Moments + Edge Histogram = 43 chiều (11%)
    - **Nhóm Kết cấu**: LBP Texture = 26 chiều (7%)
    
    Tỉ lệ này phản ánh rằng **màu sắc là yếu tố phân biệt quan trọng nhất** 
    giữa các loài hoa, tiếp theo là hình dạng và kết cấu.
    """)
