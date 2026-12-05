def test_health(client):
    assert client.get("/health").json() == {"status": "ok"}


def test_root_redirects_to_docs(client):
    res = client.get("/", follow_redirects=False)
    assert res.status_code in (302, 307)
    assert res.headers["location"] == "/docs"


def test_register_login_me(client):
    res = client.post("/auth/register", json={"email": "Bob@Example.com", "password": "password123"})
    assert res.status_code == 201
    assert res.json()["email"] == "bob@example.com"

    login = client.post("/auth/login", data={"username": "bob@example.com", "password": "password123"})
    assert login.status_code == 200
    token = login.json()["access_token"]

    me = client.get("/auth/me", headers={"Authorization": f"Bearer {token}"})
    assert me.status_code == 200
    assert me.json()["email"] == "bob@example.com"


def test_duplicate_email_rejected(client):
    body = {"email": "bob@example.com", "password": "password123"}
    assert client.post("/auth/register", json=body).status_code == 201
    assert client.post("/auth/register", json=body).status_code == 409


def test_short_password_rejected(client):
    res = client.post("/auth/register", json={"email": "bob@example.com", "password": "short"})
    assert res.status_code == 422


def test_wrong_password(client):
    client.post("/auth/register", json={"email": "bob@example.com", "password": "password123"})
    res = client.post("/auth/login", data={"username": "bob@example.com", "password": "nope-nope"})
    assert res.status_code == 401


def test_unknown_user_login(client):
    res = client.post("/auth/login", data={"username": "ghost@example.com", "password": "password123"})
    assert res.status_code == 401


def test_protected_route_requires_token(client):
    assert client.get("/auth/me").status_code == 401
    assert client.get("/auth/me", headers={"Authorization": "Bearer garbage"}).status_code == 401
