"""REQ-08 đến REQ-12: đặt món, tồn kho, quyền sở hữu, trạng thái."""
import pytest
from checks import check, location, stock
from schemas import ORDER, DISH


def line(did, quantity):
    return {"dish_id":did, "quantity":quantity}


def order_body(r, expected_items, expected_total):
    data = check(r, 201, ORDER)
    location(r, "orders", data)
    assert data["student_id"] == 1 and data["status"] == "PENDING"
    assert data["items"] == expected_items
    assert data["total"] == expected_total
    return data


class TestReq08CreateOrder:
    def test_positive_order_total_independent(self, api, create_dish, order, sv1_headers):
        _, first = create_dish(price=35000)
        _, second = create_dish(price=15000)
        a,b = first.json()["id"], second.json()["id"]
        r = order(items=[line(a,2),line(b,1)])
        data = order_body(r, [
            {**line(a,2),"unit_price":35000,"line_total":70000},
            {**line(b,1),"unit_price":15000,"line_total":15000},
        ],85000)
        assert check(api.get(f"/orders/{data['id']}", headers=sv1_headers), 200, ORDER) == data

    @pytest.mark.parametrize("quantity", [1,10])
    def test_edge_quantity_bounds(self, fresh_dish, order, quantity):
        did = fresh_dish["id"]
        order_body(order(items=[line(did,quantity)]),
                   [{**line(did,quantity),"unit_price":25000,"line_total":quantity*25000}], quantity*25000)

    def test_edge_five_lines(self, create_dish, order):
        ids = [create_dish(price=1000)[1].json()["id"] for _ in range(5)]
        order_body(order(items=[line(x,1) for x in ids]),
                   [{**line(x,1),"unit_price":1000,"line_total":1000} for x in ids],5000)

    @pytest.mark.parametrize("items", [
        [], None, {}, [line(1,1)]*6, [line(1,0)], [line(1,11)], [line(1,1.5)],
        [line(1,True)],[line("1",1)],[line(1,1),line(1,2)], [{"dish_id":1}], [line(0,1)]
    ], ids=["empty","null","object","six","q0","q11","fraction","bool","id-str","duplicate","no-qty","id0"])
    def test_negative_invalid_items(self, api, sv1_headers, items):
        check(api.post("/orders", headers=sv1_headers, json={"items":items}),422,code="VALIDATION_ERROR",field="items")

    @pytest.mark.parametrize("role,status,code", [("missing",401,"UNAUTHORIZED"),("invalid",401,"UNAUTHORIZED"),("staff",403,"FORBIDDEN")])
    def test_auth_order_student_only(self, api, staff_headers, role,status,code):
        headers = {"missing":{}, "invalid":{"Authorization":"Bearer invalid-test-token"}, "staff":staff_headers}[role]
        # Body sai nhưng quyền phải được kiểm trước.
        check(api.post("/orders", headers=headers, data="{"),status,code=code)

    @pytest.mark.parametrize("ctype,body,status,code", [
        ("text/plain","{}",415,"UNSUPPORTED_MEDIA_TYPE"),("application/json","{",400,"INVALID_JSON"),
    ])
    def test_negative_order_json_contract(self, api,sv1_headers,ctype,body,status,code):
        check(api.post("/orders",headers={**sv1_headers,"Content-Type":ctype},data=body),status,code=code)


class TestReq09Stock:
    def test_positive_stock_decreased(self, api, create_dish, order):
        _, a = create_dish(stock=12); _, b = create_dish(stock=10)
        aid,bid = a.json()["id"],b.json()["id"]
        data = check(order(items=[line(aid,2),line(bid,3)]),201,ORDER)
        assert data["status"] == "PENDING" and (stock(api,aid),stock(api,bid)) == (10,7)

    def test_edge_exact_stock_depleted(self, api,create_dish,order):
        _, r = create_dish(stock=2)
        did = r.json()["id"]
        check(order(items=[line(did,2)]),201,ORDER)
        body = check(api.get(f"/dishes/{did}"),200,DISH)
        assert body["stock"] == 0 and body["available"] is False

    @pytest.mark.parametrize("reverse", [False,True], ids=["shortage-last","shortage-first"])
    def test_negative_out_of_stock_atomic(self, api,create_dish,sv1_headers,reverse):
        _, a = create_dish(stock=8); _, b = create_dish(stock=1)
        aid,bid = a.json()["id"],b.json()["id"]
        items = [line(aid,2),line(bid,2)]
        if reverse:
            items.reverse()
        before = (stock(api,aid),stock(api,bid))
        r = api.post("/orders",headers=sv1_headers,json={"items":items})
        after = (stock(api,aid),stock(api,bid))
        data = check(r,409,code="OUT_OF_STOCK")
        assert data["error"]["dish_id"] == bid
        assert after == before, f"Stocks expected {before}, actual {after}"

    def test_negative_missing_dish_atomic(self,api,fresh_dish,sv1_headers):
        did = fresh_dish["id"]
        before = stock(api,did)
        r = api.post("/orders",headers=sv1_headers,json={"items":[line(did,2),line(999999,1)]})
        after = stock(api,did)
        data = check(r,404,code="DISH_NOT_FOUND")
        assert data["error"]["dish_id"] == 999999 and after == before

    def test_negative_missing_before_stock_validation(self,api,create_dish,sv1_headers):
        _, a = create_dish(stock=0)
        did = a.json()["id"]
        r = api.post("/orders",headers=sv1_headers,json={"items":[line(did,1),line(999999,1)]})
        data = check(r,404,code="DISH_NOT_FOUND")
        assert data["error"]["dish_id"] == 999999 and stock(api,did) == 0


class TestReq10OrderOwnership:
    @pytest.mark.parametrize("role", ["owner","staff"])
    def test_positive_can_view_order(self, api,order,staff_headers,sv1_headers,role):
        created = check(order(),201,ORDER)
        headers = sv1_headers if role=="owner" else staff_headers
        assert check(api.get(f"/orders/{created['id']}",headers=headers),200,ORDER) == created

    @pytest.mark.parametrize("role,status,code", [("other",403,"FORBIDDEN"),("missing",401,"UNAUTHORIZED"),("invalid",401,"UNAUTHORIZED")])
    def test_auth_order_access_denied(self,api,order,sv2_headers,role,status,code):
        data = check(order(),201,ORDER)
        headers = {"other":sv2_headers,"missing":{},"invalid":{"Authorization":"Bearer invalid-test-token"}}[role]
        check(api.get(f"/orders/{data['id']}",headers=headers),status,code=code)

    def test_negative_order_not_found(self,api,sv1_headers):
        check(api.get("/orders/999999",headers=sv1_headers),404,code="ORDER_NOT_FOUND")


class TestReq11Cancel:
    def test_positive_cancel_restores_all_stock(self,api,create_dish,order,sv1_headers):
        _, a = create_dish(stock=8); _, b = create_dish(stock=6)
        aid,bid = a.json()["id"],b.json()["id"]
        data = check(order(items=[line(aid,2),line(bid,3)]),201,ORDER)
        assert (stock(api,aid),stock(api,bid)) == (6,3)
        path = f"/orders/{data['id']}"
        cancelled = check(api.post(path+"/cancel",headers=sv1_headers),200,ORDER)
        assert cancelled == {**data,"status":"CANCELLED"}
        assert (stock(api,aid),stock(api,bid)) == (8,6)
        assert check(api.get(path,headers=sv1_headers),200,ORDER) == cancelled

    def test_positive_staff_cancel(self,api,order,fresh_dish,staff_headers):
        did = fresh_dish["id"]
        order_data = check(order(items=[line(did,1)]),201,ORDER)
        path = f"/orders/{order_data['id']}"
        assert check(api.post(path+"/cancel",headers=staff_headers),200,ORDER)["status"] == "CANCELLED"
        assert stock(api,did) == fresh_dish["stock"]
        assert check(api.get(path,headers=staff_headers),200,ORDER)["status"] == "CANCELLED"

    def test_negative_cancel_twice_no_double_restore(self,api,order,fresh_dish,sv1_headers):
        did = fresh_dish["id"]
        o = check(order(items=[line(did,1)]),201,ORDER)
        path = f"/orders/{o['id']}/cancel"
        check(api.post(path,headers=sv1_headers),200,ORDER)
        check(api.post(path,headers=sv1_headers),409,code="INVALID_STATUS")
        assert stock(api,did) == fresh_dish["stock"]

    @pytest.mark.parametrize("phase",["PREPARING","DONE"])
    def test_negative_nonpending_cancel(self,api,order,fresh_dish,staff_headers,sv1_headers,phase):
        did = fresh_dish["id"]
        o = check(order(items=[line(did,1)]),201,ORDER)
        path = f"/orders/{o['id']}"
        check(api.patch(path+"/status",headers=staff_headers,json={"status":"PREPARING"}),200,ORDER)
        if phase=="DONE":
            check(api.patch(path+"/status",headers=staff_headers,json={"status":"DONE"}),200,ORDER)
        check(api.post(path+"/cancel",headers=sv1_headers),409,code="INVALID_STATUS")
        assert stock(api,did) == fresh_dish["stock"]-1
        assert check(api.get(path,headers=sv1_headers),200,ORDER)["status"] == phase

    @pytest.mark.parametrize("role,status,code", [("other",403,"FORBIDDEN"),("missing",401,"UNAUTHORIZED"),("invalid",401,"UNAUTHORIZED")])
    def test_auth_cancel_other_order_no_state_change(self,api,order,fresh_dish,sv1_headers,sv2_headers,role,status,code):
        did = fresh_dish["id"]
        o = check(order(items=[line(did,2)]),201,ORDER)
        path = f"/orders/{o['id']}"
        headers = {"other":sv2_headers,"missing":{},"invalid":{"Authorization":"Bearer invalid-test-token"}}[role]
        r = api.post(path+"/cancel",headers=headers)
        current = check(api.get(path,headers=sv1_headers),200,ORDER)
        after = stock(api,did)
        assert (r.status_code,current["status"],after) == (status,"PENDING",fresh_dish["stock"]-2)
        check(r,status,code=code)
        assert current == o

    def test_negative_cancel_missing_order(self,api,sv1_headers):
        check(api.post("/orders/999999/cancel",headers=sv1_headers),404,code="ORDER_NOT_FOUND")


class TestReq12StatusAndContract:
    def test_positive_valid_transitions(self,api,order,staff_headers,sv1_headers):
        o = check(order(),201,ORDER)
        path = f"/orders/{o['id']}"
        for phase in ["PREPARING","DONE"]:
            current = check(api.patch(path+"/status",headers=staff_headers,json={"status":phase}),200,ORDER)
            assert current == {**o,"status":phase}
            assert check(api.get(path,headers=sv1_headers),200,ORDER) == current

    @pytest.mark.parametrize("target",["DONE","PENDING","CANCELLED","INVALID"])
    def test_negative_invalid_transition_pending(self,api,order,staff_headers,sv1_headers,target):
        o = check(order(),201,ORDER)
        path = f"/orders/{o['id']}"
        check(api.patch(path+"/status",headers=staff_headers,json={"status":target}),409,code="INVALID_TRANSITION",field="status")
        assert check(api.get(path,headers=sv1_headers),200,ORDER) == o

    @pytest.mark.parametrize("payload", [{},{"status":None},{"status":"PREPARING"}],ids=["missing","null","reopen"])
    def test_negative_terminal_transition(self,api,order,staff_headers,sv1_headers,payload):
        o = check(order(),201,ORDER); path=f"/orders/{o['id']}"
        for phase in ["PREPARING","DONE"]:
            check(api.patch(path+"/status",headers=staff_headers,json={"status":phase}),200,ORDER)
        response = api.patch(path+"/status",headers=staff_headers,json=payload)
        # None là giá trị sai; terminal không có bước kế tiếp.
        check(response,409, code="INVALID_TRANSITION",field="status")
        assert check(api.get(path,headers=sv1_headers),200,ORDER) == {**o,"status":"DONE"}

    @pytest.mark.parametrize("role,status,code", [("student",403,"FORBIDDEN"),("missing",401,"UNAUTHORIZED"),("invalid",401,"UNAUTHORIZED")])
    def test_auth_status_staff_only(self,api,order,sv1_headers,role,status,code):
        o = check(order(),201,ORDER); path=f"/orders/{o['id']}"
        headers = {"student":sv1_headers,"missing":{},"invalid":{"Authorization":"Bearer invalid-test-token"}}[role]
        check(api.patch(path+"/status",headers=headers,json={"status":"PREPARING"}),status,code=code)
        assert check(api.get(path,headers=sv1_headers),200,ORDER) == o

    def test_negative_status_missing_order(self,api,staff_headers):
        check(api.patch("/orders/999999/status",headers=staff_headers,json={"status":"PREPARING"}),404,code="ORDER_NOT_FOUND")

    def test_negative_never_5xx(self,api,staff_headers,sv1_headers):
        checks = [
            ("page_bad",lambda: api.get("/dishes",params={"page":"abc"}),422,"INVALID_PARAM"),
            ("limit_empty",lambda: api.get("/dishes",params={"limit":""}),422,"INVALID_PARAM"),
            ("limit_bad",lambda: api.get("/dishes",params={"limit":"abc"}),422,"INVALID_PARAM"),
            ("bad_id",lambda: api.get("/dishes/abc"),422,"INVALID_PARAM"),
            ("bad_json",lambda: api.post("/dishes",headers={**staff_headers,"Content-Type":"application/json"},data="{"),400,"INVALID_JSON"),
            ("empty_items",lambda: api.post("/orders",headers=sv1_headers,json={"items":[]}),422,"VALIDATION_ERROR"),
            ("no_auth",lambda: api.post("/orders",json={"items":[]}),401,"UNAUTHORIZED"),
        ]
        outcomes = [(name, fn(),status,code) for name,fn,status,code in checks]
        assert all(r.status_code < 500 for _,r,_,_ in outcomes), [(name,r.status_code) for name,r,_,_ in outcomes]
        for _,r,status,code in outcomes:
            check(r,status,code=code)
