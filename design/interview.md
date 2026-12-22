# Interview — EduCanteen 
1. API là giao diện cho phần mềm trao đổi dữ liệu; REST tổ chức theo tài nguyên, URI, HTTP và biểu diễn, ví dụ GET /dishes; JSON là định dạng, không tự làm API REST.
2. Năm method phổ biến: GET, POST, PUT, PATCH, DELETE. GET/HEAD an toàn và idempotent; PUT/DELETE idempotent theo hiệu ứng dự kiến, không nhất thiết mã trả lại giống nhau; POST không mặc định idempotent; PATCH tùy phép sửa.
3. PUT thường thay thế biểu diễn đầy đủ, PATCH một phần. PATCH price phải giữ name/category/stock; kiểm thiếu trường, sai boundary và GET sau sửa.
4. 2xx thành công, 4xx lỗi request hoặc quyền, 5xx lỗi máy chủ. POST thành công 201 + Location; DELETE 204 không body.
5. 401 thiếu/sai thông tin xác thực; 403 đã xác thực nhưng sai quyền; 404 tài nguyên không tồn tại. Không nhầm 403 với 401. Một API có thể trả 404 để che sự tồn tại của tài nguyên nhạy cảm, nếu hợp đồng quy định; EduCanteen yêu cầu 403 cho SV khác.
6. 400 JSON không đọc được; 422 JSON đọc được nhưng giá trị/trường sai đặc tả. 415 không đúng content type.
7. Path định danh, query phân trang/lọc; header Authorization/Content-Type; body mang dữ liệu tạo/sửa.
8. Năm lớp assertion: status, header (Content-Type/Location), nội dung và quy tắc nghiệp vụ, JSON schema, thời gian. So sánh stock trước/sau với oracle độc lập. Lớp giá trị nghiệp vụ thường bị bỏ qua nếu chỉ kiểm status/schema.
9. JSON Schema chỉ ra required, type, enum, bounds, format: phát hiện sai cấu trúc; không thay kiểm tổng tiền và quyền.
10. POST /orders positive: SV1 items hợp lệ 201; negative: quantity=0 422; authorization: STAFF 403 hoặc thiếu token 401.
11. BOLA là truy cập đối tượng của người khác qua ID. Dùng token SV2 thử GET/cancel đơn SV1, mong 403 và không đổi kho/status. Đây là rủi ro lớn vì ID đối tượng thường xuất hiện trong URL và việc đăng nhập không tự bảo đảm quyền trên từng đối tượng.
12. Client input sai trả 4xx phù hợp; 500 là defect server nếu input có thể dự báo; bắt lỗi nội bộ nhưng không che lỗi validate.
13. GET kiểm chứng trạng thái đã lưu độc lập với response POST/DELETE: sau POST đọc lại món/đơn; sau DELETE GET phải 404. GET không được làm thay đổi tài nguyên nghiệp vụ.
14. Fixture factory tạo dữ liệu riêng; yield giữ tài nguyên tới khi test hoàn tất, teardown chạy cả khi assertion fail. Dọn đơn PENDING trước khi xóa món.
15. Scope function cho món/đơn; session cho client và token ổn định của STAFF/SV1/SV2; SV3 khóa riêng, reset server khi chạy lại.
16. API_BASE lấy từ env giúp dùng local/Colab/test env; credential lấy từ env; timeout thiết lập chung; không ghi token thật.
17. Timeout bảo vệ client khỏi treo; SLA giới hạn dịch vụ (ở bài <500ms) kiểm response.elapsed; timeout=5s không đồng nghĩa đạt SLA.
18. Test pyramid: nhiều unit nhanh, số lượng vừa integration/API, ít E2E UI chậm; API test kiểm nghiệp vụ, hợp đồng, dữ liệu.
19. Postman hữu ích thăm dò và reproduce request; pytest dễ lặp, parametrize, fixture, CI, report tự động; kết hợp khi phù hợp.
20. Mutation thay một hành vi có chủ ý trên bản v2 biệt lập. KILLED nếu test FAIL, SURVIVED nếu không test nào phát hiện; score = killed / mutant hợp lệ, không phải coverage chức năng. Mutant tính sai tổng nhưng vẫn trả 201 sẽ qua test chỉ kiểm status; cần oracle độc lập.

## Code interview
A. r.ok chấp nhận nhiều status tới 399; phải assert ==201, kiểm Location, schema, giá và stock. Dữ liệu cố định dễ trùng; dùng create_dish factory, dọn bằng yield cả khi fail.
B. BASE/token hard-code và không timeout làm test phụ thuộc môi trường, lộ token, treo. Dùng API_BASE từ env, login fixture, timeout; không sửa món seed, tạo món riêng rồi cleanup.
C. Global order_id khiến test phải chạy đúng thứ tự: chạy riêng cancel hoặc chạy cancel trước create sẽ gửi ID None và thất bại; dùng fixture order tạo PENDING, mỗi test nhận ID mới; hủy pending và dọn món trong teardown.
D. expected_total lấy từ body response là oracle vòng tròn: API có thể tính sai unit_price rồi vẫn cộng đúng các line_total sai, test vẫn xanh; định giá độc lập A=35000, B=15000, quantity=2/1, expected 85000; assert từng unit_price, quantity, line_total, total; kiểm GET.

### Mã viết lại A–D

Các ví dụ dưới đây dùng fixture và helper đã có trong source bài thực hành; không thêm test vào bộ 136 test đã đo.

**A — Tạo món với oracle và cleanup**

```python
from checks import check, location
from schemas import DISH

def test_create_dish(api, create_dish):
    payload, r = create_dish()
    body = check(r, 201, DISH)
    location(r, "dishes", body)
    assert all(body[k] == v for k, v in payload.items())
    assert check(api.get(r.headers["Location"]), 200, DISH) == body
```

**B — Cấu hình và token qua fixture, không sửa món seed**

```python
def test_staff_can_patch(api, staff_headers, fresh_dish):
    path = f"/dishes/{fresh_dish['id']}"
    body = check(api.patch(path, json={"stock": 0},
                           headers=staff_headers), 200, DISH)
    assert body == {**fresh_dish, "stock": 0, "available": False}
    assert check(api.get(path), 200, DISH) == body
```

**C — Hai test độc lập; chạy riêng hoặc đổi thứ tự đều có dữ liệu**

```python
from schemas import ORDER

def test_create_order(order):
    body = check(order(), 201, ORDER)
    assert body["status"] == "PENDING"

def test_cancel_order(api, order, sv1_headers):
    body = check(order(), 201, ORDER)
    path = f"/orders/{body['id']}"
    result = check(api.post(path + "/cancel", headers=sv1_headers),
                   200, ORDER)
    assert result["status"] == "CANCELLED"
    assert check(api.get(path, headers=sv1_headers), 200, ORDER) == result
```

**D — Expected độc lập với response**

```python
def test_order_total(api, create_dish, order, sv1_headers):
    _, a = create_dish(price=35000)
    _, b = create_dish(price=15000)
    aid, bid = a.json()["id"], b.json()["id"]
    r = order(items=[{"dish_id": aid, "quantity": 2},
                     {"dish_id": bid, "quantity": 1}])
    body = check(r, 201, ORDER)
    assert body["items"] == [
        {"dish_id": aid, "quantity": 2,
         "unit_price": 35000, "line_total": 70000},
        {"dish_id": bid, "quantity": 1,
         "unit_price": 15000, "line_total": 15000},
    ]
    assert body["total"] == 85000
    assert check(api.get(f"/orders/{body['id']}",
                         headers=sv1_headers), 200, ORDER) == body
```

## Giải thích mã nguồn theo yêu cầu
- REQ-09: kiểm tất cả stock trước khi thay đổi bất kỳ món nào. Đơn nhiều dòng có một món thiếu không được trừ món khác.
- yield: teardown sau yield chạy kể cả khi assertion ở test thất bại; dọn order trước dish vì DISH_IN_USE.
- SV3: riêng cho khóa đăng nhập 3 lần sai; các fixture STAFF, SV1, SV2 không bị ảnh hưởng, reset server để xóa trạng thái khóa.
- read_results: JUnit failure → FAIL; error/skip → BLOCKED; không có chúng → PASS. Không coi lỗi setup là pass.
- pass_rate = PASS/executed *100, req_covered là số REQ có test trên tổng 12, avg_ms là trung bình thời lượng testcase JUnit (gồm fixture), khác latency một request đo bằng response.elapsed.
