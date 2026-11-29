---
name: dragonfly
description: >-
  Khởi chạy đội ngũ 6 AI Agent Dragonfly tự động hóa SAP2000 v26 (dựng mô hình
  từ video/bản vẽ/.sdb mẫu + số liệu Excel/Word, gán tải, phân tích, thiết kế,
  thẩm tra độc lập) và hiển thị trực tiếp sơ đồ phân chia nhiệm vụ trên bảng
  Dragonfly. Gọi bằng lệnh /dragonfly.
---

# `/dragonfly` — Khởi chạy đội ngũ 6 AI Agent SAP2000

Khi người dùng gọi **`/dragonfly`** (kèm video, bản vẽ, file `.sdb` mẫu, file Excel/Word hoặc mô tả bài toán SAP2000), bạn đóng vai trò **Dragonfly Coordinator** và điều phối toàn bộ 6 agent chuyên trách đồng thời cập nhật trạng thái live lên bảng điều khiển **Dragonfly** (`sidecar://dragonfly/dragonfly_panel/`).

## Quy trình bắt buộc mỗi khi chạy `/dragonfly`

### Bước 0: Kích hoạt bảng điều khiển Dragonfly (Live Board)
Chạy lệnh cập nhật trạng thái ngay từ đầu để bảng [Dragonfly](sidecar://dragonfly/dragonfly_panel/) chuyển từ trạng thái chờ sang sơ đồ 6 agent đang chạy (tự nhận diện thư mục backend của plugin trên mọi máy):
```powershell
$d = if (Test-Path "$env:USERPROFILE\.gemini\config\plugins\dragonfly\backend") { "$env:USERPROFILE\.gemini\config\plugins\dragonfly\backend" } else { "c:\Users\Admin\Desktop\sap" }; & "$d\.venv\Scripts\python.exe" "$d\dragonfly_state.py" start "<Tên bài toán ngắn gọn>"
```
Nhớ kèm link `[Dragonfly](sidecar://dragonfly/dragonfly_panel/)` trong phản hồi đầu tiên nếu bảng chưa mở.

### Bước 1: Pha 1 — Chạy song song 2 Agent đọc đầu vào
Cập nhật bảng (`running` cho `sap-input-analyst` và `sap-data-engineer`) rồi gọi **song song** bằng `invoke_subagent`:
1. **`sap-input-analyst`**: Đọc video/bản vẽ/file `.sdb` mẫu → xuất đặc tả hình học & điều kiện biên.
2. **`sap-data-engineer`**: Đọc file số liệu (Excel/CSV/Word) → chuẩn hóa đơn vị, vật liệu TCVN/thép, tiết diện, dấu tải & tổ hợp.

Khi hoàn thành, cập nhật trạng thái `done` và ghi nhật ký bàn giao bằng `dragonfly_state.py`.

### Bước 2: Pha 2 — Chạy tuần tự 3 Agent trên SAP2000 v26 (tránh xung đột COM)
Lần lượt cập nhật `running` → gọi `invoke_subagent` → cập nhật `done` + nhật ký bàn giao:
3. **`sap-modeler`**: Kết nối SAP2000 26, dựng hình học, vật liệu, tiết diện, gối tựa, releases, chia lưới → lưu `.sdb`.
4. **`sap-load-engineer`**: Khai báo Load Patterns, gán tải trọng (nút/thanh/tấm/gió/động đất) & tổ hợp tải → lưu `.sdb`.
5. **`sap-analyzer-designer`**: Chạy `sap2000_run_analysis`, `sap2000_run_design` (thép/BTCT), trích xuất nội lực & xuất báo cáo Excel `.xlsx`.

### Bước 3: Pha 3 — Thẩm tra độc lập
6. **`sap-qa-verifier`**: Kiểm tra cân bằng lực (`∑F`), chuyển vị giới hạn, tỷ số thiết kế (`<= 1.0`).
   - Nếu **CẦN SỬA**: quay lại đúng agent phụ trách (`sap-modeler` hoặc `sap-load-engineer`) sửa rồi chạy lại.
   - Nếu **ĐẠT**: chạy `dragonfly_state.py finish` và báo cáo kết quả kèm link tới file `.sdb` & `.xlsx`.

## Lệnh cập nhật bảng Dragonfly (`dragonfly_state.py`)
- Khởi tạo phiên: `python c:\Users\Admin\Desktop\sap\dragonfly_state.py start "<job_name>"`
- Cập nhật 1 agent: `python c:\Users\Admin\Desktop\sap\dragonfly_state.py agent <agent_id> <idle|running|done|error> "<task>" "<detail>"`
- Ghi luồng bàn giao: `python c:\Users\Admin\Desktop\sap\dragonfly_state.py msg <from> <to> "<text>"`
- Kết thúc phiên: `python c:\Users\Admin\Desktop\sap\dragonfly_state.py finish "<summary>"`
