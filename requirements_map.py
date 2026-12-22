REQUIREMENTS = {
    "REQ-01": "GET /dishes phân trang: page ≥ 1, limit 1–20 (mặc định 5), có total, total_pages; sai -> 422 INVALID_PARAM",
    "REQ-02": "Lọc category (RICE/NOODLE/DRINK/SNACK, không phân biệt hoa thường), available=true chỉ món còn hàng; category lạ -> 422",
    "REQ-03": "GET /dishes/{id}: 200 đúng schema, available = (stock > 0); không có -> 404 DISH_NOT_FOUND; id không phải số -> 422",
    "REQ-04": "POST /auth/login: đúng -> 200 + token; sai -> 401; thiếu/sai kiểu -> 422; sai 3 lần liên tiếp -> 429",
    "REQ-05": "POST/PATCH/DELETE /dishes chỉ STAFF: thiếu/sai token -> 401, STUDENT -> 403 và dữ liệu không đổi",
    "REQ-06": "POST /dishes: 201 + Location; name 2–60, category hợp lệ, price 1.000–200.000 chia hết 1.000, stock 0–500; sai -> 422; trùng tên -> 409",
    "REQ-07": "PATCH sửa một phần; DELETE -> 204 rồi GET 404; món nằm trong đơn PENDING -> 409 DISH_IN_USE",
    "REQ-08": "POST /orders (STUDENT): 1–5 dòng, quantity 1–10, không trùng món; 201 PENDING, total = Σ quantity × price; sai -> 422",
    "REQ-09": "Đặt món trừ đúng tồn kho; vượt tồn kho -> 409 OUT_OF_STOCK kèm dish_id và KHÔNG trừ kho món nào",
    "REQ-10": "GET /orders/{id}: chủ đơn hoặc STAFF xem được; SV khác -> 403; không token -> 401",
    "REQ-11": "POST /orders/{id}/cancel: chủ đơn hủy khi PENDING -> 200 CANCELLED, trả lại kho; khác PENDING -> 409; SV khác -> 403",
    "REQ-12": "STAFF đổi trạng thái PENDING -> PREPARING -> DONE, sai bước -> 409; response JSON, < 500 ms, lỗi không lộ traceback, không 5xx",
}
