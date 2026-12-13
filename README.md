<p align="center"><img src="assets/logo-full.png" alt="Vid Plus" width="460"></p>

<p align="center"><b>Cắt, ghép video & AI Highlight cho TikTok, Reels, Shorts</b><br>
Ghép siêu tốc · Tách hàng loạt · AI tự cắt highlight · Biến đổi video · Nhạc nền · Tự động cập nhật</p>

---

## Tải về & cài đặt

1. Vào mục **[Releases](../../releases/latest)** → tải `VidPlus_Setup_x.y.z.exe`.
2. Bấm đúp → **Tiếp** → **Cài đặt**. Không cần quyền Admin, không cần cài thêm FFmpeg hay Python.
   Windows báo *"Windows protected your PC"* → **More info** → **Run anyway**.
3. Mở **Vid Plus** trên Desktop → trang **Bản quyền** → mua key qua Telegram **@mmoappstore_bot** → kích hoạt.

Các bản sau tự cập nhật trong app (kiểm tra SHA-256 trước khi cài). Dữ liệu và bản quyền nằm ở `%LOCALAPPDATA%\VidPlus`, cài đè / gỡ cài đặt không mất.

## Tính năng

| Nhóm | Tính năng |
|---|---|
| **Ghép video** | Ghép siêu tốc không render lại · tự đồng bộ khi khác định dạng · chia nhóm (mỗi N video, theo thư mục, theo tên) · đổi khung 9:16 / 16:9 / 1:1 |
| **Tách video** | Chia đều N đoạn · theo thời lượng · theo mốc thời gian · cắt chính xác từng giây · hàng loạt |
| **AI Highlight** | Gemini / GPT tự chọn đoạn hay · chọn thời lượng · kết thúc *gây tò mò* hoặc *xem trọn* · khung 9:16 · AI viết tiêu đề + caption |
| **Biến đổi video** | Ảnh chìm (mặc định 3%) · logo chạy quanh màn hình · lật, xoay, co kéo, nghiêng · khung & tỉ lệ · nhạc nền tự lặp, cắt vừa khít |
| **Hiệu năng** | 1–30 luồng chạy cùng lúc · tăng tốc GPU NVIDIA / Intel / AMD |

## Chạy từ mã nguồn (nhà phát triển)

```powershell
py -3 -m venv .venv
.venv\Scripts\pip install -r requirements.txt
.venv\Scripts\python main.py
```

Cần `ffmpeg.exe` và `ffprobe.exe` trong thư mục `bin\` (hoặc trong PATH).

Đóng gói: bấm đúp `Tao_file_EXE.bat` (ra `dist\VidPlus`) rồi `Tao_file_Setup.bat` (ra `Ban_gui_khach\VidPlus_Setup_x.y.z.exe` + `SHA256SUMS.txt`).
Phát hành: tạo Release tag `vX.Y.Z`, đính kèm file Setup và `SHA256SUMS.txt` – app của khách sẽ tự cập nhật.

© Việt Theo AI
