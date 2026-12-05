def _stock(client, product_id):
    return client.get(f"/products/{product_id}").json()["stock"]


def _register(client, email):
    creds = {"email": email, "password": "supersecret1"}
    client.post("/auth/register", json=creds)
    res = client.post("/auth/login", data={"username": email, "password": creds["password"]})
    return {"Authorization": f"Bearer {res.json()['access_token']}"}


def test_place_order_decrements_stock_and_totals(client, auth_headers, make_product):
    a = make_product(sku="A", price="10.00", stock=5)
    b = make_product(sku="B", price="2.50", stock=10)

    res = client.post(
        "/orders",
        json={"items": [{"product_id": a["id"], "quantity": 2}, {"product_id": b["id"], "quantity": 4}]},
        headers=auth_headers,
    )
    assert res.status_code == 201
    body = res.json()
    assert body["status"] == "placed"
    assert float(body["total"]) == 30.0  # 2*10 + 4*2.5
    assert len(body["items"]) == 2
    assert _stock(client, a["id"]) == 3
    assert _stock(client, b["id"]) == 6


def test_duplicate_lines_are_merged(client, auth_headers, make_product):
    p = make_product(stock=5)
    res = client.post(
        "/orders",
        json={"items": [{"product_id": p["id"], "quantity": 1}, {"product_id": p["id"], "quantity": 2}]},
        headers=auth_headers,
    )
    assert res.status_code == 201
    assert len(res.json()["items"]) == 1
    assert res.json()["items"][0]["quantity"] == 3
    assert _stock(client, p["id"]) == 2


def test_insufficient_stock_is_atomic(client, auth_headers, make_product):
    """If ANY line fails, no stock may change and no order may be created."""
    ok = make_product(sku="OK", stock=10)
    low = make_product(sku="LOW", stock=1)

    res = client.post(
        "/orders",
        json={"items": [{"product_id": ok["id"], "quantity": 3}, {"product_id": low["id"], "quantity": 5}]},
        headers=auth_headers,
    )
    assert res.status_code == 409
    assert "LOW" in res.json()["detail"]
    assert _stock(client, ok["id"]) == 10
    assert _stock(client, low["id"]) == 1
    assert client.get("/orders", headers=auth_headers).json()["total"] == 0


def test_unknown_product(client, auth_headers):
    res = client.post("/orders", json={"items": [{"product_id": 12345, "quantity": 1}]}, headers=auth_headers)
    assert res.status_code == 404


def test_validation(client, auth_headers, make_product):
    p = make_product()
    assert client.post("/orders", json={"items": []}, headers=auth_headers).status_code == 422
    bad_qty = {"items": [{"product_id": p["id"], "quantity": 0}]}
    assert client.post("/orders", json=bad_qty, headers=auth_headers).status_code == 422


def test_orders_require_auth(client):
    assert client.post("/orders", json={"items": [{"product_id": 1, "quantity": 1}]}).status_code == 401
    assert client.get("/orders").status_code == 401


def test_list_paginated_and_scoped_to_user(client, auth_headers, make_product):
    p = make_product(stock=100)
    for _ in range(7):
        client.post("/orders", json={"items": [{"product_id": p["id"], "quantity": 1}]}, headers=auth_headers)

    other = _register(client, "carol@example.com")
    client.post("/orders", json={"items": [{"product_id": p["id"], "quantity": 1}]}, headers=other)

    mine = client.get("/orders", params={"limit": 5}, headers=auth_headers).json()
    assert mine["total"] == 7
    assert len(mine["items"]) == 5
    assert client.get("/orders", headers=other).json()["total"] == 1


def test_cannot_read_other_users_order(client, auth_headers, make_product):
    p = make_product(stock=5)
    order = client.post(
        "/orders", json={"items": [{"product_id": p["id"], "quantity": 1}]}, headers=auth_headers
    ).json()
    other = _register(client, "mallory@example.com")

    assert client.get(f"/orders/{order['id']}", headers=auth_headers).status_code == 200
    assert client.get(f"/orders/{order['id']}", headers=other).status_code == 404
    assert client.post(f"/orders/{order['id']}/cancel", headers=other).status_code == 404


def test_cancel_restores_stock_once(client, auth_headers, make_product):
    p = make_product(stock=5)
    order = client.post(
        "/orders", json={"items": [{"product_id": p["id"], "quantity": 3}]}, headers=auth_headers
    ).json()
    assert _stock(client, p["id"]) == 2

    res = client.post(f"/orders/{order['id']}/cancel", headers=auth_headers)
    assert res.status_code == 200
    assert res.json()["status"] == "cancelled"
    assert _stock(client, p["id"]) == 5

    again = client.post(f"/orders/{order['id']}/cancel", headers=auth_headers)
    assert again.status_code == 409
    assert _stock(client, p["id"]) == 5


def test_get_missing_order(client, auth_headers):
    assert client.get("/orders/999", headers=auth_headers).status_code == 404
