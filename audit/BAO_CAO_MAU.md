# Báo cáo C1: kiểm tra automation

Khách hàng: [Tên]

Ngày kiểm tra: [Ngày]

Người kiểm tra: [Tên]

Phạm vi: [Workflow, nền tảng, môi trường, khoảng thời gian log]

Bằng chứng: [Bản export, execution ID, ảnh cấu hình đã che dữ liệu nhạy cảm]

## Tóm tắt

[Mô tả tình trạng vận hành, ảnh hưởng đến đơn hàng/lead và giới hạn của lần kiểm tra.]

Số phát hiện: high [0], med [0], low [0].

## Bảng phát hiện theo mức

| Mức | ID | Workflow / node | Phát hiện và bằng chứng | Ảnh hưởng | Gợi ý sửa |
|---|---|---|---|---|---|
| high | [ID] | [Tên] | [Bằng chứng] | [Ảnh hưởng] | [Cách sửa] |
| med | [ID] | [Tên] | [Bằng chứng] | [Ảnh hưởng] | [Cách sửa] |
| low | [ID] | [Tên] | [Bằng chứng] | [Ảnh hưởng] | [Cách sửa] |

high: nguy cơ mất dữ liệu, lộ khóa hoặc gián đoạn đáng kể. med: độ tin cậy và vận hành cần sửa. low: dấu hiệu cần kiểm tra thêm. Kết quả linter là heuristic; ghi rõ phát hiện nào đã xác minh và phát hiện nào chưa đủ bằng chứng.

## Việc cần sửa theo thứ tự

| Ưu tiên | Việc sửa | Người phụ trách | Hạn | Cách kiểm chứng / hoàn tác |
|---|---|---|---|---|
| 1 | [Việc sửa] | [Tên] | [Ngày] | [Test và phương án hoàn tác] |
| 2 | [Việc sửa] | [Tên] | [Ngày] | [Test và phương án hoàn tác] |
| 3 | [Việc sửa] | [Tên] | [Ngày] | [Test và phương án hoàn tác] |

## Phần đã ổn

[Ghi từng phần đã kiểm tra, kèm execution ID hoặc bằng chứng. Không suy ra từ việc linter không báo lỗi.]

## Checklist 15 mục

Chỉ đánh dấu khi đã xác minh; ghi “không áp dụng” cùng lý do nếu cần.

- [ ] Có error workflow và cảnh báo đến đúng người; đã thử tạo lỗi.
- [ ] Trigger đang active; lần chạy thành công gần nhất phù hợp với lịch/SLA.
- [ ] Nhánh IF/Switch bị bỏ qua nhưng execution vẫn success có ghi nhận lý do.
- [ ] Retry có số lần và khoảng chờ phù hợp; không gây lặp thao tác ghi.
- [ ] Webhook có khóa idempotency/dedup và thời hạn lưu khóa rõ ràng.
- [ ] Ghi đồng thời vào Sheets/DB được kiểm soát; đã thử hai yêu cầu cùng khóa.
- [ ] Credential không phụ thuộc nhân viên đã nghỉ; token sắp hết hạn có người phụ trách.
- [ ] Webhook trả 200 trước xử lý có đối soát kết quả và cảnh báo sau đó.
- [ ] Đã kiểm tra quota nền tảng: Zapier/Make tasks, Apps Script trigger 90 phút/ngày với tài khoản consumer, UrlFetch và quota theo loại tài khoản.
- [ ] Không dùng model AI sắp/ngừng hỗ trợ; đối chiếu lịch ngừng API của nhà cung cấp.
- [ ] Schedule có timezone tường minh và đã kiểm tra giờ chạy thực tế.
- [ ] Không có secrets trong tham số node, log hoặc lịch sử git; khóa lộ đã được xoay.
- [ ] Vòng lặp có điều kiện dừng, giới hạn số mục/lần chạy và trần chi phí.
- [ ] Có read-after-write verification hoặc canary qua đúng đường nhận dữ liệu thực tế.
- [ ] Có workflow export/backup trong git, không chứa secrets; đã thử khôi phục.

## Bàn giao watchdog và canary

[Danh sách ID theo dõi, số giờ im lặng tối đa, ngưỡng lỗi, kênh nhận cảnh báo, credential thuộc khách hàng, URL intake, marker column và thời gian chờ canary.]

[Ghi kết quả thử: workflow bị tắt, không có success, lỗi vượt ngưỡng, cảnh báo trùng trong 6 giờ, canary thiếu và canary được đánh dấu CANARY_OK.]

Watchdog cùng instance không phát hiện được khi toàn bộ n8n ngừng hoạt động. Ghi rõ hệ thống giám sát bên ngoài và người chịu trách nhiệm nếu nằm trong phạm vi dịch vụ.
