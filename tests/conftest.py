import os

# Must be set before the app is imported. CI points this at a Postgres service container;
# locally it falls back to a throwaway SQLite file so `pytest` works with zero setup.
os.environ["DATABASE_URL"] = os.getenv("TEST_DATABASE_URL", "sqlite:///./test.db")
os.environ.setdefault("SECRET_KEY", "test-secret-key-that-is-at-least-32-bytes-long")

import pytest  # noqa: E402
from fastapi.testclient import TestClient  # noqa: E402

from app.database import Base, engine  # noqa: E402
from app.main import app  # noqa: E402


@pytest.fixture(autouse=True)
def _fresh_schema():
    Base.metadata.drop_all(bind=engine)
    Base.metadata.create_all(bind=engine)
    yield


@pytest.fixture()
def client():
    return TestClient(app)


@pytest.fixture()
def auth_headers(client):
    creds = {"email": "alice@example.com", "password": "supersecret1"}
    client.post("/auth/register", json=creds)
    res = client.post("/auth/login", data={"username": creds["email"], "password": creds["password"]})
    return {"Authorization": f"Bearer {res.json()['access_token']}"}


@pytest.fixture()
def make_product(client, auth_headers):
    def _make(sku="SKU-1", name="Widget", price="10.00", stock=5):
        res = client.post(
            "/products",
            json={"sku": sku, "name": name, "price": price, "stock": stock},
            headers=auth_headers,
        )
        assert res.status_code == 201, res.text
        return res.json()

    return _make
