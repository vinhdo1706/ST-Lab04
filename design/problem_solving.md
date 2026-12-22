# Problem Solving — EduCanteen API
Các tính năng giả định không phải yêu cầu bổ sung cho API v2. Các kiểm chứng trên API hiện tại được tách riêng trong reports/problem_solving.json; kết quả mong đợi của cơ chế mới chưa phải kết quả chạy.

## 3.1 Đặt món hai lần khi mạng chập chờn
Rủi ro: hai đơn và trừ kho hai lần vì POST không idempotent. Endpoint POST /orders. Thiết kế bổ sung: Idempotency-Key theo người dùng và endpoint, lưu hash body + kết quả, khóa/transaction khi ghi; cùng key khác body trả 409, key hết hạn theo chính sách. Hai request: (1) SV1 POST items=[{dish_id:1,quantity:1}], key abc: lần đầu 201, tạo một đơn; (2) gửi lại cùng body/key: trả lại cùng ID và không trừ thêm. Bổ sung request key abc nhưng quantity=2: 409, kho không đổi. Minh chứng: log ID đơn và GET stock trước/sau, không chỉ mã trạng thái. API v2 chưa triển khai key, kiểm chứng riêng thể hiện hành vi hiện có.

## 3.2 Hai người mua phần cuối
POST /orders, nguy cơ oversell nếu check-stock và decrement không nguyên tử. DB thật: transaction, UPDATE conditional stock>=quantity, khóa hàng theo thứ tự ID; rollback mọi dòng khi thất bại. Tạo món stock=1, gửi song song SV1 và SV2 quantity=1: một 201, một 409; GET món stock=0, không âm. Trường hợp hai request mỗi quantity=1 với stock=2: cả hai 201, kho 0. Minh chứng: barrier, thời điểm, status, order ID và GET kho; runtime một worker in-memory chỉ là kiểm chứng có kiểm soát, không chứng minh an toàn phân tán.

## 3.3 BOLA khi đổi order ID
Rủi ro SV2 đọc hoặc hủy đơn SV1. Endpoint GET /orders/{id}, POST /orders/{id}/cancel, PATCH /orders/{id}/status. Kiểm quyền theo owner hoặc STAFF trên truy vấn; không tin student_id từ client. SV1 tạo đơn, SV2 GET ID: 403; SV2 POST cancel: 403, PENDING và kho không đổi; SV2 PATCH status: 403. SV1 GET 200, STAFF GET 200. Minh chứng: request từ hai tài khoản hợp lệ, so sánh trạng thái trước/sau. 

## 3.4 Production 500 khi limit rỗng/abc
GET /dishes; rủi ro gián đoạn và alert nhầm vì input sai. Parse tham số an toàn, validate trước khi phân trang; trả 422 INVALID_PARAM field limit. GET limit=abc và GET limit= rỗng: cùng 422; GET limit=20: 200. Minh chứng v1 500 vs v2 422 và regression TC-013,014,015,136, không traceback phía client.

## 3.5 Status-only bỏ sót sai tổng tiền
POST /orders có thể trả 201 nhưng tổng sai. Không lấy oracle từ response; dựa giá seed hoặc dữ liệu fixture đã biết. Món A giá 35000 x2 và B 15000 x1: 201, line_total 70000/15000, tổng 85000. A 35000 x1: 201, 35000. Kiểm schema, Location, body, tính toán độc lập, GET order, latency. Mutant M05 cộng 1000 là kiểm chứng trực tiếp bộ test phát hiện.

## 3.6 Token thật bị commit công khai
Rủi ro chiếm quyền. Endpoint chịu ảnh hưởng: POST/PATCH/DELETE /dishes và PATCH /orders/{id}/status; token STAFF còn cho phép GET/POST cancel đối với đơn của người khác. Thu hồi/rotate token ngay, kiểm log truy cập, xóa khỏi lịch sử Git theo quy trình được phép và kiểm bản sao; không chỉ sửa latest commit. Token test lấy từ env hoặc secret store, .env bị bỏ qua, secret scan trước push, quyền tối thiểu. Request 1 dùng token STAFF đã thu hồi gọi PATCH /dishes/{id} body {"stock": 0}: 401, stock không đổi; request 2 token STAFF mới từ login hợp lệ gọi PATCH cùng món fixture: 200, stock=0 và GET xác nhận. Đây là expected cho cơ chế thu hồi, chưa chạy trên API v2 không có chức năng thu hồi. Không thử token thật hoặc ghi token trong báo cáo; minh chứng giả lập với token vô hiệu và token sinh locally; đối chiếu TC quyền truy cập.

## 3.7 Test riêng xanh nhưng chạy chung đỏ/429
Endpoint DELETE /dishes/{id}, GET /dishes/{id}, POST /auth/login. Dữ liệu chia sẻ (món bị xóa, session token, tài khoản bị khóa) tạo phụ thuộc thứ tự. Factory tạo dữ liệu mỗi test, yield cleanup, không sửa seed; SV3 riêng cho lockout, reset server mỗi lượt full. Request 1 STAFF tạo món rồi DELETE, GET 404; test sau tạo món mới, GET 200 (không dùng ID toàn cục). Request 2 SV3 sai 3 lần rồi login đúng 429; SV1 login đúng 200, sau reset SV3 đúng 200. Minh chứng: log full suite, chạy lại khi reset, các test lockout và cleanup.

## 3.8 Giảm giá 10% khi tổng >= 100000
Đây là thay đổi giả định, không sửa v2. Cần xác định total trước/sau, làm tròn theo đồng, schema subtotal/discount/total; client cũ có thể phụ thuộc nghĩa total. POST /orders fixture giá 99000 x1 → subtotal 99000, discount 0, total 99000; 100000 x1 → subtotal 100000, discount 10000, total 90000; 101000 x1 → discount 10100, total 90900. Kiểm đơn nhiều dòng, ranh giới, schema, không thay logic trừ kho, hủy, quyền, báo cáo. Minh chứng kỳ vọng: bảng tính độc lập, regression REQ-08/09/11. Chưa thực thi vì tính năng ngoài phạm vi.

### Kết quả kiểm chứng chọn lọc (22/12/2026)
- 3.1: cùng key, 201 rồi 201, hai ID 1 và 2, kho 3→1: xác nhận rủi ro hiện có; không tuyên bố đã sửa tính năng chưa được yêu cầu.
- 3.2: hai request song song với stock=1 trả 409 và 201, stock=0; không suy rộng sang nhiều worker.
- 3.3: SV2 GET/cancel/PATCH trả 403/403/403; đơn vẫn PENDING, kho 3→3.
- 3.4: limit rỗng và abc trả 422; limit=20 trả 200.
- 3.5: mutant M05 KILLED 4 test; 3.6–3.7 dựa các test authorization, fixture và lockout, chưa dùng token thật; 3.8 chỉ thiết kế giả định.
