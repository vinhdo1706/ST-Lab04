"""REQ-04 đến REQ-07: xác thực, phân quyền, quản lý món."""
import pytest
from checks import check, location
from conftest import account, dish_payload
from schemas import LOGIN, DISH, DISH_PAGE


class TestReq04Login:
    @pytest.mark.parametrize("role,expected", [("STAFF","STAFF"),("SV1","STUDENT"),("SV2","STUDENT")])
    def test_positive_login_role(self, api, role, expected):
        data = check(api.post("/auth/login", json=account(role)), 200, LOGIN)
        assert data["role"] == expected

    def test_negative_wrong_password_returns_401(self, api):
        # Reset trước/sau để không ảnh hưởng fixture token trên các lượt chạy.
        check(api.post("/auth/login", json=account("SV1")), 200, LOGIN)
        try:
            check(api.post("/auth/login", json={**account("SV1"), "password":"sai"}), 401, code="INVALID_CREDENTIALS")
        finally:
            check(api.post("/auth/login", json=account("SV1")), 200, LOGIN)

    @pytest.mark.parametrize("field,value,omit", [
        ("email",None,True), ("password",None,True), ("email",42,False), ("password",False,False),
    ])
    def test_negative_invalid_login_fields(self, api, field, value, omit):
        payload = account("SV1")
        if omit:
            payload.pop(field)
        else:
            payload[field] = value
        check(api.post("/auth/login", json=payload), 422, code="VALIDATION_ERROR", field=field)

    def test_edge_lockout_sv3(self, api):
        credentials = account("SV3")
        for _ in range(3):
            check(api.post("/auth/login", json={**credentials, "password":"sai"}), 401, code="INVALID_CREDENTIALS")
        check(api.post("/auth/login", json=credentials), 429, code="TOO_MANY_ATTEMPTS")
        check(api.post("/auth/login", json={**credentials,"password":"sai"}), 429, code="TOO_MANY_ATTEMPTS")


class TestReq05StaffOnly:
    @pytest.mark.parametrize("method", ["POST","PATCH","DELETE"])
    @pytest.mark.parametrize("auth,expected,code", [
        ("missing",401,"UNAUTHORIZED"), ("invalid",401,"UNAUTHORIZED"), ("student",403,"FORBIDDEN")
    ])
    def test_auth_staff_only_no_state_change(self, api, fresh_dish, sv1_headers, method, auth, expected, code):
        did = fresh_dish["id"]
        headers = {"missing":{}, "invalid":{"Authorization":"Bearer invalid-test-token"}, "student":sv1_headers}[auth]
        before = check(api.get("/dishes", params={"limit":20}), 200, DISH_PAGE)
        path = "/dishes" if method == "POST" else f"/dishes/{did}"
        kwargs = {"json": dish_payload()} if method == "POST" else {"json":{"stock":2}} if method == "PATCH" else {}
        r = api.request(method, path, headers=headers, **kwargs)
        after_detail = api.get(f"/dishes/{did}")
        after = check(api.get("/dishes", params={"limit":20}), 200, DISH_PAGE)
        # Đọc lại ngay cả khi status sai, để ghi nhận hậu quả.
        assert (r.status_code, after_detail.status_code, after["total"]) == (expected, 200, before["total"])
        check(r, expected, code=code)
        assert check(after_detail, 200, DISH) == fresh_dish
        assert after == before

    def test_positive_staff_can_manage(self, api, create_dish, staff_headers):
        payload, r = create_dish()
        data = check(r, 201, DISH)
        location(r, "dishes", data)
        assert all(data[k] == v for k,v in payload.items())
        did = data["id"]
        updated = check(api.patch(f"/dishes/{did}", headers=staff_headers, json={"stock":7}), 200, DISH)
        assert updated["stock"] == 7
        check(api.delete(f"/dishes/{did}", headers=staff_headers), 204)
        check(api.get(f"/dishes/{did}"), 404, code="DISH_NOT_FOUND")


class TestReq06CreateDish:
    def test_positive_create_location_and_get(self, api, create_dish):
        payload, r = create_dish()
        body = check(r, 201, DISH)
        location(r, "dishes", body)
        assert all(body[k] == v for k,v in payload.items()) and body["available"]
        assert check(api.get(r.headers["Location"]), 200, DISH) == body

    @pytest.mark.parametrize("changes", [
        {"name":"A2","price":1000,"stock":0},
        {"name":"X"*60,"price":200000,"stock":500},
    ], ids=["min-name-price-stock","max-name-price-stock"])
    def test_edge_create_valid_bounds(self, api, create_dish, changes):
        payload, r = create_dish(**changes)
        body = check(r, 201, DISH)
        location(r, "dishes", body)
        assert all(body[k] == v for k,v in payload.items())
        assert body["available"] is (payload["stock"] > 0)
        assert check(api.get(r.headers["Location"]), 200, DISH) == body

    @pytest.mark.parametrize("field,value", [
        ("name","A"), ("name","X"*61), ("name",123), ("name","  "),
        ("category","OTHER"), ("price",999), ("price",1500), ("price",201000), ("price","25000"), ("price",True),
        ("stock",-1), ("stock",501), ("stock",1.5), ("stock",True),
    ])
    def test_negative_validation(self, api, staff_headers, field, value):
        check(api.post("/dishes", headers=staff_headers, json=dish_payload(**{field:value})), 422, code="VALIDATION_ERROR", field=field)

    @pytest.mark.parametrize("field", ["name","category","price","stock"])
    def test_negative_missing_field(self, api, staff_headers, field):
        payload = dish_payload()
        payload.pop(field)
        check(api.post("/dishes", headers=staff_headers, json=payload), 422, code="VALIDATION_ERROR", field=field)

    def test_negative_duplicate_case_insensitive(self, api, create_dish, staff_headers):
        payload, r = create_dish()
        check(r, 201, DISH)
        check(api.post("/dishes", headers=staff_headers, json={**payload,"name":payload["name"].swapcase()}),
              409, code="DUPLICATE_NAME", field="name")

    def test_negative_malformed_json(self, api, staff_headers):
        check(api.post("/dishes", headers={**staff_headers,"Content-Type":"application/json"}, data="{"),
              400, code="INVALID_JSON")

    def test_negative_wrong_content_type(self, api, staff_headers):
        check(api.post("/dishes", headers={**staff_headers,"Content-Type":"text/plain"}, data="dish"),
              415, code="UNSUPPORTED_MEDIA_TYPE")


class TestReq07UpdateDeleteDish:
    def test_positive_patch_partial(self, api, fresh_dish, staff_headers):
        path = f"/dishes/{fresh_dish['id']}"
        data = check(api.patch(path, headers=staff_headers, json={"price":30000}), 200, DISH)
        assert data == {**fresh_dish,"price":30000}
        assert check(api.get(path), 200, DISH) == data

    def test_positive_delete_and_get(self, api, fresh_dish, staff_headers):
        path = f"/dishes/{fresh_dish['id']}"
        check(api.delete(path, headers=staff_headers), 204)
        check(api.get(path), 404, code="DISH_NOT_FOUND")

    def test_negative_delete_pending_order(self, api, fresh_dish, order, staff_headers, sv1_headers):
        did = fresh_dish["id"]
        r = order(items=[{"dish_id":did,"quantity":1}])
        assert r.status_code == 201
        before = check(api.get(f"/dishes/{did}"), 200, DISH)
        check(api.delete(f"/dishes/{did}", headers=staff_headers), 409, code="DISH_IN_USE")
        assert check(api.get(f"/dishes/{did}"), 200, DISH) == before
        assert api.get(f"/orders/{r.json()['id']}", headers=sv1_headers).json()["status"] == "PENDING"

    @pytest.mark.parametrize("key,value", [("price",1500),("stock",-1),("name","A")])
    def test_negative_patch_invalid_unchanged(self, api, fresh_dish, staff_headers, key, value):
        path = f"/dishes/{fresh_dish['id']}"
        check(api.patch(path, headers=staff_headers, json={key:value}), 422, code="VALIDATION_ERROR", field=key)
        assert check(api.get(path), 200, DISH) == fresh_dish

    @pytest.mark.parametrize("method", ["PATCH","DELETE"])
    def test_negative_missing_dish(self, api, staff_headers, method):
        kwargs = {"json":{"stock":1}} if method == "PATCH" else {}
        check(api.request(method, "/dishes/999999", headers=staff_headers, **kwargs), 404, code="DISH_NOT_FOUND")
