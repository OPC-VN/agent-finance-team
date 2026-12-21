---
opcos_id: agent-finance-team
area: plugins
kind: entry
index: "40"
links: [README.md, GUIDE.vi.md]
cloud: git
title: Agent Finance Team
---

# Agent Finance Team

![Biểu đồ chênh lệch ngân sách bên cạnh đường giá đóng cửa ngoại tuyến](docs/media/hero.svg)

**Bản 0.3.0** · [English](README.md)

## Tính năng

So số thực tế với ngân sách của cùng kỳ, tiền tệ và đơn vị. Hai lệnh đầu tư dùng bản chụp giả để minh họa quy tắc nghiên cứu quỹ, biến động giá và mức sụt giảm tối đa.

## Cài đặt

Dùng Python từ bản 3.11 và chạy lệnh tại gốc bản sao repo. Hai lệnh đầu tư cần Windows và một thư mục làm việc cục bộ. [Hướng dẫn cài đặt](GUIDE.vi.md)

### Cài riêng

Mở thư mục gốc của bản sao để chạy lệnh từ mã nguồn. Dùng `claude --plugin-dir .` để nạp skill vào Claude Code. Tệp khai báo plugin cho Codex nằm ở `.codex-plugin/plugin.json`.

### Cài cùng OpcOS

Dùng bản sao ở `plugins/agent-finance-team` và trạm tài chính do OpcOS phân giải. Trong lúc máy chưa cập nhật bản đồ trạm, đặt `WS_AGENT_FINANCE_TEAM` tới đường dẫn tuyệt đối của trạm cục bộ.

## Cách dùng

Bắt đầu với dữ kiện giả có sẵn. Chọn chỗ ghi mới trong trạm tài chính và rà nguồn, đơn vị, thời điểm cùng giới hạn của kết quả. Giữ dữ liệu thật tại trạm và giữ bản nháp ở trạng thái `needs_review` để người phụ trách rà soát.

## Skill và lệnh

Dùng [finance-variance](skills/finance-variance/SKILL.md) để so chênh lệch ngân sách. Dùng [investment-research](skills/investment-research/SKILL.md) để nghiên cứu quỹ và chỉ số giá. Ba lệnh dùng chung một gói Python theo bảng dưới đây.

| Lệnh cũ | Lệnh mới |
| --- | --- |
| `python -m finance_legal` | `python -m finance_team` |
| `python -m fund_research` | `python -m finance_team.fund_research` |
| `python -m offline_price_metrics` | `python -m finance_team.offline_price_metrics` |

## Ví dụ

Ví dụ chạy cả ba lệnh trên dữ kiện giả. Kết quả gồm chênh lệch ngân sách của một công ty giả, cờ rà soát quỹ và hai chỉ số tính từ bốn mức giá đóng cửa. [Đầu ra mẫu](docs/media/sample-output.vi.md)

## Engine và model

Các lệnh dùng thư viện chuẩn của Python. Plugin không kèm bộ máy tính toán hay mô hình riêng. Báo cáo quỹ dùng quy tắc xác định và báo chưa có dự báo.

## OpcOS

Agent Finance Team thuộc hệ sinh thái OpcOS và có thể cài riêng. Bản cài riêng tự khởi tạo thư mục làm việc cục bộ. Bản dùng cùng OpcOS có thể nhận đường dẫn phòng tài chính từ bản đồ trạm đã cập nhật. [Thiết lập trạm](GUIDE.vi.md#thư-mục-tạo-khi-cài)

## Tác giả

Nguyễn Quang Đức và cộng đồng OPC Vietnam được ghi nhận cho dự án. Trang tác giả và trang GitHub cung cấp thông tin về dự án và các bản cập nhật. [Trang tác giả](https://opc-os.one) · [GitHub](https://github.com/OPC-VN)

## Giấy phép

Giấy phép MIT cho phép sử dụng, sao chép, sửa đổi và phân phối lại phần mềm. Giữ thông báo bản quyền và điều khoản cấp phép khi sao chép toàn bộ hoặc phần đáng kể của phần mềm. [Toàn văn giấy phép](LICENSE)
