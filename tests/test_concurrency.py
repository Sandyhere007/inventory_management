from concurrent.futures import ThreadPoolExecutor

import pytest

from app.database import engine

pytestmark = pytest.mark.skipif(
    engine.dialect.name == "sqlite", reason="row-level locking (SELECT ... FOR UPDATE) needs PostgreSQL"
)


def test_concurrent_orders_never_oversell(client, auth_headers, make_product):
    product = make_product(sku="LAST-ONE", stock=1)
    body = {"items": [{"product_id": product["id"], "quantity": 1}]}

    with ThreadPoolExecutor(max_workers=5) as pool:
        results = list(pool.map(lambda _: client.post("/orders", json=body, headers=auth_headers), range(5)))

    codes = sorted(r.status_code for r in results)
    assert codes == [201, 409, 409, 409, 409]
    assert client.get(f"/products/{product['id']}").json()["stock"] == 0
