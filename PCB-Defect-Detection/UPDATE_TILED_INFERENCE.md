# Yêu cầu cập nhật: Phát hiện lỗi PCB bằng cách chia ảnh thành nhiều vùng (Tiled Inference)

## 1. Bối cảnh và phạm vi

Dự án **PCB Defect Detection** đã có ứng dụng demo hoạt động và mô hình YOLO11s đã huấn luyện (`best.pt`). Đây là **yêu cầu cập nhật tính năng cho ứng dụng hiện có**, không phải yêu cầu tạo ứng dụng mới.

**Chỉ bổ sung khả năng chia ảnh PCB lớn/thấy toàn bảng mạch thành nhiều vùng nhỏ để chạy nhận diện và ghép kết quả về ảnh gốc.** Không viết lại giao diện, không thay đổi workflow cũ, không thay model, không train lại và không viết lại README ngoài trường hợp cần bổ sung hướng dẫn rất ngắn về tính năng mới.

Trước khi sửa, hãy đọc source code, xác định luồng upload ảnh → YOLO inference → vẽ bounding box → thống kê kết quả và **tái sử dụng** các hàm, cấu hình, model loader, thành phần giao diện đang có.

## 2. Chức năng cần bổ sung

### 2.1. Hai chế độ nhận diện

- Giữ nguyên **Nhận diện thông thường** (toàn ảnh), làm chế độ mặc định để không ảnh hưởng hành vi hiện tại.
- Thêm **Nhận diện chia vùng (Tiled Inference)** trong giao diện hiện có, chẳng hạn qua checkbox hoặc lựa chọn chế độ.
- Ở chế độ chia vùng, cung cấp thiết lập kích thước tile (mặc định **640 × 640 px**) và độ chồng lấn (mặc định **20%**; có thể tùy chỉnh trong khoảng hợp lý, ví dụ 0–40%).
- Dùng lại slider **confidence** hiện có; không tạo ngưỡng riêng gây nhầm lẫn.
- Không áp dụng chia vùng khi không cần thiết (ví dụ ảnh rất nhỏ), hoặc xử lý được tile duy nhất mà không lỗi.

### 2.2. Quy trình xử lý ảnh

1. Nhận ảnh PCB gốc từ chức năng upload hiện có và giữ nguyên kích thước gốc.
2. Tạo các tile có chồng lấn; **bao phủ đủ các mép phải và mép dưới**, không bỏ sót vùng nào. Nếu tile nằm sát biên, xử lý phần còn lại bằng crop/padding hợp lý; không làm sai tọa độ ảnh gốc.
3. Chạy mô hình YOLO11s đang có trên từng tile. Tôn trọng ngưỡng confidence và các tham số suy luận đang dùng.
4. Chuyển bounding box từ tọa độ tile về **tọa độ tuyệt đối của ảnh gốc** bằng offset x/y; cắt box trong giới hạn kích thước ảnh.
5. Gộp tất cả dự đoán và **loại các box trùng lặp do vùng chồng lấn** bằng NMS theo từng lớp (class-aware NMS), ví dụ IoU 0.5. Không gộp nhầm các lớp lỗi khác nhau.
6. Vẽ tất cả kết quả **lên ảnh gốc toàn phần**, kèm tên loại lỗi và confidence như ứng dụng hiện tại; không chỉ trả từng ảnh tile rời.
7. Tính lại **tổng số lỗi và số lỗi theo từng lớp từ danh sách sau NMS** để không đếm đôi.
8. Cho phép tải ảnh kết quả bằng cơ chế download hiện có nếu ứng dụng đang hỗ trợ.

### 2.3. Trải nghiệm giao diện

- Chỉ thêm phần điều khiển tối thiểu vào màn hình hiện tại; không thiết kế lại toàn bộ app.
- Hiển thị thông tin xử lý hữu ích: kích thước ảnh gốc, số tile đã xử lý, số lỗi cuối cùng (sau NMS).
- Nếu cần thời gian lâu, hiển thị tiến độ xử lý; không khiến người dùng tưởng ứng dụng bị treo.
- Nếu ảnh quá lớn hoặc không hợp lệ, thông báo lỗi rõ ràng và không làm app crash.
- Giữ màu sắc, kiểu nhãn, cách đếm và các chức năng khác đồng nhất với app đang có.

## 3. Yêu cầu kỹ thuật

- Ưu tiên tận dụng **Ultralytics YOLO**, `PIL`, `numpy`, `OpenCV` hoặc các thư viện **đã có trong dự án**; chỉ thêm dependency khi thực sự cần thiết.
- Dùng lại `best.pt` và tên lớp từ `model.names`; không hard-code hay đổi thứ tự các nhãn.
- Nên tách xử lý chia tile, đổi tọa độ, và NMS thành các hàm rõ ràng để dễ kiểm thử.
- Xử lý ảnh theo từng tile hoặc các batch nhỏ, tránh giữ toàn bộ tile độ phân giải lớn trong RAM/GPU cùng lúc.
- Đảm bảo đúng thứ tự kênh RGB/BGR khi đưa ảnh vào model và khi hiển thị.
- Không thay đổi bất kỳ cấu trúc dataset hoặc quy trình training nào.
- Cách chia vùng chỉ cải thiện khả năng nhìn thấy lỗi nhỏ khi ảnh gốc có đủ chi tiết; **không đảm bảo nhận diện tốt PCB đã gắn linh kiện** nếu mô hình chưa được huấn luyện trên loại ảnh đó.

## 4. Tiêu chí nghiệm thu

- [ ] Chế độ bình thường vẫn hoạt động y như trước.
- [ ] Có thể bật chế độ chia vùng từ giao diện hiện có.
- [ ] Ảnh lớn được chia đủ vùng, không mất mép ảnh.
- [ ] Các box được vẽ đúng vị trí trên **ảnh gốc**, kể cả tile ở mép phải/dưới.
- [ ] Một lỗi nằm trên vùng giao nhau không bị đếm lặp do các tile.
- [ ] Confidence trên giao diện vẫn điều khiển các dự đoán.
- [ ] Số lỗi thống kê khớp với số box sau NMS.
- [ ] Ảnh nhỏ, ảnh không có lỗi và ảnh có nhiều lỗi đều xử lý ổn định.
- [ ] Không phát sinh lỗi khi người dùng chuyển qua lại giữa hai chế độ.
- [ ] Có thể chạy ứng dụng bằng lệnh/qui trình hiện tại, không cần thiết lập một project mới.

## 5. Yêu cầu đối với Codex CLI

1. Đọc source code thực tế trong thư mục dự án và tìm đúng file/hàm cần sửa.
2. **Triển khai trực tiếp tính năng Tiled Inference** vào app hiện có theo các tiêu chí trên; không chỉ đề xuất ý tưởng.
3. Chỉ sửa những file cần thiết cho tính năng này (kể cả dependency hoặc test nếu cần). Không refactor lan rộng, không ghi đè các tính năng đã hoạt động.
4. Kiểm tra bằng các test đơn vị hoặc ví dụ tự tạo cho phần chia tile, chuyển tọa độ và loại box trùng; chạy các bước kiểm tra khả thi trong môi trường hiện có.
5. Kết thúc, báo cáo ngắn gọn bằng tiếng Việt: file đã sửa, thay đổi chính, cách bật tính năng, cách chạy thử, và các giới hạn còn tồn tại.

**Lưu ý:** Đọc yêu cầu này như một bản cập nhật tính năng, không phải yêu cầu tạo mới hoặc thay thế toàn bộ ứng dụng.
