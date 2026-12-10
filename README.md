# n8n-vn-sme-pack

3 workflow n8n cho shop và doanh nghiệp nhỏ ở Việt Nam: chatbot AI trực Fanpage theo bảng giá Google Sheets, đồng bộ đơn Zalo OA không trùng dòng, báo cáo doanh thu và cảnh báo hết hàng lúc 7h sáng.

![Ảnh chụp hội thoại thử với chatbot (dữ liệu shop mẫu)](assets/demo_chatbot_hoi_thoai.jpg)

## Cần có và cách cài

Cần có: một bản n8n (tự cài hoặc cloud), tài khoản Google (Google Sheets), Fanpage Facebook kèm app Meta để lấy token, bot Telegram, và khóa API Google Gemini cho workflow 01. Workflow 02 cần Zalo OA gửi webhook về n8n.

1. Tạo một file Google Sheets có 3 tab, nhập nội dung từ 3 file mẫu trong `templates/`: `SanPham_BangGia.csv`, `DonHang_KhachHang.csv`, `CauHinh_Shop.csv`.
2. Trong n8n, nhập workflow `06_error_alert.json` trước, rồi nhập 01–03 (Import from file) và gắn credential Google Sheets, Google Gemini, Telegram. Xem phần audit bên dưới để gắn workflow xử lý lỗi; 04–05 là các luồng giám sát tùy chọn.
3. Đặt biến môi trường trên n8n:

```bash
SHOP_SHEET_ID=<ID file Google Sheets ở bước 1>
META_VERIFY_TOKEN=<token xác thực webhook Meta do bạn tự đặt>
META_PAGE_ACCESS_TOKEN=<token gửi tin của Fanpage>
OWNER_TELEGRAM_CHAT_ID=<chat ID nhận thông báo đơn mới và báo cáo 7h>
```

## Ba workflow

1. `workflows/01_fanpage_ai_cskh_sheets.json`: chatbot AI trực Fanpage 24/7.
   - Xác thực Meta Webhook (`GET hub.challenge`).
   - Lọc tin `is_echo` và chống trùng webhook 24 giờ theo `message_id`.
   - Đọc trực tiếp bảng giá và tồn kho từ Google Sheets, nên AI không tự bịa giá.
   - Gắn thẻ `[CHUYEN_NHAN_VIEN]` và báo về Telegram chủ shop khi khách để lại SĐT, hỏi giá sỉ hoặc khiếu nại.
2. `workflows/02_zalo_oa_order_sync_dedup.json`: đồng bộ đơn Zalo OA sang Google Sheets.
   - Chuẩn hóa số điện thoại Việt Nam (`+84`/`84` thành `'0xxx`, giữ số `0` đầu trên Sheets).
   - Lookup `Message_ID` trong Sheets, bỏ qua sự kiện đã lưu rồi dùng `appendOrUpdate` cho sự kiện mới. Chạy tuần tự các tác vụ ghi vào cùng bảng; lookup và upsert không phải thao tác nguyên tử, nên vẫn có thể trùng nếu chạy đồng thời.
3. `workflows/03_bao_cao_7h_sang_canh_bao_ton.json`: báo cáo 07:00 sáng và cảnh báo tồn kho.
   - Chạy mỗi sáng lúc `07:00` (`Asia/Ho_Chi_Minh`).
   - Tổng hợp số đơn hôm qua, doanh thu, số đơn `CHO_XAC_NHAN` và danh sách SKU chạm `Nguong_Canh_Bao`.

Sơ đồ kỹ thuật của 3 luồng (dành cho người cài đặt):

![Kiến trúc 3 luồng n8n + Google Sheets](assets/n8n_sme_pack_proof.png)

## Kiểm tra tự động

```bash
python -X utf8 -m unittest discover -s tests -v
```

## Automation audit and watchdog

These files support an audit and ongoing monitoring service on a client's n8n instance. Workflows 04–06 import inactive. Configure their nodes and credentials before use.

- Import `workflows/06_error_alert.json` first and save it. It receives an Error Trigger, formats the workflow name, failed node, error message and execution URL in Vietnamese, then sends Telegram to `OWNER_TELEGRAM_CHAT_ID`. Bind the `Telegram Shop Bot` credential placeholder. The optional email branch is disabled; bind `Error Alert SMTP`, replace the `example.invalid` sender/recipient addresses, and enable the email node to send email as well. Missing execution URLs (for example, trigger failures) have an explicit fallback. See n8n's [error workflow payload documentation](https://docs.n8n.io/flow-logic/error-handling/).
- In **each workflow 01–05**, replace `settings.errorWorkflow: "REPLACE_WITH_06_ERROR_WORKFLOW_ID"` with the actual ID assigned to 06 after import (the ID in its editor URL). You can also select 06 under Workflow Settings → Error workflow and save. The placeholder is not a working ID. The offline linter counts a non-empty value as configured but cannot verify that the workflow exists or that credentials work. An empty or whitespace-only value is unconfigured. Leave 06 without an `errorWorkflow` pointing to itself. Test a failing production execution to verify delivery; manual runs do not invoke error workflows.

- `workflows/04_watchdog_executions.json` checks every 15 minutes for missing successful runs, errors, and watched IDs missing from the active workflow list. Set `watchedWorkflows` to an array of `{ "id": "123", "maxSilenceHours": 24 }`. An alert fires when the error count exceeds `errorCountThreshold` or errors / (errors + successes) exceeds `errorRateThreshold` for a watched workflow since the last check. The first check covers 15 minutes. Repeated issues are suppressed for six hours using workflow static data.
- Set `N8N_BASE_URL` to the same instance's base URL. Bind a Header Auth credential with header name `X-N8N-API-KEY` to all three API nodes, plus the Telegram credential and `OWNER_TELEGRAM_CHAT_ID`. The API credential must see every watched workflow and its executions. Missing IDs can also mean deleted workflows or insufficient permissions. API requests follow cursors, with a cap of 100 pages of 100 records per endpoint; incomplete reads send an operational alert without advancing the checkpoint. Retain successful and failed executions for longer than the largest silence window and expected monitoring outage. Allow environment access for the expressions if your n8n deployment blocks it.
- Telegram is the default alert channel. To use email, configure SMTP and the sender/recipient fields, enable the email node, and set `alertChannel` to `email`. Operational failures still use Telegram. Static data persists on successful production runs, not manual tests; keep watchdog runs from overlapping. A watchdog on the same instance cannot detect a full n8n outage. Use external uptime monitoring for that case.
- `workflows/05_canary_lead.json` sends a daily `CANARY-<timestamp>` lead through `intakeUrl`, waits `waitMinutes`, then searches Sheets for the exact marker. Map the payload to the client's actual form/webhook contract and preserve `markerColumn` end to end. Configure the sheet ID, tab, marker column, and status column. Found rows are marked `CANARY_OK`; missing rows and request failures alert Telegram. Exclude canaries from sales actions and reporting. The POST includes an `Idempotency-Key`; the intake must honor it to make retries safe. Set `destination` to `http` for the alternative GET check: `checkUrl?marker=...` must return `{ "found": true, "marker": "CANARY-..." }`. That branch logs OK without changing Sheets. Bind credentials to the HTTP nodes if those endpoints require authentication.

`audit/n8n_audit.py` uses Python 3's standard library and makes no network requests. It accepts one export, an array export, or a folder scanned recursively. Findings are heuristics, including graph-based lookup/dedup checks, and need manual review. `EARLY_ACK` accepts fast webhook responses when an enabled downstream step indicates dedup/idempotency and `errorWorkflow` is non-empty; otherwise it reports high. This supports Meta/Zalo's fast-ACK design. `UNBOUNDED` checks explicit loops and loop nodes without a recognized bound, while plain field normalization and `.map()` do not trigger it. These checks cannot prove runtime idempotency or bounded execution. `audit/BAO_CAO_MAU.md` is the Vietnamese C1 report template and 15-item checklist. The model rule follows the [OpenAI deprecation schedule](https://developers.openai.com/api/docs/deprecations).

```bash
python -X utf8 audit/n8n_audit.py workflows/04_watchdog_executions.json
python -X utf8 audit/n8n_audit.py workflows --out audit-report.md
python -X utf8 audit/n8n_audit.py workflows --json --out audit-report.json
python -X utf8 -m pytest -q -p no:cacheprovider
```

Example, our own workflows: 0 high. Actual output from auditing all six exports on 2026-12-10:

```text
python -X utf8 audit/n8n_audit.py workflows/
Tổng phát hiện: high=0, med=6, low=2.
```

The six medium findings are the Fanpage HTTP retry setting, two unconnected IF branches, and the three inactive exports (04–06). The two low findings are explicit `for` loops in 01 without a recognized bound. This is a static audit of templates with credential and error-workflow placeholders, not a production smoke-test result.

The tests require pytest and Node.js (for executing the workflow Code-node tests). The linter exits 0 when it produces a report, even with findings, and 2 for invalid input. Local tests do not replace an import and credential-backed smoke test on the client's n8n instance.
