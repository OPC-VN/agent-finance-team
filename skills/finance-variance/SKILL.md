---
name: finance-variance
description: "Prepare a draft budget variance memo from a synthetic finance fixture. Use when comparing actuals to budget for the same period, currency and unit, or investigating a missing or incomparable figure."
license: MIT
compatibility: "Python 3.11 or newer and access to the finance_team package. Use a local workspace."
metadata:
  author: "Agent Finance Team"
  pack: "agent-finance-team"
  version: "0.3.0"
  when_to_use: "Compare actuals against budget and draft a memo for review."
  not_for: "Trade recommendations, trade orders, or approval of financial reports."
---

# So thực tế với ngân sách

Giữ đầu ra ở trạng thái `needs_review` để người phụ trách rà soát. Không đưa khuyến nghị mua bán hoặc tạo lệnh giao dịch. Dữ liệu thật chỉ ở trạm tài chính, ngoài vùng mã nguồn. Lệnh minh họa dùng dữ kiện giả.

1. Chọn tệp JSON theo lược đồ `finance_fixture_v1`. Ghi ngày chốt số liệu trong `as_of` và mã nguồn đối chiếu trong `evidence_id`. Xác định kỳ, tiền tệ và đơn vị riêng cho từng số. Giữ giá trị thiếu ở dạng `null`.
2. Chạy lệnh từ gốc bản sao mã nguồn. Ví dụ dùng `tests/fixtures/valid.json`. Đặt `$demo` thành đường dẫn tuyệt đối tới thư mục thử nghiệm cục bộ đã có trong trạm, và chọn tên memo chưa tồn tại.

   ```powershell
   python -m finance_team tests/fixtures/valid.json (Join-Path $demo 'variance.md')
   ```

3. Mở memo và đối chiếu dấu của phép tính thực tế trừ ngân sách. Ví dụ giả lập cho kết quả 20 đồng từ 120 đồng thực tế và 100 đồng ngân sách. Diễn giải dấu theo loại khoản mục và căn cứ của người phụ trách. Khi lệch kỳ, tiền tệ, đơn vị hoặc thiếu số, giữ kết quả `unknown` và ghi nguyên nhân cần xác minh.
4. Bàn giao memo kèm nguồn, kỳ, thời điểm biết số liệu, đơn vị, giả định và các câu hỏi cần người phụ trách trả lời. Khi lệnh báo lỗi, kiểm tra tệp hợp lệ và đường ghi mới trước khi chạy lại.
