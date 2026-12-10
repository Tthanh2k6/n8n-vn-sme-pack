# n8n-vn-sme-pack

3 workflow n8n cho shop và doanh nghiệp nhỏ ở Việt Nam: chatbot AI trực Fanpage theo bảng giá Google Sheets, đồng bộ đơn Zalo OA không trùng dòng, báo cáo doanh thu và cảnh báo hết hàng lúc 7h sáng.

![Ảnh chụp hội thoại thật với chatbot trên trang thử (dữ liệu shop mẫu)](assets/demo_chatbot_hoi_thoai.jpg)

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
