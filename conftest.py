"""Client HTTP thật, cấu hình từ môi trường, fixture token và factory dọn dữ liệu."""
import os
from uuid import uuid4

import pytest
import requests


TIMEOUT = 5


class ApiClient(requests.Session):
    def __init__(self):
        super().__init__()
        self.base_url = os.environ["API_BASE"].rstrip("/")

    def request(self, method, path, **kwargs):
        kwargs.setdefault("timeout", TIMEOUT)
        return super().request(method, self.base_url + path, **kwargs)


@pytest.fixture(scope="session")
def api():
    with ApiClient() as client:
        yield client


def account(role):
    email, password = os.environ.get(f"{role}_EMAIL"), os.environ.get(f"{role}_PASSWORD")
    if not email or not password:
        pytest.exit(f"Chưa đặt biến môi trường {role}_EMAIL / {role}_PASSWORD")
    return {"email": email, "password": password}


def bearer(api, role):
    r = api.post("/auth/login", json=account(role))
    assert r.status_code == 200, f"Không đăng nhập được {role}: {r.status_code}"
    return {"Authorization": f"Bearer {r.json()['access_token']}"}


@pytest.fixture(scope="session")
def staff_headers(api):
    return bearer(api, "STAFF")


@pytest.fixture(scope="session")
def sv1_headers(api):
    return bearer(api, "SV1")


@pytest.fixture(scope="session")
def sv2_headers(api):
    return bearer(api, "SV2")


def dish_payload(**changes):
    return {"name": "Test " + uuid4().hex[:12], "category": "SNACK",
            "price": 25000, "stock": 20, **changes}


@pytest.fixture
def create_dish(api, staff_headers):
    created = []

    def create(**changes):
        payload = dish_payload(**changes)
        r = api.post("/dishes", json=payload, headers=staff_headers)
        if r.status_code == 201:
            created.append(r.json()["id"])
        return payload, r

    yield create
    for did in reversed(created):
        r = api.delete(f"/dishes/{did}", headers=staff_headers)
        assert r.status_code in (204, 404), f"Cleanup dish {did}: {r.status_code}"


@pytest.fixture
def order(api, sv1_headers, staff_headers, create_dish):
    created = []

    def place(headers=None, items=None):
        if items is None:
            _, dish = create_dish()
            assert dish.status_code == 201
            items = [{"dish_id": dish.json()["id"], "quantity": 1}]
        r = api.post("/orders", json={"items": items}, headers=sv1_headers if headers is None else headers)
        if r.status_code == 201:
            created.append(r.json()["id"])
        return r

    yield place
    for oid in reversed(created):
        current = api.get(f"/orders/{oid}", headers=staff_headers)
        assert current.status_code == 200
        if current.json()["status"] == "PENDING":
            r = api.post(f"/orders/{oid}/cancel", headers=staff_headers)
            assert r.status_code == 200, f"Cleanup order {oid}: {r.status_code}"


@pytest.fixture
def fresh_dish(create_dish):
    _, r = create_dish()
    assert r.status_code == 201
    return r.json()
