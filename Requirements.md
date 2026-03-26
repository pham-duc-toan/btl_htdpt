# Requirements.md

## 1. Mục tiêu tài liệu

Tài liệu này mô tả **yêu cầu bài toán** và **pipeline xử lý chuẩn theo giáo trình Hệ CSDL đa phương tiện** cho đề tài:

**Xây dựng hệ cơ sở dữ liệu lưu trữ và tìm kiếm ảnh bông hoa**.

Tài liệu được xây dựng theo đúng định hướng môn học:
- ảnh là **dữ liệu đa phương tiện**,
- ảnh phải được mô tả bằng **siêu dữ liệu** và **các thuộc tính bậc thấp**,
- hệ thống phải thực hiện **chỉ số hóa ảnh**,
- truy vấn phải thực hiện trong **không gian vector**,
- kết quả trả về là **Top-k ảnh tương đồng**, cụ thể là **Top-5**.

---

## 2. Yêu cầu đề bài

### 2.1. Xây dựng bộ dữ liệu ảnh
Hệ thống phải xây dựng hoặc sưu tầm một bộ dữ liệu gồm **ít nhất 500 file ảnh về bông hoa**.

Các ảnh trong bộ dữ liệu phải thỏa các điều kiện sau:
- các ảnh có **cùng kích thước**,
- mỗi ảnh chỉ chứa **một bông hoa chính**,
- bông hoa được chụp **gần từ trên xuống**,
- các bông hoa trong ảnh có **kích cỡ tương đối đồng đều**,
- các ảnh có **cùng tỉ lệ khung hình**,
- định dạng ảnh do sinh viên lựa chọn, ví dụ: `jpg`, `png`.

### 2.2. Xây dựng bộ thuộc tính để nhận diện và so sánh ảnh hoa
Hệ thống phải xây dựng một bộ đặc trưng nhằm biểu diễn sự giống nhau và khác nhau giữa các bông hoa trong ảnh.

Phần này phải trình bày rõ:
- **cần trích xuất những đặc trưng gì**,
- **đặc trưng đó biểu diễn thông tin gì**,
- **vì sao chọn đặc trưng đó**,
- **giá trị thông tin của từng đặc trưng trong việc so sánh ảnh**.

### 2.3. Xây dựng hệ CSDL để quản lý siêu dữ liệu ảnh
Hệ thống phải xây dựng cơ sở dữ liệu để lưu trữ:
- thông tin mô tả ảnh,
- siêu dữ liệu ảnh,
- các vector đặc trưng đã trích xuất.

Đồng thời, hệ thống phải trình bày được:
- cách tổ chức dữ liệu,
- cách lưu trữ các đặc trưng,
- cơ chế tìm kiếm ảnh hoa tương đồng từ các siêu dữ liệu đã lưu.

### 2.4. Xây dựng hệ thống tìm kiếm ảnh tương đồng
Đầu vào của hệ thống là:
- một ảnh mới về một bông hoa,
- ảnh này có thể **đã có** hoặc **chưa có** trong bộ dữ liệu.

Đầu ra của hệ thống là:
- **5 ảnh giống nhất** với ảnh đầu vào,
- các ảnh được **xếp theo thứ tự giảm dần về độ tương đồng nội dung**.

Hệ thống phải trình bày:
- sơ đồ khối của hệ thống,
- quy trình thực hiện,
- các kết quả trung gian của quá trình tìm kiếm.

### 2.5. Demo và đánh giá hệ thống
Hệ thống phải có phần demo và đánh giá kết quả đạt được, bao gồm:
- minh họa ảnh đầu vào,
- minh họa ảnh đầu ra Top-5,
- hiển thị một số kết quả trung gian,
- đánh giá mức độ chính xác và chất lượng truy vấn.

---

## 3. Định hướng triển khai theo giáo trình

Theo giáo trình Hệ CSDL đa phương tiện, bài toán này phải được tiếp cận như một bài toán:

## **Truy vấn ảnh dựa trên nội dung (Content-Based Image Retrieval - CBIR)**

Điều đó có nghĩa là:
- hệ thống không chỉ lưu ảnh như các file độc lập,
- hệ thống không chỉ tìm kiếm theo tên file hoặc mô tả văn bản,
- hệ thống phải **trích xuất các thuộc tính bậc thấp của ảnh**,
- mỗi ảnh phải được **biểu diễn thành vector đặc trưng**,
- ảnh truy vấn cũng được biểu diễn thành vector,
- việc tìm kiếm được thực hiện bằng cách **so sánh các vector trong không gian đặc trưng**.

Vì vậy, pipeline của hệ thống phải bám sát các khái niệm:
- **dữ liệu ảnh gốc**, 
- **siêu dữ liệu ảnh**,
- **thuộc tính bậc thấp**,
- **chỉ số hóa ảnh**,
- **truy vấn trong không gian vector**,
- **xếp hạng kết quả truy vấn**.

---

## 4. Pipeline chuẩn theo giáo trình

Pipeline chuẩn cho bài toán bông hoa được xác định như sau:

**Thu thập dữ liệu → Chuẩn hóa ảnh → Tách vùng hoa → Trích xuất đặc trưng/siêu dữ liệu → Biểu diễn vector → Lưu vào CSDL → Nhận ảnh truy vấn → Trích đặc trưng ảnh truy vấn → Tính độ tương đồng trong không gian vector → Xếp hạng Top-5 → Hiển thị kết quả trung gian và đánh giá**

Có thể diễn đạt theo đúng ngôn ngữ của giáo trình như sau:

**Dữ liệu ảnh gốc → Siêu dữ liệu ảnh và thuộc tính bậc thấp → Chỉ số hóa ảnh → Truy vấn trong không gian vector → Xếp hạng kết quả**

---

## 5. Pipeline chi tiết của hệ thống

## 5.1. Giai đoạn 1: Thu thập và chuẩn hóa dữ liệu ảnh

### Mục đích
Tạo bộ dữ liệu đầu vào đồng nhất để bảo đảm việc trích xuất đặc trưng ổn định và giảm sai lệch do điều kiện chụp ảnh.

### Công việc thực hiện
- thu thập ít nhất 500 ảnh bông hoa,
- loại bỏ ảnh không phù hợp,
- giữ lại các ảnh có một bông hoa chính,
- chọn các ảnh chụp gần từ trên xuống,
- chuẩn hóa kích thước ảnh,
- chuẩn hóa tỉ lệ khung hình,
- thống nhất định dạng ảnh.

### Kết quả đầu ra
Một bộ dữ liệu ảnh chuẩn hóa, thỏa yêu cầu đề bài và sẵn sàng cho bước chỉ số hóa.

---

## 5.2. Giai đoạn 2: Tiền xử lý ảnh

### Mục đích
Làm sạch dữ liệu ảnh và giảm nhiễu trước khi trích xuất đặc trưng.

### Công việc thực hiện
- resize ảnh về cùng kích thước,
- cân bằng sáng hoặc điều chỉnh độ tương phản nếu cần,
- loại bỏ nhiễu nhẹ,
- chuẩn hóa cường độ màu nếu cần.

### Kết quả đầu ra
Ảnh đã được chuẩn hóa về mặt hình học và chất lượng cơ bản, phù hợp cho bước tách đối tượng và trích đặc trưng.

---

## 5.3. Giai đoạn 3: Tách vùng bông hoa

### Mục đích
Tách bông hoa ra khỏi nền để các đặc trưng phản ánh đúng nội dung đối tượng chính thay vì bị nhiễu bởi nền ảnh.

### Công việc thực hiện
- xác định vùng chứa bông hoa,
- tạo mask hoặc vùng ROI của bông hoa,
- loại bỏ phần nền không cần thiết nếu có thể.

### Kết quả đầu ra
- ảnh vùng bông hoa,
- hoặc ảnh kèm mask đối tượng.

### Ý nghĩa theo giáo trình
Bước này giúp bảo đảm rằng các **thuộc tính bậc thấp** như màu, hình dạng, cạnh, kết cấu được trích chủ yếu từ **đối tượng hoa**, không bị sai lệch bởi nền.

---

## 5.4. Giai đoạn 4: Trích xuất siêu dữ liệu và đặc trưng ảnh

### Mục đích
Biểu diễn nội dung ảnh bằng các đại lượng số để lưu trữ, quản lý và so sánh trong hệ CSDL.

### Bộ đặc trưng được chọn
Hệ thống sử dụng bộ đặc trưng gồm 7 nhóm:

1. **Color Histogram (HSV)**
2. **Dominant Colors**
3. **Color Moments**
4. **Hu Moments**
5. **Edge Histogram**
6. **LBP Texture**
7. **Spatial / Layout Features**

### Ý nghĩa tổng quát
Bộ đặc trưng này mô tả ảnh bông hoa theo 4 khía cạnh chính:
- **màu sắc**,
- **hình dạng**,
- **kết cấu**,
- **bố cục không gian**.

### Lý do chọn
- màu sắc là yếu tố phân biệt mạnh giữa các loại hoa,
- hình dạng giúp mô tả tổng thể bông hoa và cánh hoa,
- kết cấu giúp phân biệt bề mặt cánh,
- bố cục giúp mô tả quan hệ giữa tâm hoa, cánh hoa và vị trí đối tượng trong ảnh,
- bộ đặc trưng này phù hợp với hướng **thuộc tính bậc thấp** được nhấn mạnh trong giáo trình.

### Kết quả đầu ra
Mỗi ảnh được biểu diễn thành một **vector đặc trưng nhiều chiều**.

---

## 5.5. Giai đoạn 5: Chỉ số hóa ảnh

### Mục đích
Biến ảnh từ dữ liệu đa phương tiện thô thành biểu diễn có thể truy vấn trong cơ sở dữ liệu.

### Công việc thực hiện
- ghép các đặc trưng đã trích thành vector đặc trưng,
- chuẩn hóa vector nếu cần,
- gán mã định danh cho ảnh,
- liên kết vector với file ảnh gốc.

### Ý nghĩa theo giáo trình
Đây chính là bước **chỉ số hóa ảnh**: từ dữ liệu ảnh gốc, hệ thống tạo ra đại diện số để phục vụ tìm kiếm theo nội dung.

### Kết quả đầu ra
Một tập các ảnh đã được biểu diễn trong **không gian vector đặc trưng**.

---

## 5.6. Giai đoạn 6: Lưu trữ trong hệ CSDL

### Mục đích
Quản lý tập trung ảnh, siêu dữ liệu và đặc trưng để phục vụ truy vấn.

### Dữ liệu cần lưu
Hệ thống phải lưu:
- mã ảnh,
- tên file,
- đường dẫn file,
- kích thước,
- định dạng,
- loại hoa nếu có nhãn,
- các siêu dữ liệu cơ bản,
- vector đặc trưng của ảnh.

### Định hướng lưu trữ
- **ảnh gốc** có thể lưu ngoài thư mục dữ liệu,
- **siêu dữ liệu và vector đặc trưng** lưu trong hệ quản trị cơ sở dữ liệu.

### Ý nghĩa theo giáo trình
Ảnh trong hệ CSDL đa phương tiện không chỉ là file nhị phân, mà còn phải có **siêu dữ liệu mô tả** và **các thuộc tính phục vụ truy vấn**.

---

## 5.7. Giai đoạn 7: Nhận ảnh truy vấn

### Mục đích
Tiếp nhận ảnh đầu vào từ người dùng để thực hiện truy vấn ảnh tương đồng.

### Đặc điểm ảnh truy vấn
Ảnh đầu vào có thể là:
- ảnh đã có trong bộ dữ liệu,
- hoặc ảnh mới chưa có trong bộ dữ liệu.

### Yêu cầu xử lý
Ảnh truy vấn phải đi qua **đúng pipeline như ảnh trong cơ sở dữ liệu**, bao gồm:
- tiền xử lý,
- tách vùng hoa,
- trích xuất đặc trưng,
- tạo vector đặc trưng truy vấn.

---

## 5.8. Giai đoạn 8: Truy vấn trong không gian vector

### Mục đích
Xác định mức độ giống nhau giữa ảnh truy vấn và các ảnh đã lưu trong cơ sở dữ liệu.

### Công việc thực hiện
- lấy vector đặc trưng của ảnh truy vấn,
- so sánh với từng vector đặc trưng trong CSDL,
- tính độ tương đồng hoặc khoảng cách,
- tổng hợp điểm theo từng nhóm đặc trưng nếu cần.

### Cách so sánh
Có thể sử dụng:
- khoảng cách Euclidean,
- Cosine Similarity,
- Chi-Square,
- Correlation,
- hoặc công thức kết hợp có trọng số giữa các nhóm đặc trưng.

### Ý nghĩa theo giáo trình
Đây là bước **truy vấn trong không gian vector**, đúng với mô hình mà giáo trình trình bày cho dữ liệu ảnh và dữ liệu đa chiều.

---

## 5.9. Giai đoạn 9: Xếp hạng và trả kết quả Top-5

### Mục đích
Trả về những ảnh có nội dung thị giác gần nhất với ảnh truy vấn.

### Công việc thực hiện
- sắp xếp các ảnh theo độ tương đồng giảm dần,
- chọn ra 5 ảnh đứng đầu,
- hiển thị Top-5 kết quả.

### Kết quả đầu ra
- 5 ảnh giống nhất,
- điểm tương đồng của từng ảnh,
- thứ hạng của từng kết quả.

### Ý nghĩa theo giáo trình
Kết quả truy vấn ảnh theo nội dung phải được **xếp hạng**, không chỉ trả về tập kết quả không thứ tự.

---

## 5.10. Giai đoạn 10: Hiển thị kết quả trung gian và đánh giá

### Mục đích
Minh họa rõ quá trình hệ thống hoạt động và đánh giá chất lượng truy vấn.

### Các kết quả trung gian cần hiển thị
- ảnh gốc đầu vào,
- ảnh sau tiền xử lý,
- ảnh/mask vùng bông hoa,
- đặc trưng màu,
- đặc trưng hình dạng,
- đặc trưng kết cấu,
- đặc trưng bố cục,
- vector đặc trưng truy vấn,
- bảng điểm tương đồng với Top-5 ảnh.

### Nội dung đánh giá
- độ chính xác truy vấn, ví dụ Precision@5,
- thời gian truy vấn,
- đánh giá định tính mức độ giống nhau của ảnh trả về,
- phân tích ưu điểm và hạn chế của bộ đặc trưng.

---

## 6. Yêu cầu chi tiết về bộ đặc trưng

## 6.1. Nhóm đặc trưng màu sắc
Bao gồm:
- Color Histogram (HSV),
- Dominant Colors,
- Color Moments.

### Yêu cầu
- phản ánh tốt màu cánh hoa và màu tâm hoa,
- ít nhạy với thay đổi ánh sáng hơn so với RGB thuần túy,
- hỗ trợ phân biệt các loại hoa có màu khác nhau hoặc tỷ lệ màu khác nhau.

---

## 6.2. Nhóm đặc trưng hình dạng
Bao gồm:
- Hu Moments,
- Edge Histogram.

### Yêu cầu
- mô tả được hình dáng tổng thể của bông hoa,
- phản ánh được hình dạng cánh hoa,
- hỗ trợ phân biệt hoa tròn, dài, đối xứng, bất đối xứng, cánh nhọn hoặc cánh tròn.

---

## 6.3. Nhóm đặc trưng kết cấu
Bao gồm:
- LBP Texture.

### Yêu cầu
- phản ánh được kết cấu bề mặt cánh,
- giúp phân biệt hoa có cánh mịn, có gân hoặc có lớp kết cấu rõ.

---

## 6.4. Nhóm đặc trưng bố cục không gian
Bao gồm:
- Spatial / Layout Features.

### Yêu cầu
- mô tả quan hệ giữa tâm hoa và vùng cánh,
- mô tả phân bố không gian của đối tượng trong ảnh,
- phù hợp với đặc điểm ảnh hoa chụp gần từ trên xuống.

---

## 7. Yêu cầu về thiết kế cơ sở dữ liệu

Hệ thống phải có cấu trúc lưu trữ bảo đảm quản lý được cả dữ liệu gốc và dữ liệu mô tả.

## 7.1. Dữ liệu gốc
- file ảnh gốc,
- thư mục ảnh chuẩn hóa,
- thư mục ảnh truy vấn thử nghiệm.

## 7.2. Siêu dữ liệu cần quản lý
- mã ảnh,
- tên file,
- đường dẫn,
- kích thước,
- định dạng,
- nhãn loại hoa nếu có,
- ngày tạo hoặc ngày nhập dữ liệu.

## 7.3. Dữ liệu đặc trưng cần quản lý
- vector màu,
- vector hình dạng,
- vector kết cấu,
- vector bố cục,
- vector tổng hợp nếu có.

## 7.4. Yêu cầu truy vấn
Hệ CSDL phải hỗ trợ:
- truy vấn ảnh theo mã hoặc thuộc tính mô tả,
- truy vấn ảnh theo nội dung,
- so sánh ảnh truy vấn với toàn bộ tập ảnh đã chỉ số hóa,
- trả về Top-5 kết quả xếp hạng.

---

## 8. Yêu cầu chức năng của hệ thống

## 8.1. Chức năng xây dựng dữ liệu
- nhập dữ liệu ảnh,
- kiểm tra ảnh hợp lệ,
- chuẩn hóa ảnh,
- lưu ảnh vào hệ thống.

## 8.2. Chức năng trích xuất đặc trưng
- trích xuất đầy đủ 7 nhóm đặc trưng đã chọn,
- lưu đặc trưng vào CSDL,
- hỗ trợ tái tạo đặc trưng khi thêm ảnh mới.

## 8.3. Chức năng tìm kiếm ảnh tương đồng
- nhận ảnh truy vấn,
- trích xuất đặc trưng ảnh truy vấn,
- tính độ tương đồng với các ảnh trong CSDL,
- trả về Top-5 ảnh giống nhất.

## 8.4. Chức năng hiển thị kết quả
- hiển thị ảnh truy vấn,
- hiển thị các ảnh kết quả,
- hiển thị điểm tương đồng,
- hiển thị các thông tin trung gian phục vụ demo.

## 8.5. Chức năng đánh giá
- đánh giá chất lượng truy vấn,
- thống kê độ chính xác,
- phân tích điểm mạnh/yếu của hệ thống.

---

## 9. Yêu cầu phi chức năng

Hệ thống cần thỏa các yêu cầu phi chức năng sau:
- giao diện đủ rõ để demo,
- thời gian truy vấn hợp lý trên tập dữ liệu 500 ảnh,
- dữ liệu được tổ chức thống nhất,
- vector đặc trưng được lưu có cấu trúc,
- dễ mở rộng khi tăng số lượng ảnh,
- có thể thêm ảnh mới và tái chỉ số hóa.

---

## 10. Sơ đồ pipeline tổng quát

```text
Bộ dữ liệu ảnh
    ↓
Thu thập và lọc ảnh
    ↓
Chuẩn hóa kích thước và tỉ lệ khung hình
    ↓
Tiền xử lý ảnh
    ↓
Tách vùng bông hoa
    ↓
Trích xuất đặc trưng màu, hình dạng, kết cấu, bố cục
    ↓
Tạo vector đặc trưng
    ↓
Lưu siêu dữ liệu + vector vào CSDL
    ↓
Nhận ảnh truy vấn
    ↓
Tiền xử lý và trích đặc trưng ảnh truy vấn
    ↓
So sánh trong không gian vector
    ↓
Tính độ tương đồng
    ↓
Xếp hạng kết quả
    ↓
Trả Top-5 ảnh giống nhất
    ↓
Hiển thị kết quả trung gian và đánh giá
```

---

## 11. Kết luận

Bản yêu cầu này xác định rõ rằng bài toán bông hoa phải được xây dựng như một hệ **CSDL đa phương tiện có chức năng truy vấn ảnh theo nội dung**. Ảnh không chỉ được lưu dưới dạng file, mà còn phải được mô tả bằng **siêu dữ liệu** và **các thuộc tính bậc thấp**. Mỗi ảnh phải được **chỉ số hóa** thành vector đặc trưng để hệ thống có thể thực hiện **truy vấn trong không gian vector** và trả về **Top-5 ảnh tương đồng**.

Pipeline nêu trên là pipeline chuẩn theo giáo trình và là cơ sở để triển khai các phần tiếp theo của đồ án như thiết kế dữ liệu, trích xuất đặc trưng, xây dựng cơ sở dữ liệu, lập trình truy vấn và đánh giá hệ thống.
