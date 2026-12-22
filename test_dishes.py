"""REQ-01 đến REQ-03: phân trang, lọc, chi tiết món."""
import pytest
from checks import check
from schemas import DISH, DISH_PAGE


class TestReq01Pagination:
    def test_positive_default_page_has_5_items(self, api):
        # Arrange: dữ liệu gốc có 10 món, mặc định limit=5.
        r = api.get("/dishes")  # Act
        body = check(r, 200, DISH_PAGE)  # Assert
        assert (body["page"], body["limit"], body["total"], body["total_pages"]) == (1, 5, 10, 2)
        assert [d["id"] for d in body["items"]] == [1, 2, 3, 4, 5]

    def test_positive_page_two_no_overlap(self, api):
        first = check(api.get("/dishes"), 200, DISH_PAGE)
        second = check(api.get("/dishes", params={"page": 2}), 200, DISH_PAGE)
        assert [d["id"] for d in second["items"]] == [6, 7, 8, 9, 10]
        assert not {d["id"] for d in first["items"]} & {d["id"] for d in second["items"]}
        assert second["page"] == 2 and second["total"] == 10

    @pytest.mark.parametrize("page,limit,count,pages", [(1,1,1,10),(1,20,10,1),(3,5,0,2)])
    def test_edge_pagination_bounds(self, api, page, limit, count, pages):
        body = check(api.get("/dishes", params={"page": page, "limit": limit}), 200, DISH_PAGE)
        assert (body["page"], body["limit"], len(body["items"]), body["total_pages"]) == (page, limit, count, pages)
        assert body["total"] == 10

    @pytest.mark.parametrize("field,value", [
        ("page",0), ("page",-1), ("page","abc"), ("page",1.5), ("page",""),
        ("limit",0), ("limit",21), ("limit","abc"), ("limit",""), ("limit",1.5),
    ])
    def test_negative_invalid_parameter(self, api, field, value):
        check(api.get("/dishes", params={field: value}), 422, code="INVALID_PARAM", field=field)


class TestReq02Filter:
    @pytest.mark.parametrize("category,expected", [
        ("RICE", [1,2]), ("noodle", [3,4,5]), ("DrInK", [6,7,8]), ("SNACK", [9,10])
    ])
    def test_positive_category_filter(self, api, category, expected):
        data = check(api.get("/dishes", params={"category": category}), 200, DISH_PAGE)
        assert [d["id"] for d in data["items"]] == expected
        assert data["total"] == len(expected)
        assert all(d["category"] == category.upper() for d in data["items"])

    def test_positive_available_only(self, api):
        body = check(api.get("/dishes", params={"available": "true", "limit": 20}), 200, DISH_PAGE)
        assert body["total"] == 9
        assert {d["id"] for d in body["items"]} == set(range(1,11)) - {8}
        assert all(d["stock"] > 0 and d["available"] is True for d in body["items"])

    def test_edge_combined_filter(self, api):
        data = check(api.get("/dishes", params={"category":"drink","available":"true","limit":1,"page":2}), 200, DISH_PAGE)
        assert [d["id"] for d in data["items"]] == [7]
        assert (data["total"], data["total_pages"]) == (2,2)

    @pytest.mark.parametrize("category", ["OTHER","123"])
    def test_negative_unknown_category(self, api, category):
        check(api.get("/dishes", params={"category": category}), 422, code="INVALID_PARAM", field="category")


class TestReq03DishDetail:
    def test_positive_detail_matches_seed(self, api):
        body = check(api.get("/dishes/1"), 200, DISH)
        assert body == {"id":1,"name":"Cơm gà xối mỡ","category":"RICE","price":35000,"stock":20,"available":True}

    @pytest.mark.parametrize("did,quantity,expected", [(8,0,False),(10,2,True)])
    def test_edge_available_matches_stock(self, api, did, quantity, expected):
        body = check(api.get(f"/dishes/{did}"), 200, DISH)
        assert body["id"] == did and body["stock"] == quantity
        assert body["available"] is expected

    def test_negative_missing_dish(self, api):
        check(api.get("/dishes/999999"), 404, code="DISH_NOT_FOUND")

    @pytest.mark.parametrize("value", ["abc", "1.2", "²"])
    def test_negative_nonnumeric_id(self, api, value):
        check(api.get(f"/dishes/{value}"), 422, code="INVALID_PARAM", field="id")
