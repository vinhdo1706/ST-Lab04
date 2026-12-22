"""Assertion dùng chung: kiểm hợp đồng trước, rồi kiểm giá trị riêng trong từng test."""
from jsonschema import Draft7Validator, FormatChecker
from schemas import ERROR


def check(response, status, schema=None, code=None, field=None):
    assert response.status_code == status, f"Expected {status}, actual {response.status_code}: {response.text}"
    assert response.elapsed.total_seconds() * 1000 < 500
    if status == 204:
        assert response.content == b""
        return None
    assert "application/json" in response.headers.get("Content-Type", "").lower()
    assert "traceback" not in response.text.lower()
    body = response.json()
    if status >= 400:
        Draft7Validator(ERROR).validate(body)
        assert body["error"]["code"] == code
        if field is not None:
            assert body["error"]["field"] == field
    elif schema is not None:
        Draft7Validator(schema, format_checker=FormatChecker()).validate(body)
    return body


def stock(api, did):
    from schemas import DISH
    return check(api.get(f"/dishes/{did}"), 200, DISH)["stock"]


def location(response, resource, body):
    assert response.headers.get("Location") == f"/{resource}/{body['id']}"
