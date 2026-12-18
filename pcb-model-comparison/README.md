# PCB 6-Model Evaluation & Comparison Dashboard (`run_01` + `run_02`)

Ứng dụng web đọc trực tiếp dữ liệu huấn luyện và đánh giá từ `D:\DATN2\PCB_runs` để trực quan hóa, phân tích và so sánh toàn diện **6 mô hình phát hiện lỗi bo mạch in (PCB — 9 lớp lỗi `SH, SP, SC, OP, MB, HB, CS, CFO, BMFO`)** trên cùng bộ đo chuẩn hóa COCO (`TorchMetrics MeanAveragePrecision`):

1. **YOLO11m** (`yolo11m` — `run_02`, 20.06M tham số, 68.3 GFLOPs)
2. **YOLO11s** (`yolo11s` — `run_02`, 9.43M tham số, 21.7 GFLOPs)
3. **Faster R-CNN ResNet50-FPN** (`resnet50` — `run_01`, 41.35M tham số)
4. **YOLO11n** (`yolo11` — `run_01`, 2.59M tham số, 6.5 GFLOPs)
5. **YOLOv8n** (`yolov8` — `run_01`, 3.01M tham số, 8.2 GFLOPs)
6. **Faster R-CNN MobileNetV3-FPN** (`mobilenet` — `run_01`, 19.04M tham số)

## Cách chạy (Không cần cài thêm thư viện ngoài Python chuẩn)

Mở PowerShell tại thư mục `D:\DATN2\pcb-model-comparison` và chạy:

```powershell
python server.py --open
```

Hoặc chỉ định thư mục `PCB_runs` và cổng tùy chọn:

```powershell
python server.py --runs-dir "D:\DATN2\PCB_runs" --port 8088 --open
```

Truy cập trình duyệt tại: `http://127.0.0.1:8088`

- Mặc định ứng dụng mở chế độ **`all` (`Tổng hợp 6 mô hình (run_01 + run_02)`)**, đồng thời cho phép chuyển đổi tức thì trên thanh công cụ sang:
  - **`run_01` (`4 mô hình cơ sở`)**: `ResNet50-FPN`, `YOLO11n`, `YOLOv8n`, `MobileNetV3-FPN`.
  - **`run_02` (`3 phiên bản YOLO11 (n / s / m)`)**: đặt `YOLO11m` & `YOLO11s` (`run_02`) cạnh `YOLO11n` (`run_01`) trên lưới 3 cột cân đối để đối chiếu trực tiếp quy mô `Nano → Small → Medium` trong cùng họ kiến trúc YOLO11.

## Cấu trúc dự án

```text
pcb-model-comparison/
├── server.py           # HTTP server & trình hợp nhất dữ liệu động từ PCB_runs (chỉ dùng thư viện chuẩn Python)
├── README.md           # Hướng dẫn sử dụng
└── web/
    ├── index.html      # Giao diện dashboard đánh giá đa mô hình (6 / 4 / 2 mô hình thích ứng)
    ├── styles.css      # Thiết kế Precision AOI, lưới thẻ thích ứng :has() (3×2 / 2×2 / 2×1), Light/Dark mode
    ├── app.js          # Biểu đồ SVG tương tác, bảng sắp xếp, ma trận quyết định, Lightbox
    └── data/
        └── run_01.json # Bản sao dữ liệu tĩnh dự phòng tổng hợp đủ 6 mô hình
```

## Tính năng chính

- **Chuyển đổi chế độ xem linh hoạt**:
  - Đợt chạy: **Tổng hợp 6 mô hình (`all`)**, **`run_01` (4 mô hình cơ sở)**, **`run_02` (3 phiên bản họ YOLO11: `n / s / m`)**.
  - Tập đánh giá: **Tập Test (`1.025` ảnh độc lập)** / **Tập Val (`1.026` ảnh kiểm định)** cập nhật đồng bộ toàn bộ thẻ KPI, bảng và biểu đồ.
- **Lưới thẻ KPI thích ứng & Nhãn nguồn**: Hiển thị cân đối `3×2` cho 6 mô hình, `3×1` (3 cột) cho 3 mô hình họ YOLO11 ở `run_02`, và `2×2` cho 4 mô hình ở `run_01`, kèm huy hiệu đợt chạy nguồn (`run_01` / `run_02`) và ghi chú trạng thái checkpoint (ví dụ `Ep 25/30 EMA` cho `YOLO11m`).
- **Bảng tổng hợp sắp xếp động & Xuất CSV**: Sắp xếp theo mọi cột chỉ số (`mAP@50:95`, `mAP@50`, `mAP@75`, `mAR@1/10/100`, `Val–Test Gap`, thời gian train, dung lượng `best.pt`) với cột tên mô hình cố định khi cuộn ngang.
- **Ma trận chấm điểm đa tiêu chí**: Thanh trượt tùy chỉnh trọng số trực tiếp và 3 cấu hình mẫu (*Cân bằng AOI*, *Ưu tiên Độ chính xác*, *Triển khai Edge/Nhẹ*).
- **Hệ thống biểu đồ SVG tương tác**:
  - Cột nhóm 6 chỉ số COCO chính.
  - Biểu đồ Pareto (Độ chính xác vs Thời gian huấn luyện / Dung lượng `best.pt` thang log) với thuật toán đặt nhãn chống chồng lấp tự động.
  - Biểu đồ Radar 6 trục có nút bật/tắt từng mô hình.
- **Phân tích sâu 9 lớp lỗi PCB** (`SH, SP, SC, OP, MB, HB, CS, CFO, BMFO`): Thống kê số lớp dẫn đầu, biểu đồ cột nhóm 6 mô hình × 9 lớp, và bản đồ nhiệt (Heatmap `6 × 9`) động.
- **Động học huấn luyện 30 epoch**: Đường cong `Val mAP@50:95`, `Val mAP@50`, `Loss chuẩn hóa`, và `Thời gian tích lũy` với crosshair tra cứu chính xác theo số `epoch` (hỗ trợ mượt mà các mô hình có độ dài lịch sử cục bộ khác nhau như `YOLO11m` Ep 1–25 vs Ep 1–30).
- **Thư viện ảnh gốc 5 tab & Lightbox**: Đối chiếu trực tiếp từ `fit/` và `*_training/` gồm Ma trận nhầm lẫn, Đường cong PR & F1, Dự đoán tập Val (`GT vs Pred`), Batch huấn luyện Mosaic (`train_batch0..2.jpg`) vs Tắt Mosaic (`train_batch20520/20522.jpg`), và Phân bố nhãn (`labels.jpg`).
