# Bộ 2 Bài Đăng Nhóm Facebook Việt Nam (Chuẩn Comment-to-DM, 0 Link Ngoài)

> **Lưu ý chống bị Admin Assist xóa bài:**
> - **KHÔNG** dán link ngoài, số điện thoại, từ "bán", "giá", "inbox", "nhận làm" trong thân bài.
> - **KHÔNG** sửa bài sau khi Admin đã duyệt.
> - Đăng kèm ảnh thật `assets/n8n_sme_pack_proof.png`.
> - Khung giờ vàng: **11h30–13h30** (nhóm n8n/IT) hoặc **20h00–22h30** (nhóm Chủ shop).

---

## Bài 1 — Đăng nhóm *n8n AI Automation VN* (Góc kỹ thuật: xử lý trùng dòng Sheets & AI bịa giá)

Mấy hôm nay làm luồng trực Fanpage với Zalo OA đổ về Google Sheets cho 1 shop nhỏ mới thấm 2 cái lỗi hay gặp trên n8n:

1. Webhook của Meta với Zalo hay bắn retry khi mạng chậm hoặc AI trả lời lâu quá vài giây. Nếu cứ nối thẳng sang Google Sheets dạng Append thì 1 tin nhắn khách biến thành 2–3 dòng đơn trùng nhau.
2. Cho AI đọc bảng giá bằng prompt dài thì hay bịa khuyến mãi hoặc quên cập nhật lúc hết hàng.

Cách mình sửa gọn trong 3 luồng tách riêng:
- Tách `message_id` (bỏ `is_echo`) rồi lưu bộ nhớ tạm `staticData` 24 giờ để chặn retry ngay ở cửa vào, còn bên Zalo OA thì khóa `appendOrUpdate` theo cột `Message_ID` + chuẩn hóa SĐT giữ số 0 đầu.
- Nối AI đọc thẳng tab `SanPham_BangGia` trên Sheets mỗi lượt trả lời, khách để lại SĐT hoặc hỏi giảm giá thì tự gắn cờ đẩy thông báo về Telegram cho chủ shop vào chốt.
- Thêm 1 luồng hẹn 7h sáng quét lại toàn bộ đơn hôm qua + mấy mã tồn kho dưới ngưỡng để báo gọn 1 tin.

Mình có gói sẵn 3 file JSON với 3 file CSV mẫu (`SanPham_BangGia`, `DonHang_KhachHang`, `CauHinh_Shop`) để test trên n8n self-host. Anh em nào đang làm bài toán tương tự cần tham khảo cứ để lại chấm bên dưới, rảnh tay mình gửi qua cho nhé.

---

## Bài 2 — Đăng nhóm *Chủ Shop / Spa / Homestay* (Góc nỗi đau mất khách ca đêm 21h–7h, 0 từ kỹ thuật)

Nhiều shop mình để ý hay bị rơi khách nhất vào khung 21h tối đến 7h sáng. Khách nhắn hỏi giá hoặc hỏi còn hàng không, sáng hôm sau mới mở máy trả lời thì khách đã sang chỗ khác mua mất. Còn dùng mấy phần mềm trả lời tự động có sẵn thì câu chữ hay bị cứng, mỗi lần đổi giá hay hết 1 món lại phải vào cài lại rất mất công.

Mình vừa làm xong 1 bộ trợ lý trực tin nhắn gọn nhẹ nối thẳng với bảng tính quen thuộc của shop:
- **Cách dùng cực dễ:** Chủ shop chỉ cần sửa giá bán hoặc số lượng hàng ngay trên đúng file bảng tính hằng ngày, trợ lý tự đọc để trả lời khách 24/7 theo đúng thông tin thật, không bao giờ báo sai giá.
- **Không sợ trôi khách cần chốt:** Khách nào để lại số điện thoại, hỏi mua sỉ hoặc cần tư vấn riêng thì điện thoại chủ shop nhận thông báo ngay lập tức.
- **Sáng dậy nắm gọn tình hình:** Đúng 7h sáng mỗi ngày tự gửi 1 tin tóm tắt hôm qua có bao nhiêu đơn, doanh thu bao nhiêu, đơn nào còn chờ xác nhận và món nào sắp hết kho cần nhập.

Chi phí duy trì mỗi tháng chỉ cỡ 2–3 ly cà phê. Anh chị chủ shop nào muốn nhắn thử xem trợ lý trả lời với đúng bảng giá bên mình trông ra sao cứ để lại bình luận bên dưới, em gửi mẫu cho thử nhé.
