# PCB Vision · Phát hiện lỗi PCB

Ứng dụng demo phát hiện và thống kê lỗi trên bảng mạch in (PCB – Printed Circuit Board) bằng mô hình **YOLO11s** đã được huấn luyện, với giao diện web xây dựng bằng **Streamlit**.

> Mở ứng dụng để chọn ảnh từ máy hoặc kiểm tra ngay một trong bốn ảnh mẫu DsPCBSD+. Mô hình chạy trên CPU.

## 1. Mục tiêu

- Tải ảnh PCB từ máy tính lên giao diện web.
- Phát hiện vị trí các lỗi trên ảnh bằng YOLO11s.
- Hiển thị bounding box, tên lớp lỗi và độ tin cậy (confidence).
- Thống kê tổng số lỗi và số lượng theo từng loại.
- Xem và lưu ảnh kết quả dự đoán.

## 2. Công nghệ sử dụng

| Thành phần | Công nghệ |
| --- | --- |
| Ngôn ngữ | Python 3.11+ |
| Mô hình phát hiện đối tượng | YOLO11s (Ultralytics) |
| Giao diện web | Streamlit 1.67+, HTML, CSS, JavaScript |
| Xử lý ảnh | Pillow |
| Trọng số mô hình | `best.pt` |

## 3. Cấu trúc thư mục

```text
PCB-Defect-Detection/
├── app.py                  # Giao diện và logic dự đoán
├── .streamlit/config.toml  # Giao diện tối và cấu hình phục vụ tệp tĩnh
├── assets/                 # Ảnh mẫu, phông Inter và giấy phép
├── static/                 # Ảnh bìa sáng và tối
├── ui/                     # Giao diện, khung soi ảnh và báo cáo
├── tests/                  # Kiểm thử Python và trình duyệt
├── tiled_inference.py      # Nhận diện chia vùng
├── models/
│   └── best.pt             # Mô hình YOLO11s đã huấn luyện
├── requirements.txt        # Thư viện Python cần cài đặt
└── README.md               # Tài liệu hướng dẫn
```

## 4. Chuẩn bị mô hình

Sao chép file `best.pt` sau khi huấn luyện mô hình `YOLO11s` (ví dụ từ `PCB_runs/run_02/yolo11s_training/weights/best.pt`):

```text
models/best.pt
```

## 5. Cài đặt và chạy trên Windows

Mở PowerShell hoặc Terminal tại thư mục dự án.

**Bước 1 — Tạo môi trường ảo:**

```powershell
py -m venv .venv
```

**Bước 2 — Kích hoạt môi trường:**

```powershell
.\.venv\Scripts\Activate.ps1
```

Nếu PowerShell chặn việc kích hoạt môi trường, có thể dùng Command Prompt:

```cmd
.venv\Scripts\activate.bat
```

**Bước 3 — Cài đặt thư viện:**

```powershell
pip install -r requirements.txt
```

Giao diện dùng Streamlit Components v2 và `st.iframe`. Chạy lệnh cài đặt trên khi nâng cấp từ bản cũ của dự án.

**Bước 4 — Chạy ứng dụng:**

```powershell
streamlit run app.py
```

Mở đường dẫn được Streamlit in ra trong Terminal, thường là:

```text
http://localhost:8501
```

> Dự đoán có thể chạy bằng CPU; GPU không bắt buộc. Lần đầu khởi động có thể cần cài thêm một số phụ thuộc của PyTorch.

## 6. Kiểm tra bảng mạch

Khi mở lần đầu, PCB Vision dùng chế độ sáng hoặc tối của hệ điều hành. Nhấn biểu tượng mặt trời hoặc mặt trăng ở góc trên bên phải để đổi giao diện. Trình duyệt ghi nhớ lựa chọn này khi cho phép lưu dữ liệu trang. Chuyển giao diện giữ nguyên ảnh, kết quả, vị trí thu phóng và bộ lọc. Ứng dụng tôn trọng tùy chọn giảm chuyển động của hệ điều hành.

1. Kéo thả ảnh JPG, JPEG hoặc PNG tối đa 40 triệu điểm ảnh vào vùng tải ảnh. Có thể chọn một trong bốn ảnh mẫu để chạy ngay với cấu hình hiện tại.
2. Chọn **Toàn ảnh** hoặc **Chia vùng**. Ngưỡng tin cậy mặc định là 0.25. Với ảnh lớn, chế độ chia vùng mặc định dùng vùng 640 px và độ chồng lấn 20%. Ứng dụng gộp dự đoán theo lớp bằng NMS ở ngưỡng IoU 0.5, tối đa 2048 vùng mỗi lần.
3. Nhấn **Chạy phát hiện lỗi**. Chọn từng mục trong danh sách vị trí lỗi để phóng to. Dùng **So sánh** và kéo vạch chia để đối chiếu ảnh gốc với kết quả. Trong khung soi, dùng phím cộng, trừ để thu phóng, phím mũi tên để di chuyển và phím 0 để xem vừa khung.
4. Lọc bảng tọa độ theo loại lỗi và nhấn tiêu đề cột để sắp xếp. Nút tải ngay trên bảng xuất CSV theo bộ lọc và thứ tự đã chọn. Ba nút PNG, CSV, JSON ở cuối trang xuất toàn bộ kết quả. Tải tệp không chạy lại mô hình.
5. Dùng **Cấu hình** để điều chỉnh và chạy lại. Đổi ảnh hoặc thay đổi tham số nhận diện sẽ xóa kết quả đang hiển thị. Nút **×** bên cạnh tệp đưa bạn về màn hình chọn ảnh.

**Lịch sử** ghi tối đa 12 lần kiểm tra trong phiên hiện tại. Thời gian xử lý tính cả bước vẽ kết quả, không gồm thời gian nạp mô hình. **Thư viện lỗi** có sơ đồ minh họa từng lớp. Ảnh bìa chỉ dùng để trang trí, xem [nguồn hình minh họa](assets/illustration.md).

## 7. Các lớp lỗi

Mô hình đã huấn luyện sử dụng **9 nhãn lớp**:

`SH`, `SP`, `SC`, `OP`, `MB`, `HB`, `CS`, `CFO`, `BMFO`.

Đối chiếu tên và mô tả với tài liệu gốc của bộ dữ liệu khi trích dẫn trong báo cáo.

## 8. Kết quả đánh giá tham khảo

Kết quả đánh giá mô hình `YOLO11s` (`run_02`, 30 epochs, TorchMetrics COCO) trên tập Test:

| Chỉ số | Giá trị |
| --- | ---: |
| Test mAP@50 | 0.8455 |
| Test mAP@50–95 | 0.5027 |
| Test mAP@75 | 0.5267 |
| Test mAR@100 | 0.6180 |
| Val mAP@50 | 0.8414 |
| Val mAP@50–95 | 0.4971 |

Các chỉ số trên phản ánh **lần đánh giá đã thực hiện**, không đảm bảo độ chính xác tương đương trên mọi ảnh mới. Khi thay đổi trọng số, dữ liệu hoặc thiết lập đánh giá, cần cập nhật bảng này.

## 9. Hạn chế

- Kết quả phụ thuộc vào chất lượng ảnh, độ phân giải và mức độ tương đồng với dữ liệu huấn luyện.
- Mô hình có thể bỏ sót lỗi nhỏ hoặc đưa ra dự đoán sai.
- Demo phục vụ học tập, nghiên cứu và minh họa; chưa phải hệ thống kiểm định chất lượng công nghiệp đã được xác nhận.

## 10. Hướng phát triển

- Tiếp tục tối ưu siêu tham số và tăng cường dữ liệu cho các lớp lỗi có độ chính xác thấp.
- Bổ sung lựa chọn GPU và đo thời gian suy luận riêng trên CPU/GPU.
- Tối ưu hóa và triển khai ứng dụng trên máy chủ hoặc nền tảng đám mây.

## Kiểm thử

Chạy `python -m unittest discover -s tests -v` trong môi trường dự án. Để kiểm tra giao diện, mở app ở cổng 8501 và chạy `python -X utf8 tests/browser_check.py` bằng môi trường đã cài Playwright và Microsoft Edge. Thêm đối số `layout` để chỉ kiểm tra giao diện mà không chạy mô hình.

---

**Đề tài:** *PCB Defect Detection Using Deep Learning*  
**Mô hình:** YOLO11s  
**Demo:** Streamlit + Python
