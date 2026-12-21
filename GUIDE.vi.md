---
opcos_id: agent-finance-team
area: plugins
kind: guide
index: "40"
links: [GUIDE.md, docs/index.vi.md, workspace.station.json]
cloud: git
title: Agent Finance Team guide in Vietnamese
status: active
---

# Hướng dẫn Agent Finance Team

[English](GUIDE.md)

## Cài riêng

Dùng Python từ bản 3.11. Hai lệnh nghiên cứu quỹ và chỉ số giá ngoại tuyến chạy trên Windows. Nếu có sẵn bản sao Git, mở thư mục gốc của nó. Nếu chưa có, lấy bản sao bằng lệnh sau.

```powershell
git clone https://github.com/OPC-VN/agent-finance-team.git
cd agent-finance-team
```

Các lệnh chạy từ mã nguồn chỉ dùng thư viện chuẩn. Nếu muốn cài gói Python vào môi trường hiện tại, chạy `python -m pip install .`. Dùng `claude --plugin-dir .` để nạp skill vào Claude Code. Tệp khai báo plugin cho Codex là `.codex-plugin/plugin.json`. Bạn cũng có thể làm theo hướng dẫn skill ngay trong bản sao.

## Cài cùng OpcOS

Dùng bản sao dưới `plugins/agent-finance-team` trong bản cài OpcOS. Nạp bản sao đó vào nền tảng bạn dùng và chạy lệnh từ thư mục gốc. Nếu `python scripts/station_resolve.py root` không tìm thấy phòng tài chính, đặt `WS_AGENT_FINANCE_TEAM` tới đường dẫn tuyệt đối của trạm tài chính cục bộ rồi kiểm tra kết quả phân giải.

```powershell
python scripts/station_resolve.py root
python scripts/station_resolve.py slot financial_reports
```

Lệnh thứ hai cần thư mục báo cáo đã có. Khi biến trạm trỏ tới thư mục cục bộ mới, chạy `python scripts/station_resolve.py init` để khởi tạo.

## Thư mục tạo khi cài

Việc nạp plugin hoặc cài gói Python không tạo thư mục dữ liệu. Dùng trạm cục bộ có sẵn trên Windows để ghi đầu ra của hai lệnh đầu tư. Bản sao Git cài riêng có thể dùng thư mục `workspaces/` đã được Git bỏ qua. Giữ đầu vào, đầu ra và bộ nhớ đệm mô hình thật tại trạm tài chính bên ngoài bản sao mã nguồn.

| Nội dung | Cài riêng | Cài cùng OpcOS |
| --- | --- | --- |
| Vị trí trạm | Bản sao Git mặc định dùng `<repo>/workspaces/`. Đặt `WS_AGENT_FINANCE_TEAM` nếu dùng trạm ngoài bản sao hoặc bản sao thiếu dữ liệu Git. | Bộ phân giải dùng phòng tài chính mà bản đồ đã đăng ký cho `finance_workspace`. Đặt `WS_AGENT_FINANCE_TEAM` khi chưa tìm thấy phòng hoặc khi cần chọn một trạm cục bộ cụ thể. |
| Ai tạo thư mục | Chạy `python scripts/station_resolve.py init` để tạo trạm, các thư mục con và tệp `station.json`. | OpcOS tạo phòng theo bản đồ trạm. Nếu chỉ định trạm cục bộ, dùng lệnh khởi tạo như khi cài riêng. Có thể tạo một thư mục theo mã đã khai bằng `slot <key> --ensure`. |
| Biến môi trường | `WS_AGENT_FINANCE_TEAM` chọn thư mục gốc của trạm. Bộ phân giải còn nhận các biến tương thích cũ. | Các biến trạm có ưu tiên cao hơn bộ phân giải dùng chung. `OPCOS_ROOT` dùng để tìm bộ phân giải. Khi thiếu biến này, đường tìm dựa trên thư mục cha của `OPCOS_WORKSPACES`. |
| Thứ tự phân giải | `--station` chỉ định trực tiếp → `WS_AGENT_FINANCE_TEAM` → `--entity` nếu yêu cầu pháp nhân trong `studio.local.json` → các biến tương thích cũ → khóa `station` trong `studio.local.json` → bộ phân giải chung nếu có cấu hình → `workspaces/` của bản sao Git nếu không có bộ phân giải chung. | Áp dụng cùng thứ tự. Bộ phân giải OpcOS đã cấu hình được gọi trước đường lùi của bản sao Git. Nếu bộ phân giải báo lỗi, lệnh trả lỗi về cho người gọi. |
| Chuyển sang OpcOS | Ghi lại đường trạm cũ và giữ bản sao dữ liệu. Khi phòng tài chính đã có trên bản đồ, bỏ hoặc cập nhật các biến và khóa `station` còn trỏ về vị trí cũ. | Kiểm tra đường đích, tạo thư mục còn thiếu và chép hồ sơ vào chỗ tương ứng sau khi đối chiếu tệp trùng. Chạy `root` và `slot` để xác nhận đích. Giữ bản cũ cho tới khi kiểm tra xong. Việc phân giải đường dẫn không di chuyển dữ liệu có sẵn. |

`--entity <tên>` chọn trạm theo tên. `studio.local.json` là tệp tùy chọn ở gốc bản sao, không đưa vào Git; khóa `entities` ghi các tên đó kèm đường dẫn tuyệt đối của trạm, khóa `station` đặt trạm mặc định.

Danh sách thư mục cài riêng nằm ở khóa `standalone_scaffold` trong [workspace.station.json](workspace.station.json). Danh sách gồm mô hình, kế hoạch, báo cáo và rủi ro tài chính, thư mục huy động vốn cho bảng vốn, hồ sơ gọi vốn và khoản vay, chỉ số giá ngoại tuyến, ghi chú họp và thông tin trạm.

## Chạy ví dụ trên dữ kiện giả

Chạy các lệnh sau trong PowerShell tại gốc bản sao Git. Lệnh khởi tạo tạo một thư mục thử nghiệm mới trong vùng `workspaces/` đã được Git bỏ qua. Ba lệnh phân tích nhận đường chỉ định trực tiếp và dùng dữ kiện giả có sẵn.

```powershell
$demo = Join-Path $PWD ('workspaces/demo-' + [guid]::NewGuid().ToString('N'))
python scripts/station_resolve.py init --station $demo
python -m finance_team tests/fixtures/valid.json (Join-Path $demo 'variance.md')
python -m finance_team.fund_research --input tests/fixtures/snapshot.json --workspace $demo --run-name fund-demo
python -m finance_team.offline_price_metrics --input tests/fixtures/synthetic-price-metrics.json --workspace $demo --run-name price-demo
```

Mở `variance.md`, `fund-demo/report.json` và `price-demo/price-metrics.json` trong thư mục thử nghiệm. Hai lệnh đầu tư ghi thêm tệp kê khai bên cạnh báo cáo. Khi chạy lại, chọn tên tệp hoặc tên lượt chạy mới. [Đầu ra mẫu](docs/media/sample-output.vi.md)

## Rà soát bản nháp

Giữ trạng thái `needs_review` và xác định người kiểm tra dữ liệu. Với chênh lệch ngân sách, đối chiếu kỳ, tiền tệ và đơn vị. Với nghiên cứu đầu tư, ghi nguồn, thời điểm quan sát, thời điểm dữ liệu có thể sử dụng và giới hạn. Ghi rõ câu hỏi cần xác minh khi thiếu căn cứ. Bản nháp không khuyến nghị mua bán và công cụ không đặt lệnh giao dịch.
