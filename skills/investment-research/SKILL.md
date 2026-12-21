---
name: investment-research
description: "Summarize synthetic fund research and offline closing-price metrics. Use when reviewing a dated snapshot, a fund rule flag, period price change or maximum drawdown."
license: MIT
compatibility: "Python 3.11 or newer on Windows, with access to the finance_team package and a local workspace."
metadata:
  author: "Agent Finance Team"
  pack: "agent-finance-team"
  version: "0.3.0"
  when_to_use: "Run synthetic offline fund and price research for human review."
  not_for: "Trade recommendations, trade orders, live market data, or model forecasts."
---

# Nghiên cứu quỹ và chỉ số giá ngoại tuyến

Giữ mọi báo cáo ở trạng thái `needs_review`. Không khuyến nghị mua bán, tạo lệnh giao dịch hoặc chuyển tiền. Dữ liệu thật chỉ ở trạm tài chính. Hai lệnh dưới đây dùng dữ kiện giả.

1. Chọn bản chụp phù hợp với câu hỏi. Với quỹ, kiểm mã tài sản, nguồn, tiền tệ và thời điểm chốt. Với chỉ số giá, kiểm đơn vị giá, thời điểm đóng cửa, thời điểm dữ liệu có thể sử dụng và khoảng trống quan sát. Giữ nguyên những giới hạn ghi trong nguồn.
2. Chạy một hoặc cả hai lệnh từ gốc bản sao mã nguồn. Trên Windows, đặt `$demo` thành đường dẫn tuyệt đối đến thư mục thử nghiệm cục bộ đã có trong trạm. Dùng tên lượt chạy chưa tồn tại.

   ```powershell
   python -m finance_team.fund_research --input tests/fixtures/snapshot.json --workspace $demo --run-name fund-demo
   python -m finance_team.offline_price_metrics --input tests/fixtures/synthetic-price-metrics.json --workspace $demo --run-name price-demo
   ```

3. Với quỹ, đọc `report.json` và `manifest.json`. Ghi rõ cờ rủi ro đến từ quy tắc xác định. Giữ nguyên `UNKNOWN` nếu chưa đủ căn cứ về danh mục, và `unavailable` nếu không có dự báo.
4. Với chỉ số giá, đọc `price-metrics.json` và `price-metrics.manifest.json`. Đối chiếu hai mốc giá và số quan sát. Các tỷ lệ dựa trên giá đóng cửa đã cung cấp. Giữ ghi chú về khoảng trống và lịch giao dịch chưa được kiểm chứng.
5. Bàn giao báo cáo cùng tệp kê khai của lượt chạy. Nêu nguồn, đơn vị, mốc dữ liệu được biết và giới hạn. Nếu lệnh thất bại, kiểm tra lược đồ, đường dẫn cục bộ và tên lượt chạy trước khi chạy lại.
