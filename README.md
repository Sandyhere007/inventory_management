# Order & Inventory Management API

A REST API for managing products, inventory, and customer orders. Built with
FastAPI, SQLAlchemy 2.0, and PostgreSQL, with JWT authentication and
transaction-safe order processing.

**Live API documentation:** [Swagger UI](https://inventory-management-l5dh.onrender.com/docs)

> The demo runs on Render's free tier and may take around 50 seconds to respond
> after a period of inactivity.

## Features

- User registration and JWT-based authentication with bcrypt password hashing
- Product CRUD with unique SKUs, name/SKU search, and pagination
- Atomic multi-product orders: stock checks, inventory updates, and order
  records are committed together
- PostgreSQL row-level locking prevents concurrent orders from overselling
  inventory; product rows are locked in a stable order to reduce deadlocks
- Order cancellation restores stock once
- Orders are private to the authenticated user
- Interactive OpenAPI documentation at `/docs`

## Tech stack

- **API:** FastAPI, Pydantic
- **Database:** PostgreSQL, SQLAlchemy 2.0, psycopg 3
- **Authentication:** JWT, bcrypt
- **Tests:** pytest, pytest-cov
- **Deployment:** Docker, Render, Neon

## API endpoints

| Method | Endpoint | Authentication | Description |
|---|---|---|---|
| `POST` | `/auth/register` | No | Create an account |
| `POST` | `/auth/login` | No | Log in and receive a bearer token |
| `GET` | `/auth/me` | Yes | Get the current user |
| `GET` | `/products` | No | List products; supports `q`, `limit`, and `offset` |
| `GET` | `/products/{product_id}` | No | Get a product |
| `POST` | `/products` | Yes | Create a product |
| `PATCH` | `/products/{product_id}` | Yes | Update a product |
| `DELETE` | `/products/{product_id}` | Yes | Delete a product |
| `POST` | `/orders` | Yes | Place an order |
| `GET` | `/orders` | Yes | List the current user's orders |
| `GET` | `/orders/{order_id}` | Yes | Get one of the current user's orders |
| `POST` | `/orders/{order_id}/cancel` | Yes | Cancel an order and restore stock |
| `GET` | `/health` | No | Check service health |

For authenticated endpoints, send `Authorization: Bearer <access_token>`.
The login endpoint accepts form data with `username` set to the account email
and a `password`.

## Run locally

### Option 1: Run the whole stack with Docker Compose

Requires Docker Desktop (or Docker Engine with the Compose plugin).

```powershell
git clone https://github.com/Sandyhere007/inventory_management.git
cd inventory_management
docker compose up --build
```

The API will be available at <http://localhost:8000>, with interactive
documentation at <http://localhost:8000/docs>. Stop the containers with
`Ctrl+C`; run `docker compose down` to stop and remove the containers.

### Option 2: Run the API in a Python virtual environment

Requires Python 3.12 and Docker. From the project directory, start PostgreSQL:

```powershell
docker compose up -d db
```

Create and activate a virtual environment, then install the development
dependencies:

```powershell
python -m venv .venv
.\.venv\Scripts\Activate.ps1
pip install -r requirements-dev.txt
Copy-Item .env.example .env
```

On macOS or Linux, activate the environment with
`source .venv/bin/activate` and copy the settings file with `cp .env.example .env`.
Before using this setup beyond local development, replace `SECRET_KEY` in `.env`
with a long, random value.

Start the API:

```powershell
uvicorn app.main:app --reload
```

The API and docs will be at <http://localhost:8000> and
<http://localhost:8000/docs>.

## Run tests

Run the test suite with SQLite (no separate database setup required):

```powershell
pytest
```

The concurrency test uses PostgreSQL row-level locking and is skipped when
tests run against SQLite. To run the full suite against the PostgreSQL service
from Docker Compose:

```powershell
docker compose up -d db
$env:TEST_DATABASE_URL = "postgresql://inventory:inventory@localhost:5432/inventory"
pytest
```

In the CI workflow, tests run against PostgreSQL, require at least 85% coverage,
and the Docker image is built on pushes and pull requests.

## Deployment

The project includes a Render Blueprint in [`render.yaml`](render.yaml). The
deployed API uses Render for the web service and Neon for PostgreSQL:

1. Create a PostgreSQL project on Neon and copy its connection string.
2. Push this repository to GitHub.
3. In Render, create a new Blueprint and select the repository.
4. Set `DATABASE_URL` to the Neon connection string when prompted. Render
   generates `SECRET_KEY` from the Blueprint configuration.
5. After deployment, open `https://<your-service>.onrender.com/docs`.

Keep database URLs and secret keys private. Do not commit your `.env` file.

## Project structure

```text
app/
  main.py             FastAPI application and health endpoint
  config.py           Environment-based settings
  database.py         SQLAlchemy engine and session setup
  models.py           User, product, order, and order-item models
  schemas.py          Request and response schemas
  security.py         Password hashing and JWT helpers
  deps.py             Authentication dependencies
  routers/            Authentication, product, and order endpoints
tests/                API, configuration, and concurrency tests
docker-compose.yml    Local API and PostgreSQL services
Dockerfile            Production container image
render.yaml           Render deployment configuration
```

## Author

**Sandeep Patidar** · [@Sandyhere007](https://github.com/Sandyhere007)
