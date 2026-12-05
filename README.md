# Order & Inventory Management API

REST API for managing products, stock and orders. Built with **FastAPI**, **PostgreSQL** (SQLAlchemy 2.0), **JWT auth**, tested with **pytest** and shipped through **GitHub Actions** and **Docker**.

**Live demo:** https://inventory-api-cxey.onrender.com/docs (free tier: the first request after idle takes about a minute to wake)

## Features

- JWT authentication (register / login / `me`), bcrypt password hashing
- Product CRUD with SKU uniqueness, search and `limit`/`offset` pagination
- **Transactional order placement**: stock check, stock decrement, order and line items commit atomically, or nothing changes
- Row-level locking (`SELECT ... FOR UPDATE`, ordered by id to avoid deadlocks) so concurrent orders can never oversell. A concurrency test proves it against real PostgreSQL
- Order cancellation returns stock exactly once
- Orders are scoped per user; other users get a 404
- Interactive OpenAPI docs at `/docs`

## Architecture

Order placement is designed for strict consistency and concurrency safety:
- **Pessimistic Row Locking**: When an order is placed, `_lock_products` executes `SELECT ... FOR UPDATE` on all requested products, ordered by `Product.id` to prevent deadlocks.
- **Atomic Transactions**: Stock checks, inventory decrements, order creation, and line items are committed within a single atomic database transaction (`db.commit()`), rolling back (`db.rollback()`) on any failure.
- **No Overselling**: Concurrent orders targeting the same SKU are serialized at the database row level, preventing overselling even under high concurrency (verified in `test_concurrency.py`).

## Endpoints

| Method | Path | Auth | Notes |
|---|---|---|---|
| POST | `/auth/register` | no | |
| POST | `/auth/login` | no | OAuth2 form: `username` = email |
| GET | `/auth/me` | yes | |
| GET | `/products` | no | `q`, `limit`, `offset` |
| GET | `/products/{id}` | no | |
| POST / PATCH / DELETE | `/products[/{id}]` | yes | |
| POST | `/orders` | yes | body: `{"items":[{"product_id":1,"quantity":2}]}` |
| GET | `/orders` | yes | your orders, paginated |
| GET | `/orders/{id}` | yes | |
| POST | `/orders/{id}/cancel` | yes | restores stock |
| GET | `/health` | no | used by Render health check |

## Run locally

```bash
# Option A: everything in Docker
docker compose up --build          # API on http://localhost:8000/docs

# Option B: Python + Docker Postgres
docker compose up -d db
python -m venv .venv && source .venv/bin/activate
pip install -r requirements-dev.txt
cp .env.example .env
uvicorn app.main:app --reload
```

## Tests

```bash
pytest                                                          # SQLite, zero setup
TEST_DATABASE_URL=postgresql://inventory:inventory@localhost:5432/inventory pytest   # real Postgres (incl. concurrency test)
```

CI (`.github/workflows/ci.yml`) runs the suite against a Postgres service container on every push, enforces 85% coverage, then builds the Docker image.

## Deploy for free (Render + Neon)

Render's free Postgres expires after 30 days, so the database lives on **Neon** (free plan, no expiry) and the API on **Render** (free web service).

1. **Neon**: create a project at neon.com, copy the connection string (`postgresql://...?sslmode=require`).
2. **Push this repo to GitHub** (public repos get unlimited free Actions minutes).
3. **Render**: *New +* > *Blueprint* > select the repo. It reads `render.yaml`.
4. When prompted, paste the Neon string as `DATABASE_URL`. `SECRET_KEY` is generated automatically.
5. Wait for the build, then open `https://<service>.onrender.com/docs`. Tables are created on first start.

Notes on free-tier behaviour:

- Render free services spin down after 15 minutes idle and take about a minute to wake. Open the URL before an interview or demo.
- Neon suspends idle compute after 5 minutes. The engine uses `pool_pre_ping` so the first request reconnects cleanly.
- Optional: a free uptime monitor pinging `/health` every 10 to 14 minutes keeps the service warm (watch Render's 750 free hours per month).

## Project layout

```
app/
  main.py          FastAPI app, /health, table bootstrap
  config.py        settings + DATABASE_URL normalisation
  database.py      engine / session
  models.py        User, Product, Order, OrderItem
  schemas.py       Pydantic request/response models
  security.py      bcrypt + JWT helpers
  deps.py          current-user dependency
  routers/         auth, products, orders
tests/             pytest suite (auth, products, orders, concurrency, config)
```

## Possible next steps

Alembic migrations, roles (admin vs customer), rate limiting, structured logging.
