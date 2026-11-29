# Dragonfly — SAP2000 Multi-Agent Automation Plugin (Antigravity)

**Dragonfly** là bộ plugin + MCP Server kết nối trực tiếp **Antigravity ↔ SAP2000 (mọi phiên bản v15/v16 – v26+)** thông qua đội ngũ **6 AI Agent chuyên trách** và bảng điều khiển trực quan có **sơ đồ phân chia nhiệm vụ trực tiếp** (giống Swarm).

## Tính năng nổi bật
- **Tương thích mọi phiên bản SAP2000 (v15–v26+, 64-bit & 32-bit)**: Tự động dò SAP2000 trong `Program Files`, `Program Files (x86)`, ổ `D:\`, Windows Registry hoặc biến môi trường `SAP2000_PATH`, kèm fallback OAPI cho cả bản mới và bản cũ.
- **Đầu vào đa dạng**: Video hướng dẫn (`.mp4`/`.mov`), bản vẽ (`.pdf`/`.png`/`.jpg`), file mẫu `.sdb` có sẵn, kèm bảng số liệu tính toán (`.xlsx`, `.csv`, `.docx`).
- **Đội ngũ 6 AI Agent chuyên trách** (kích hoạt bằng lệnh `/dragonfly`):
  1. `sap-input-analyst` — Phân tích video, bản vẽ, file `.sdb` mẫu *(Pha 1 · Song song)*
  2. `sap-data-engineer` — Đọc Excel/Word/CSV & chuẩn hóa đơn vị, vật liệu TCVN/thép, tiết diện, dấu tải *(Pha 1 · Song song)*
  3. `sap-modeler` — Dựng hình học, vật liệu, tiết diện, gối tựa, releases, chia lưới *(Pha 2.1 · Tuần tự)*
  4. `sap-load-engineer` — Khai báo Load Patterns, gán tải nút/thanh/tấm/gió/động đất & tổ hợp *(Pha 2.2 · Tuần tự)*
  5. `sap-analyzer-designer` — Chạy phân tích (`Run Analysis`), thiết kế thép/BTCT (`Design Check`) & xuất báo cáo Excel nhiều sheet *(Pha 2.3 · Tuần tự)*
  6. `sap-qa-verifier` — Thẩm tra độc lập cân bằng lực `∑F`, chuyển vị giới hạn & tỷ số thiết kế *(Pha 3 · Thẩm tra)*
- **Bảng điều khiển Dragonfly UI Panel**: Hiện trong menu `Plugins → Dragonfly` với sơ đồ phân chia nhiệm vụ SVG live, luồng bàn giao và danh sách file `.sdb` / `.xlsx`.

---

## Cài đặt nhanh trên máy Windows khác (1-Click)

### Yêu cầu
- Windows 10/11 có cài **SAP2000** (bất kỳ phiên bản nào từ v15 đến v26+)
- **Python 3.10+** (tick *Add Python to PATH* khi cài)
- **Node.js 18+** (cho bảng giao diện UI Panel)
- **Antigravity**

### Cách 1: Tải về & bấm đúp `install.bat`
```powershell
git clone https://github.com/nhattinh486-art/dragonfly-sap2000.git
cd dragonfly-sap2000
.\install.bat
```
*(Hoặc giải nén file ZIP từ GitHub rồi bấm đúp vào `install.bat`.)*

### Cách 2: Chạy bằng PowerShell
```powershell
powershell -ExecutionPolicy Bypass -File .\install.ps1
```

Bộ cài đặt sẽ tự động:
1. Cài plugin **Dragonfly** (Avatar, 6 Agents, Skill `/dragonfly`, UI Panel) vào `%USERPROFILE%\.gemini\config\plugins\dragonfly\`
2. Tạo môi trường ảo Python `.venv` và cài đầy đủ thư viện (`mcp`, `comtypes`, `openpyxl`, `python-docx`, `pydantic`)
3. Tự động thêm MCP Server `sap2000` vào `%USERPROFILE%\.gemini\config\mcp_config.json` (giữ nguyên các MCP khác và tự sao lưu `.bak`)
4. Kiểm tra và báo phiên bản SAP2000 đang có trên máy.

### Gỡ cài đặt
```powershell
powershell -ExecutionPolicy Bypass -File .\uninstall.ps1
```

---

## Cách sử dụng
1. Khởi động lại Antigravity (hoặc reload MCP Servers).
2. Mở bảng điều khiển: **Plugins → Dragonfly**.
3. Trong khung chat, gõ **`/dragonfly`** kèm video/bản vẽ/file `.sdb` mẫu + file Excel số liệu và yêu cầu của bạn!
