# Bộ 3 Workflow n8n + AI cho Shop & SME Việt Nam (`n8n-vn-sme-pack`)

Bộ 3 quy trình n8n đóng gói sẵn dành cho chủ shop, spa, homestay và doanh nghiệp nhỏ tại Việt Nam: tự động trực Fanpage 24/7 theo đúng bảng giá Google Sheets, đồng bộ đơn Zalo OA chống trùng dòng khi webhook retry, và gửi báo cáo doanh thu + cảnh báo hết hàng lúc 7h sáng hàng ngày.

![Kiến trúc 3 luồng n8n + Google Sheets](assets/n8n_sme_pack_proof.png)

## Minh họa hội thoại thực tế (Chatbot AI đọc bảng giá & chốt đơn)

![Demo hội thoại chatbot AI tư vấn và chốt đơn](assets/demo_chatbot_hoi_thoai.jpg)

## Thành phần trong gói
1. **`workflows/01_fanpage_ai_cskh_sheets.json`** — Chatbot AI trực Fanpage 24/7:
   - Xác thực Meta Webhook (`GET hub.challenge`).
   - Lọc tin `is_echo` và chống trùng lặp webhook 24 giờ theo `message_id` (Idempotency).
   - Đọc trực tiếp bảng giá & tồn kho từ Google Sheets (AI không tự bịa giá).
   - Tự gắn thẻ `[CHUYEN_NHAN_VIEN]` bắn cảnh báo về Telegram chủ shop khi khách để lại SĐT, hỏi giá sỉ hoặc khiếu nại.
2. **`workflows/02_zalo_oa_order_sync_dedup.json`** — Đồng bộ đơn hàng Zalo OA -> Google Sheets:
   - Chuẩn hóa số điện thoại Việt Nam (`+84`/`84` -> `'0xxx` giữ số `0` đầu trên Sheets).
   - Dùng `appendOrUpdate` khóa cứng theo `Message_ID` chống ghi trùng dòng khi mạng lag.
3. **`workflows/03_bao_cao_7h_sang_canh_bao_ton.json`** — Báo cáo 07:00 sáng & Cảnh báo tồn kho:
   - Tự chạy mỗi sáng `07:00` (`Asia/Ho_Chi_Minh`).
   - Tổng hợp số đơn hôm qua, doanh thu, số đơn `CHO_XAC_NHAN`, và danh sách SKU chạm `Nguong_Canh_Bao`.

## Biến môi trường cần cấu hình trên n8n
- `SHOP_SHEET_ID`: ID file Google Sheets chứa 3 tab (`SanPham_BangGia`, `DonHang_KhachHang`, `CauHinh_Shop`).
- `META_VERIFY_TOKEN` & `META_PAGE_ACCESS_TOKEN`: Token xác thực và gửi tin Fanpage.
- `OWNER_TELEGRAM_CHAT_ID`: Chat ID nhận thông báo đơn mới & báo cáo 7h sáng.

## Kiểm tra tự động
```bash
python -X utf8 -m unittest discover -s tests -v
```
