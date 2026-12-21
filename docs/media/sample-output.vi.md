---
opcos_id: agent-finance-team
area: plugins
kind: reference
index: "40"
links: [sample-output.md, ../../GUIDE.vi.md]
cloud: git
title: Synthetic finance demo output in Vietnamese
status: active
---

# Đầu ra tài chính và đầu tư trên dữ kiện giả

[English](sample-output.md)

Các kết quả dưới đây được tạo bằng ba lệnh trong hướng dẫn. Công ty, tài sản và số liệu đều là giả. Mỗi báo cáo hoặc bản ghi nhớ có trạng thái bản nháp `needs_review`. [Chạy lại ví dụ](../../GUIDE.vi.md#chạy-ví-dụ-trên-dữ-kiện-giả)

| Đầu ra | Kết quả trích | Bối cảnh và giới hạn |
| --- | --- | --- |
| Bản ghi nhớ so ngân sách | Thực tế 120,00 đồng, ngân sách 100,00 đồng, chênh lệch 20,00 đồng. Phép tính có trạng thái `available`. | Hai số cùng kỳ và cùng đơn vị. Mã căn cứ `finance-1`, kỳ 2026, ngày chốt 07/11/2026. [Đầu vào tài chính giả](../../tests/fixtures/valid.json) |
| Báo cáo nghiên cứu quỹ | Tỷ lệ sinh lời `0.1`, rủi ro `BREACH`, yêu cầu đầu tư `REVIEW_REQUIRED`, tuân thủ danh mục `UNKNOWN`, dự báo `unavailable`. | Áp quy tắc xác định lên bản chụp `synthetic-fixture` của `SYNTH-01`, chốt lúc 12:00 UTC ngày 07/11/2026. Giá đóng cửa trước được quan sát và có thể sử dụng lúc 10:00 UTC, giá đóng cửa gần nhất lúc 11:00 UTC cùng ngày. Báo cáo có cờ khối lượng bằng 0. [Đầu vào quỹ giả](../../tests/fixtures/snapshot.json) |
| Báo cáo chỉ số giá đóng cửa | Giá tăng 10% từ 100 lên 110 đồng. Mức sụt giảm tối đa là −25%, từ 120 xuống 90 đồng. | Bốn mốc đóng cửa, ba khoảng trống quan sát. Giá đóng cửa cuối lúc 08:00 UTC ngày 10/12/2026, dữ liệu có thể sử dụng muộn nhất lúc 08:05 UTC cùng ngày. Lịch giao dịch chưa được xác minh. [Đầu vào giá giả](../../tests/fixtures/synthetic-price-metrics.json) |

Kết quả phản ánh các số liệu đã cung cấp và kết quả đối chiếu quy tắc. Báo cáo không khuyến nghị mua bán và lệnh minh họa không đặt lệnh giao dịch.

