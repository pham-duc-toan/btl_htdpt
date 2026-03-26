# Quick Start

```bash
pip install -r requirements.txt
python build_database.py --rebuild
streamlit run app.py
```

Đánh giá nhanh:

```bash
python evaluate.py --k 5 --limit-per-category 10
```

Tìm kiếm bằng dòng lệnh:

```bash
python search_cli.py dataset/query/query.jpg --top-k 5 --method weighted
```

---

# 🌸 Hệ thống CSDL Lưu trữ và Tìm kiếm Ảnh Bông Hoa

## Mô tả

Hệ thống xây dựng theo hướng **Cơ sở dữ liệu đa phương tiện** và **truy vấn ảnh dựa trên nội dung** (Content-Based Image Retrieval - CBIR). Ảnh bông hoa sau khi thu thập sẽ được tiền xử lý, trích xuất các **đặc trưng bậc thấp** như màu sắc, hình dạng, kết cấu và bố cục không gian; các đặc trưng này được lưu vào **CSDL SQLite** dưới dạng **siêu dữ liệu ảnh**. Khi đưa vào một ảnh truy vấn mới, hệ thống trích xuất đặc trưng của ảnh đó, so sánh với các vector đặc trưng đã lưu trong CSDL, xếp hạng theo độ tương đồng và trả về **5 ảnh giống nhất**.

Bài toán được xây dựng đúng theo tinh thần giáo trình:
- ảnh là dữ liệu đa phương tiện,
- cần có siêu dữ liệu ảnh,
- cần chỉ số hóa ảnh bằng các thuộc tính bậc thấp,
- và truy vấn trong **không gian vector** dựa trên độ tương đồng nội dung.

## Cấu trúc thư mục

```text
csdldpt/
├── dataset/
│   ├── flowers/              ← Đặt 500+ ảnh hoa vào đây
│   └── query/                ← Ảnh test tìm kiếm
├── database/
│   └── flower_db.sqlite      ← CSDL tự tạo khi build
├── results/                  ← Lưu kết quả tìm kiếm
├── feature_extraction.py     ← Module trích xuất đặc trưng
├── database_manager.py       ← Module quản lý CSDL SQLite
├── search_engine.py          ← Module tìm kiếm ảnh tương đồng
├── build_database.py         ← Script xây dựng CSDL
├── app.py                    ← Giao diện web Streamlit demo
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

Yêu cầu dữ liệu:

- Định dạng: JPG, PNG, BMP, TIFF, WebP
- Nội dung: mỗi ảnh chứa **1 bông hoa chính**
- Góc chụp: ưu tiên **chụp gần thẳng từ trên xuống**
- Chuẩn hóa: các ảnh nên có cùng kích thước sau tiền xử lý, ví dụ `256x256`
- Số lượng: **≥ 500 ảnh**

Khuyến nghị thêm:
- loại bỏ ảnh có nhiều bông hoa,
- loại bỏ ảnh bị nghiêng mạnh,
- loại bỏ ảnh có nền quá rối,
- cố gắng giữ bông hoa nằm gần trung tâm ảnh.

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

---

## Bộ thuộc tính đặc trưng (256 chiều)

Bộ đặc trưng được lựa chọn theo đúng hướng của giáo trình: dùng **các thuộc tính bậc thấp của ảnh** để chỉ số hóa và truy vấn. Bộ đặc trưng cuối cùng gồm 7 nhóm, trong đó:
- **màu sắc** được mô tả bởi Color Histogram, Dominant Colors và Color Moments,
- **hình dạng** được mô tả bởi Hu Moments và Edge Histogram,
- **kết cấu** được mô tả bởi LBP,
- **bố cục không gian** được mô tả bởi Spatial / Layout Features.

| # | Đặc trưng | Chiều | Mô tả | Lý do chọn |
|---|---|---:|---|---|
| 1 | **Color Histogram (HSV)** | 144 | Biểu đồ phân bố màu trong không gian HSV | Màu sắc là yếu tố phân biệt mạnh nhất giữa các loài hoa. HSV tách riêng sắc màu khỏi độ sáng, giúp mô tả màu ổn định hơn RGB |
| 2 | **Dominant Colors** | 20 | 5 màu chủ đạo + tỉ lệ phần trăm bằng K-Means | Mỗi loài hoa có bảng màu đặc trưng. Đặc trưng này giúp phân biệt các hoa có cùng tông màu nhưng khác tỉ lệ màu |
| 3 | **Color Moments** | 9 | Mean, Std, Skewness trên 3 kênh HSV | Mô tả thống kê tổng quát của màu sắc, gọn hơn histogram và bổ sung thông tin màu dưới dạng compact |
| 4 | **Hu Moments** | 7 | 7 moment bất biến mô tả hình dạng tổng thể | Bất biến với tịnh tiến, xoay và co giãn; phù hợp để phân biệt hoa tròn, dài, đối xứng hoặc bất đối xứng |
| 5 | **Edge Histogram** | 36 | Phân bố hướng cạnh trong vùng hoa | Bổ sung cho Hu Moments bằng cách mô tả biên cánh hoa: nhọn/tròn, ít cánh/nhiều cánh, cấu trúc cạnh rõ hay mềm |
| 6 | **LBP Texture** | 26 | Local Binary Pattern của vùng cánh hoa | Mô tả kết cấu bề mặt: cánh mịn, có gân, xếp lớp hoặc có sọc; hữu ích khi hoa có màu gần giống nhau |
| 7 | **Spatial / Layout Features** | 14 | Đặc trưng bố cục: tỉ lệ tâm hoa, tỉ lệ diện tích hoa, độ lệch tâm, khoảng cách tâm-biên, độ đối xứng | Theo giáo trình, bố cục và quan hệ không gian là thành phần quan trọng của ảnh. Với ảnh hoa chụp từ trên xuống, tâm–cánh và phân bố đối xứng mang giá trị phân biệt lớn |

### Cấu hình chi tiết nhóm Spatial / Layout Features (14 chiều)

- `flower_area_ratio` (1): tỉ lệ diện tích vùng hoa / toàn ảnh
- `center_area_ratio` (1): tỉ lệ diện tích tâm hoa / toàn bộ bông hoa
- `centroid_offset_x`, `centroid_offset_y` (2): độ lệch tâm của bông hoa so với tâm ảnh
- `radial_distance_8_dirs` (8): khoảng cách từ tâm đến biên theo 8 hướng chính
- `symmetry_horizontal`, `symmetry_vertical` (2): độ đối xứng theo trục ngang và trục dọc

### Tóm tắt lý do chọn bộ đặc trưng

Bộ đặc trưng này được chọn vì nó mô tả ảnh bông hoa theo nhiều khía cạnh bổ sung cho nhau:

- **Color Histogram, Dominant Colors, Color Moments** mô tả **màu sắc** của cánh và tâm hoa
- **Hu Moments, Edge Histogram** mô tả **hình dạng tổng thể** và **biên cánh hoa**
- **LBP Texture** mô tả **kết cấu bề mặt cánh hoa**
- **Spatial / Layout Features** mô tả **bố cục không gian** giữa tâm hoa, cánh hoa và đối tượng trong ảnh

Việc kết hợp các nhóm đặc trưng là cần thiết vì không có một đặc trưng đơn lẻ nào đủ mô tả toàn diện ảnh bông hoa. Bộ đặc trưng này vừa phù hợp với bản chất thị giác của hoa, vừa bám sát hướng **siêu dữ liệu ảnh**, **chỉ số hóa ảnh** và **truy vấn không gian vector** trong giáo trình.

---

## Cơ chế tìm kiếm

### Biểu diễn và lưu trữ trong CSDL

Mỗi ảnh được lưu theo 2 thành phần:

1. **Dữ liệu gốc**
   - file ảnh `.jpg`, `.png`, ... lưu trong thư mục dữ liệu

2. **Siêu dữ liệu ảnh trong CSDL**
   - `image_id`, `file_name`, `file_path`, `width`, `height`, `format`, `flower_type`
   - các vector đặc trưng: `color_vector`, `shape_vector`, `texture_vector`, `layout_vector`

Như vậy, hệ thống không chỉ lưu file ảnh, mà còn lưu **mô tả nội dung ảnh** dưới dạng vector đặc trưng để phục vụ truy vấn.

### Nguyên lý truy vấn

Mỗi ảnh trong CSDL được biểu diễn bởi một vector đặc trưng:

```text
I = [F_color, F_shape, F_texture, F_layout]
```

Ảnh truy vấn mới cũng được biến đổi thành vector cùng cấu trúc. Hệ thống so sánh vector truy vấn với toàn bộ vector trong CSDL, tính độ tương đồng và xếp hạng giảm dần để lấy ra **Top-5 ảnh giống nhất**.

### Các độ đo tương đồng

- **Cosine Similarity**: đo góc giữa 2 vector đặc trưng
- **Euclidean Distance**: khoảng cách L2, sau đó chuẩn hóa về similarity
- **Chi-Square Distance**: phù hợp với histogram màu
- **Weighted Combined Similarity**: kết hợp nhiều nhóm đặc trưng theo trọng số, là chế độ mặc định

### Công thức kết hợp có trọng số

```text
Sim(Q, I) = w1*S_color + w2*S_shape + w3*S_texture + w4*S_layout
```

Trong đó:
- `S_color`: điểm tương đồng màu sắc
- `S_shape`: điểm tương đồng hình dạng
- `S_texture`: điểm tương đồng kết cấu
- `S_layout`: điểm tương đồng bố cục không gian

### Trọng số mặc định

| Nhóm đặc trưng | Trọng số | Lý do |
|---|---:|---|
| Color Histogram (HSV) | 0.22 | Mô tả phân bố màu chi tiết, rất quan trọng với ảnh hoa |
| Dominant Colors | 0.13 | Thể hiện bảng màu chủ đạo và tỉ lệ màu chính |
| Color Moments | 0.10 | Bổ sung thống kê màu tổng quát, giúp vector gọn hơn |
| Hu Moments | 0.12 | Mô tả hình dạng tổng thể, bất biến với biến đổi hình học cơ bản |
| Edge Histogram | 0.13 | Phản ánh rõ biên và hướng cánh hoa |
| LBP Texture | 0.12 | Phân biệt bề mặt cánh hoa cùng màu nhưng khác texture |
| Spatial / Layout Features | 0.18 | Bố cục tâm–cánh và quan hệ không gian rất quan trọng với ảnh hoa chụp từ trên xuống |

Tổng trọng số = **1.00**

---

## Sơ đồ khối

```text
GIAI ĐOẠN 1: XÂY DỰNG CSDL
┌──────────────┐    ┌──────────────────┐    ┌────────────────────┐    ┌───────────────┐
│ Bộ ảnh hoa   │───>│ Tiền xử lý ảnh   │───>│ Trích xuất đặc     │───>│ SQLite +       │
│ 500+ ảnh     │    │ Resize, chuẩn hóa│    │ trưng 7 nhóm       │    │ siêu dữ liệu   │
└──────────────┘    └──────────────────┘    └────────────────────┘    └───────────────┘

GIAI ĐOẠN 2: TÌM KIẾM ẢNH TƯƠNG ĐỒNG
┌──────────────┐    ┌──────────────────┐    ┌────────────────────┐    ┌───────────────┐
│ Ảnh truy vấn │───>│ Tiền xử lý +     │───>│ So sánh với toàn bộ│───>│ Top-5 ảnh      │
│ mới          │    │ trích đặc trưng  │    │ vector trong CSDL  │    │ tương đồng     │
└──────────────┘    └──────────────────┘    └────────────────────┘    └───────────────┘
```

---

## Quy trình thực hiện

### Giai đoạn offline: xây dựng CSDL

1. Thu thập tối thiểu 500 ảnh bông hoa
2. Lọc ảnh theo tiêu chí: 1 bông hoa chính, chụp gần từ trên xuống, nền không quá nhiễu
3. Tiền xử lý ảnh: resize, chuẩn hóa, tách vùng hoa nếu cần
4. Trích xuất bộ đặc trưng 7 nhóm
5. Lưu file ảnh và siêu dữ liệu vào CSDL SQLite

### Giai đoạn online: truy vấn ảnh

1. Nhập ảnh truy vấn mới
2. Tiền xử lý giống dữ liệu gốc
3. Trích xuất đặc trưng của ảnh truy vấn
4. Tính độ tương đồng với các ảnh trong CSDL
5. Xếp hạng giảm dần theo điểm similarity
6. Trả về 5 ảnh giống nhất

---

## Kết quả trung gian

Khi tìm kiếm, hệ thống nên hiển thị các kết quả trung gian sau:

1. **Ảnh truy vấn gốc**
2. **Ảnh sau tiền xử lý**
3. **Vùng hoa / mask của hoa** nếu có bước tách nền
4. **Vector đặc trưng của ảnh truy vấn (256 chiều)**
5. **Điểm similarity chi tiết theo từng nhóm đặc trưng**
   - màu sắc
   - hình dạng
   - kết cấu
   - bố cục không gian
6. **Bảng xếp hạng Top-5 kết quả**
7. **Biểu đồ so sánh trực quan** giữa ảnh truy vấn và các ảnh kết quả

Ví dụ bảng kết quả:

| Rank | Image ID | S_color | S_shape | S_texture | S_layout | S_total |
|---|---|---:|---:|---:|---:|---:|
| 1 | img_023 | 0.91 | 0.87 | 0.85 | 0.90 | 0.89 |
| 2 | img_155 | 0.88 | 0.84 | 0.82 | 0.86 | 0.86 |
| 3 | img_201 | 0.82 | 0.79 | 0.77 | 0.80 | 0.80 |
| 4 | img_044 | 0.79 | 0.75 | 0.73 | 0.78 | 0.76 |
| 5 | img_300 | 0.74 | 0.71 | 0.70 | 0.72 | 0.72 |

---

## Đánh giá hệ thống

### Chỉ số đánh giá

- **Precision@5**: số ảnh phù hợp trong Top-5 / 5
- **Average Query Time**: thời gian trung bình để xử lý 1 truy vấn
- **Đánh giá định tính**: quan sát mức độ giống nhau về màu, hình dạng, bố cục giữa ảnh truy vấn và kết quả trả về

### Mục tiêu đánh giá

- Ảnh truy vấn thuộc loài đã có trong CSDL: Top-5 nên chứa phần lớn ảnh cùng loài hoặc rất gần về nội dung
- Ảnh truy vấn là ảnh mới chưa có trong CSDL: hệ thống vẫn phải trả về các ảnh gần nhất về màu sắc, hình dạng, kết cấu và bố cục

---

## Công nghệ sử dụng

- **Python 3.8+**
- **OpenCV**: xử lý ảnh, contour, histogram màu, edge
- **scikit-image**: LBP texture, hỗ trợ trích xuất đặc trưng ảnh
- **NumPy / Pandas**: tính toán vector và hiển thị dữ liệu
- **SQLite**: lưu trữ siêu dữ liệu và vector đặc trưng
- **Streamlit**: giao diện web demo hệ thống

---

## Kết luận

Hệ thống được xây dựng theo đúng hướng của môn **Hệ CSDL Đa phương tiện**. Ảnh bông hoa không chỉ được lưu dưới dạng file ảnh, mà còn được mô tả bằng **siêu dữ liệu ảnh** và **vector đặc trưng**. Quá trình tìm kiếm ảnh tương đồng được thực hiện theo mô hình **truy vấn trong không gian vector**, trong đó ảnh truy vấn được so sánh với các ảnh trong CSDL dựa trên các đặc trưng bậc thấp gồm màu sắc, hình dạng, kết cấu và bố cục không gian. Kết quả cuối cùng là **5 ảnh có độ tương đồng cao nhất**, được sắp xếp giảm dần theo điểm similarity.
