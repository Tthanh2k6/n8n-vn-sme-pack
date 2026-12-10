# n8n-vn-sme-pack

3 workflow n8n cho shop và doanh nghiệp nhỏ ở Việt Nam: chatbot AI trực Fanpage theo bảng giá Google Sheets, đồng bộ đơn Zalo OA không trùng dòng, báo cáo doanh thu và cảnh báo hết hàng lúc 7h sáng.

![Ảnh chụp hội thoại thử với chatbot (dữ liệu shop mẫu)](assets/demo_chatbot_hoi_thoai.jpg)

## Cần có và cách cài

Cần có: một bản n8n (tự cài hoặc cloud), tài khoản Google (Google Sheets), Fanpage Facebook kèm app Meta để lấy token, bot Telegram, và khóa API Google Gemini cho workflow 01. Workflow 02 cần Zalo OA gửi webhook về n8n.

1. Tạo một file Google Sheets có 3 tab, nhập nội dung từ 3 file mẫu trong `templates/`: `SanPham_BangGia.csv`, `DonHang_KhachHang.csv`, `CauHinh_Shop.csv`.
2. Trong n8n, nhập 3 file trong `workflows/` (Import from file) và gắn credential Google Sheets, Google Gemini, Telegram.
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
   - Dùng `appendOrUpdate` khóa theo `Message_ID`, nên webhook gửi lại không tạo dòng trùng.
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

These files support an audit and ongoing monitoring service on a client's n8n instance. Both new workflows import inactive. Configure their Set nodes and credentials before activating them.

- `workflows/04_watchdog_executions.json` checks every 15 minutes for missing successful runs, errors, and watched IDs missing from the active workflow list. Set `watchedWorkflows` to an array of `{ "id": "123", "maxSilenceHours": 24 }`. An alert fires when the error count exceeds `errorCountThreshold` or errors / (errors + successes) exceeds `errorRateThreshold` for a watched workflow since the last check. The first check covers 15 minutes. Repeated issues are suppressed for six hours using workflow static data.
- Set `N8N_BASE_URL` to the same instance's base URL. Bind a Header Auth credential with header name `X-N8N-API-KEY` to all three API nodes, plus the Telegram credential and `OWNER_TELEGRAM_CHAT_ID`. The API credential must see every watched workflow and its executions. Missing IDs can also mean deleted workflows or insufficient permissions. API requests follow cursors, with a cap of 100 pages of 100 records per endpoint; incomplete reads send an operational alert without advancing the checkpoint. Retain successful and failed executions for longer than the largest silence window and expected monitoring outage. Allow environment access for the expressions if your n8n deployment blocks it.
- Telegram is the default alert channel. To use email, configure SMTP and the sender/recipient fields, enable the email node, and set `alertChannel` to `email`. Operational failures still use Telegram. Static data persists on successful production runs, not manual tests; keep watchdog runs from overlapping. A watchdog on the same instance cannot detect a full n8n outage. Use external uptime monitoring for that case.
- `workflows/05_canary_lead.json` sends a daily `CANARY-<timestamp>` lead through `intakeUrl`, waits `waitMinutes`, then searches Sheets for the exact marker. Map the payload to the client's actual form/webhook contract and preserve `markerColumn` end to end. Configure the sheet ID, tab, marker column, and status column. Found rows are marked `CANARY_OK`; missing rows and request failures alert Telegram. Exclude canaries from sales actions and reporting. The POST includes an `Idempotency-Key`; the intake must honor it to make retries safe. Set `destination` to `http` for the alternative GET check: `checkUrl?marker=...` must return `{ "found": true, "marker": "CANARY-..." }`. That branch logs OK without changing Sheets. Bind credentials to the HTTP nodes if those endpoints require authentication.

`audit/n8n_audit.py` uses Python 3's standard library and makes no network requests. It accepts one export, an array export, or a folder scanned recursively. Findings are heuristics, including graph-based lookup/verification checks, and need manual review. `audit/BAO_CAO_MAU.md` is the Vietnamese C1 report template and 15-item checklist. The model rule follows the [OpenAI deprecation schedule](https://developers.openai.com/api/docs/deprecations).

```bash
python -X utf8 audit/n8n_audit.py workflows/04_watchdog_executions.json
python -X utf8 audit/n8n_audit.py workflows --out audit-report.md
python -X utf8 audit/n8n_audit.py workflows --json --out audit-report.json
python -X utf8 -m pytest -q
```

The tests require pytest and Node.js (for executing the workflow Code-node tests). The linter exits 0 when it produces a report, even with findings, and 2 for invalid input. Local tests do not replace an import and credential-backed smoke test on the client's n8n instance.
