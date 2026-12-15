# Nhật ký thay đổi – Vid Plus

## 1.2.2 – 15/12/2026
- **Xoá sạch dấu vết file gốc** (Cài đặt → Xuất video, bật sẵn): mọi video xuất ra từ Ghép, Tách, AI Highlight, Biến đổi đều bị xoá tiêu đề, tác giả, bình luận, vị trí GPS, thiết bị, chapter, track phụ, tên phần mềm/encoder gốc và gói thông tin SEI trong luồng hình; âm thanh chép nguyên được mã hoá lại để xoá chữ ký encoder. Ngày tạo đặt lại = thời điểm xuất.
- Tuỳ chọn **Đặt tên file đầu ra mới**: tên dạng `VP_ngày_mãngẫunhiên` (vẫn giữ `_part01`, `_HL01`… để đúng thứ tự), không lộ tên file gốc.

## 1.2.1 – 15/12/2026
- **Sửa: Tách video + hiệu ứng** – mỗi đoạn được cắt và thêm hiệu ứng trong 1 lần, các đoạn chạy song song theo số luồng (trước đây tách hết đoạn thô rồi mới thêm hiệu ứng lần lượt từng đoạn, nên thư mục kết quả có rất nhiều đoạn chưa có hiệu ứng trong lúc chờ). Điểm cắt luôn chính xác.
- Ghép / AI Highlight: file tạm chưa có hiệu ứng nằm trong thư mục ẩn `.vidplus_tmp`, không lẫn với kết quả.

## 1.2.0 – 14/12/2026
- **Ghép, Tách, AI Highlight** có thêm ô **Áp dụng hiệu ứng**: dùng chung thiết lập của trang Biến đổi video (ảnh chìm, logo chạy, nhạc nền, khung & tỉ lệ, lật / xoay / co kéo / nghiêng). Mỗi trang bật / tắt riêng.

## 1.1.0 – 13/12/2026
- **Biến đổi video hàng loạt** (trang mới):
  - Ảnh chìm phủ toàn khung, chỉnh độ đậm (mặc định 3%).
  - Logo chạy quanh màn hình, chạm cạnh nảy lại; chỉnh tốc độ (mặc định 10), cỡ, độ đậm; mỗi video xuất phát ở vị trí khác nhau.
  - Lật ngang / dọc, xoay, co kéo ngang / dọc, nghiêng; tự phóng nhẹ để không lộ góc đen.
  - Khung & tỉ lệ đầu ra (tự động theo video, 9:16, 16:9, 1:1, 4:5, 3:4, 4:3), nền mờ / viền đen / cắt đầy, chèn ảnh khung PNG.
  - Nhạc nền cho tất cả video: tự cắt vừa khít, nhạc ngắn tự lặp, chỉnh âm lượng (mặc định 15%), nhiều bài chọn ngẫu nhiên, to dần / nhỏ dần.
  - Xem trước khung hình trước khi chạy.
- **Số luồng** chạy cùng lúc cho mọi trang: mặc định 5, tối đa 30. GPU tối đa 5 phiên, luồng dư tự chạy CPU.
- **Tự động cập nhật** từ GitHub Releases, kiểm tra SHA-256 trước khi cài, cài xong tự mở lại.

## 1.0.1 – 24/11/2026
- AI Highlight (GPT): cổng API không có model nghe lời thoại thì vẫn chạy bằng khung hình; thêm lựa chọn `none`.
- Báo lỗi rõ ràng khi AI phân tích thất bại.

## 1.0.0 – 24/11/2026
- Bản đầu tiên: Ghép video, Tách video, AI Highlight (Gemini / GPT), bản quyền qua bot @mmoappstore_bot.
