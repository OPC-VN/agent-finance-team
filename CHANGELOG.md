# Nhật ký thay đổi

## 0.3.0

- báo cáo quỹ giữ thời điểm quan sát và thời điểm dữ liệu được biết
- Hợp nhất từ hai repo phụ trách tài chính doanh nghiệp và nghiên cứu đầu tư. Ba lệnh hiện dùng chung gói `finance_team`.
- Bổ sung hai skill cho báo cáo chênh lệch ngân sách và nghiên cứu quỹ, chỉ số giá ngoại tuyến trên dữ kiện giả. Đầu ra giữ trạng thái `needs_review` để người phụ trách rà soát.
- Dùng chung cấu hình trạm tài chính. Hai biến trạm cũ vẫn được phân giải để người dùng có thể chuyển dần sang `WS_AGENT_FINANCE_TEAM`.
