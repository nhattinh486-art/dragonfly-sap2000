# Dragonfly — SAP2000 Multi-Agent Automation Plugin

Plugin **Dragonfly** đóng gói trọn bộ **Skill điều phối** và **6 AI Agent chuyên trách** cho quy trình tự động hóa kết cấu trên **SAP2000 v26** (kết nối qua MCP server `sap2000` độc lập).

## Đội ngũ 6 Agent chuyên trách
1. `sap-input-analyst`: Phân tích video hướng dẫn, bản vẽ PDF/ảnh hoặc file mẫu `.sdb`.
2. `sap-data-engineer`: Đọc bảng tính Excel/CSV/Word, chuẩn hóa đơn vị, vật liệu TCVN/thép, tiết diện và tải trọng.
3. `sap-modeler`: Dựng hình học (nút, thanh, tấm, gối tựa, releases, mesh) trong SAP2000 26.
4. `sap-load-engineer`: Gán Load Patterns, tải trọng (nút, thanh, tấm, gió/động đất) và Load Combinations.
5. `sap-analyzer-designer`: Chạy phân tích (`Run Analysis`), thiết kế thép/BTCT (`Design Check`) và xuất Excel.
6. `sap-qa-verifier`: Thẩm tra độc lập cân bằng lực, chuyển vị giới hạn và tỷ số thiết kế.
