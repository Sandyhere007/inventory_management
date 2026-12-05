def test_create_requires_auth(client):
    res = client.post("/products", json={"sku": "A", "name": "A", "price": "1.00", "stock": 1})
    assert res.status_code == 401


def test_create_and_get(client, make_product):
    p = make_product(sku="ABC-1", name="Blue Widget", price="12.50", stock=7)
    res = client.get(f"/products/{p['id']}")
    assert res.status_code == 200
    assert res.json()["sku"] == "ABC-1"
    assert float(res.json()["price"]) == 12.5


def test_duplicate_sku(client, auth_headers, make_product):
    make_product(sku="DUP")
    res = client.post(
        "/products", json={"sku": "DUP", "name": "x", "price": "1.00", "stock": 1}, headers=auth_headers
    )
    assert res.status_code == 409


def test_negative_stock_rejected(client, auth_headers):
    res = client.post(
        "/products", json={"sku": "N", "name": "n", "price": "1.00", "stock": -1}, headers=auth_headers
    )
    assert res.status_code == 422


def test_pagination_and_search(client, make_product):
    for i in range(25):
        make_product(sku=f"SKU-{i:02d}", name=f"Item {i}" if i % 5 else f"Special {i}")

    page1 = client.get("/products", params={"limit": 10, "offset": 0}).json()
    assert page1["total"] == 25
    assert len(page1["items"]) == 10

    page3 = client.get("/products", params={"limit": 10, "offset": 20}).json()
    assert len(page3["items"]) == 5

    found = client.get("/products", params={"q": "special"}).json()
    assert found["total"] == 5


def test_pagination_bounds(client):
    assert client.get("/products", params={"limit": 0}).status_code == 422
    assert client.get("/products", params={"limit": 1000}).status_code == 422
    assert client.get("/products", params={"offset": -1}).status_code == 422


def test_update(client, auth_headers, make_product):
    p = make_product()
    res = client.patch(f"/products/{p['id']}", json={"stock": 99, "name": "Renamed"}, headers=auth_headers)
    assert res.status_code == 200
    assert res.json()["stock"] == 99
    assert res.json()["name"] == "Renamed"


def test_not_found(client, auth_headers):
    assert client.get("/products/999").status_code == 404
    assert client.patch("/products/999", json={"stock": 1}, headers=auth_headers).status_code == 404
    assert client.delete("/products/999", headers=auth_headers).status_code == 404


def test_delete(client, auth_headers, make_product):
    p = make_product()
    assert client.delete(f"/products/{p['id']}", headers=auth_headers).status_code == 204
    assert client.get(f"/products/{p['id']}").status_code == 404


def test_cannot_delete_product_with_orders(client, auth_headers, make_product):
    p = make_product(stock=3)
    client.post("/orders", json={"items": [{"product_id": p["id"], "quantity": 1}]}, headers=auth_headers)
    res = client.delete(f"/products/{p['id']}", headers=auth_headers)
    assert res.status_code == 409
