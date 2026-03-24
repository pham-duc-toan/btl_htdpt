# 🌸 Hệ thống CSDL Lưu trữ và Tìm kiếm Ảnh Bông Hoa

## Mô tả

Hệ thống trích xuất đặc trưng từ ảnh bông hoa, lưu trữ vào CSDL SQLite, và tìm kiếm ảnh tương đồng dựa trên nội dung (Content-Based Image Retrieval - CBIR).

## Cấu trúc thư mục

```
csdldpt/
├── dataset/
│   ├── flowers/          ← Đặt 500+ ảnh hoa vào đây
│   │   ├── rose/         ← (Tùy chọn) Phân loại theo thư mục con
│   │   ├── daisy/
│   │   ├── sunflower/
│   │   └── ...
│   └── query/            ← Ảnh test tìm kiếm
├── database/
│   └── flower_db.sqlite  ← CSDL tự tạo khi build
├── results/              ← Lưu kết quả tìm kiếm
├── feature_extraction.py ← Module trích xuất đặc trưng
├── database_manager.py   ← Module quản lý CSDL SQLite
├── search_engine.py      ← Module tìm kiếm tương đồng
├── build_database.py     ← Script xây dựng CSDL
├── app.py                ← Giao diện web Streamlit
├── requirements.txt
└── README.md
```

## Cài đặt

```bash
pip install -r requirements.txt
```

## Hướng dẫn sử dụng

### Bước 1: Chuẩn bị dữ liệu

Đặt ảnh hoa vào thư mục `dataset/flowers/`. Có thể phân loại theo thư mục con hoặc đặt tất cả ngang hàng.

Yêu cầu ảnh:

- Định dạng: JPG, PNG, BMP, TIFF, WebP
- Nội dung: 1 bông hoa chụp thẳng từ trên xuống
- Số lượng: ≥ 500 ảnh

### Bước 2: Xây dựng CSDL

```bash
python build_database.py
```

Tùy chọn:

```bash
python build_database.py --rebuild       # Xóa DB cũ, build lại
python build_database.py --dir path/to/  # Chỉ định thư mục ảnh khác
```

### Bước 3: Chạy demo

```bash
streamlit run app.py
```

Mở trình duyệt tại `http://localhost:8501`

## Bộ thuộc tính đặc trưng (386 chiều)

| #   | Đặc trưng                 | Chiều | Mô tả                             | Lý do chọn                                                                           |
| --- | ------------------------- | ----- | --------------------------------- | ------------------------------------------------------------------------------------ |
| 1   | **Color Histogram (HSV)** | 288   | Biểu đồ phân bố màu H, S, V       | Màu sắc là yếu tố phân biệt chính giữa các loài hoa. HSV tách biệt Hue khỏi ánh sáng |
| 2   | **Dominant Colors**       | 20    | 5 màu chủ đạo + tỉ lệ % (K-Means) | Mỗi loài hoa có bảng màu riêng. Phân biệt hoa cùng màu nhưng khác tỉ lệ              |
| 3   | **Hu Moments**            | 7     | 7 moment bất biến mô tả hình dạng | Bất biến tịnh tiến/xoay/co giãn. Phân biệt hoa tròn vs dài vs bất đối xứng           |
| 4   | **LBP Texture**           | 26    | Local Binary Pattern              | Kết cấu cánh hoa: mịn (hồng) vs xếp lớp (cúc) vs có gân (lily)                       |
| 5   | **Edge Histogram**        | 36    | Phân bố hướng cạnh                | Hình dạng cánh: nhọn vs tròn, ít cánh vs nhiều cánh                                  |
| 6   | **Color Moments**         | 9     | Mean, Std, Skewness 3 kênh HSV    | Thống kê phân bố màu tổng quát, compact nhất                                         |

## Cơ chế tìm kiếm

### Các độ đo tương đồng

- **Cosine Similarity**: Đo góc giữa 2 vector đặc trưng
- **Euclidean Distance**: Khoảng cách L2 (chuyển thành similarity)
- **Chi-Square Distance**: Chuyên dụng histogram
- **Correlation**: Hệ số tương quan Pearson
- **Weighted Combined**: Kết hợp có trọng số (mặc định, tốt nhất)

### Trọng số mặc định

| Đặc trưng       | Trọng số | Lý do                             |
| --------------- | -------- | --------------------------------- |
| Color Histogram | 0.30     | Quan trọng nhất - màu sắc chủ đạo |
| Dominant Colors | 0.20     | Bảng màu đặc trưng loài           |
| LBP Texture     | 0.15     | Kết cấu bề mặt cánh hoa           |
| Color Moments   | 0.15     | Thống kê phân bố màu              |
| Hu Moments      | 0.10     | Hình dạng tổng thể                |
| Edge Histogram  | 0.10     | Cấu trúc cạnh cánh hoa            |

## Sơ đồ khối

```
GIAI ĐOẠN 1: XÂY DỰNG CSDL
┌──────────┐    ┌──────────────┐    ┌──────────────┐    ┌────────┐
│ Bộ ảnh   │───>│ Tiền xử lý   │───>│ Trích xuất   │───>│ SQLite │
│ 500+ ảnh │    │ Resize 256x256│   │ 6 đặc trưng  │    │  CSDL  │
└──────────┘    └──────────────┘    └──────────────┘    └────────┘

GIAI ĐOẠN 2: TÌM KIẾM
┌──────────┐    ┌──────────────┐    ┌──────────────┐    ┌────────┐
│ Ảnh mới  │───>│ Trích xuất   │───>│ So sánh với  │───>│ Top-5  │
│ (Query)  │    │ 6 đặc trưng  │    │ toàn bộ DB   │    │ kết quả│
└──────────┘    └──────────────┘    └──────────────┘    └────────┘
```

## Kết quả trung gian

Khi tìm kiếm, hệ thống hiển thị:

1. Vector đặc trưng của ảnh truy vấn (386 chiều)
2. Thời gian trích xuất và tìm kiếm
3. Điểm similarity chi tiết cho từng loại đặc trưng
4. Bảng so sánh tổng hợp top-K kết quả
5. Biểu đồ so sánh trực quan

## Công nghệ sử dụng

- **Python 3.8+**
- **OpenCV**: Xử lý ảnh, trích xuất đặc trưng
- **scikit-image**: LBP texture
- **SQLite**: Lưu trữ CSDL
- **Streamlit**: Giao diện web demo
- **NumPy/Pandas**: Tính toán và hiển thị
