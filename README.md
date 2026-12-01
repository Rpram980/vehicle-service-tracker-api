# Vehicle Service Tracker API

[![CI](https://github.com/Rpram980/vehicle-service-tracker-api/actions/workflows/ci.yml/badge.svg)](https://github.com/Rpram980/vehicle-service-tracker-api/actions/workflows/ci.yml)
![Python](https://img.shields.io/badge/python-3.11%2B-3776AB?logo=python&logoColor=white)
![FastAPI](https://img.shields.io/badge/FastAPI-009688?logo=fastapi&logoColor=white)
![PostgreSQL](https://img.shields.io/badge/PostgreSQL-4169E1?logo=postgresql&logoColor=white)
![SQLAlchemy](https://img.shields.io/badge/SQLAlchemy-2.0-D71F00)
![Pydantic](https://img.shields.io/badge/Pydantic-v2-E92063?logo=pydantic&logoColor=white)
![Docker](https://img.shields.io/badge/Docker-2496ED?logo=docker&logoColor=white)
![Coverage](https://img.shields.io/badge/coverage-95%25%2B-brightgreen)

A REST API where users register, add their vehicles, log service/maintenance records, and decode
any VIN through the free [NHTSA vPIC API](https://vpic.nhtsa.dot.gov/api/).

## Features

- **JWT authentication** â€“ register / login, bcrypt-hashed passwords.
- **Vehicles** â€“ full CRUD, strictly scoped to the owner; globally unique VIN.
- **VIN decoding** â€“ `GET /vehicles/decode/{vin}` calls NHTSA (timeout + error mapping), and
  `auto_fill_from_vin` fills make / model / year / body type when creating a vehicle.
- **Service records** â€“ CRUD with `service_type`, `date`, `odometer_km`, `cost`, `notes`.
- **Summary** â€“ `GET /vehicles/{id}/summary` returns total cost, last service date and count using a
  single SQL aggregate query.
- **Pagination & filtering** â€“ `limit` / `offset`, filter by `service_type` and date range.
- **Consistent errors** â€“ every failure is `{"error": {"code", "message", "details"}}`.
- **Ops** â€“ `/health` (pings the DB), structured logging, Docker, Alembic migrations, CI.

## Architecture

```mermaid
flowchart LR
    Client([Client]) -->|HTTP + JWT| Routers

    subgraph App["FastAPI application"]
        Routers["api/routers<br/>(HTTP only)"] --> Services["services<br/>(business logic)"]
        Services --> Repos["repositories<br/>(DB access)"]
        Services --> VinSvc["VinDecoderService<br/>(httpx)"]
        Routers -.-> Schemas["schemas<br/>(Pydantic v2)"]
        Repos --> Models["models<br/>(SQLAlchemy 2.0)"]
        Core["core<br/>config Â· security Â· exceptions"] -.-> Routers
        Core -.-> Services
    end

    Repos --> DB[(PostgreSQL)]
    VinSvc -->|"GET DecodeVinValues"| NHTSA[(NHTSA vPIC API)]
    Alembic["Alembic migrations"] --> DB
```

```
app/
â”œâ”€â”€ api/          routers, dependencies, global exception handlers
â”œâ”€â”€ core/         settings, JWT/password security, domain exceptions, logging, VIN rules
â”œâ”€â”€ db/           declarative base, engine and session factory
â”œâ”€â”€ models/       SQLAlchemy ORM models (User, Vehicle, ServiceRecord)
â”œâ”€â”€ repositories/ one repository class per aggregate (all SQL lives here)
â”œâ”€â”€ schemas/      Pydantic request/response models
â””â”€â”€ services/     business logic classes (Auth, Vehicle, ServiceRecord, VinDecoder)
```

## Tech stack

Python 3.11+ Â· FastAPI Â· PostgreSQL Â· SQLAlchemy 2.0 Â· Alembic Â· Pydantic v2 Â· python-jose Â·
passlib/bcrypt Â· httpx Â· PyTest (+ pytest-cov) Â· Ruff Â· Docker / docker-compose Â· GitHub Actions

## Setup

### Option A â€“ Docker (one command)

```bash
docker compose up --build
```

The API is available at <http://localhost:8000> (Swagger UI at <http://localhost:8000/docs>).
Migrations run automatically on start. For anything beyond local use, copy `.env.example` to `.env`
and set a real `SECRET_KEY`.

### Option B â€“ Local

Requires Python 3.11+ and a running PostgreSQL.

```bash
python -m venv .venv
source .venv/bin/activate            # Windows: .venv\Scripts\activate
pip install -r requirements-dev.txt

cp .env.example .env                 # then edit SECRET_KEY / DATABASE_URL
createdb vehicle_tracker             # or create it any way you like

alembic upgrade head
uvicorn app.main:app --reload
```

## API examples

Interactive docs: **<http://localhost:8000/docs>** (ReDoc at `/redoc`).

```bash
# Register and log in (login is form-encoded; the email goes in `username`)
curl -X POST localhost:8000/auth/register -H "Content-Type: application/json" \
     -d '{"email":"me@example.com","password":"s3cretpass!"}'

TOKEN=$(curl -s -X POST localhost:8000/auth/login \
     -d "username=me@example.com&password=s3cretpass!" | python -c "import sys,json;print(json.load(sys.stdin)['access_token'])")

# Decode a VIN via NHTSA
curl -H "Authorization: Bearer $TOKEN" localhost:8000/vehicles/decode/1HGCM82633A004352

# Create a vehicle, auto-filling make/model/year from the VIN
curl -X POST localhost:8000/vehicles -H "Authorization: Bearer $TOKEN" \
     -H "Content-Type: application/json" \
     -d '{"vin":"1HGCM82633A004352","auto_fill_from_vin":true}'

# Log a service
curl -X POST localhost:8000/vehicles/1/services -H "Authorization: Bearer $TOKEN" \
     -H "Content-Type: application/json" \
     -d '{"service_type":"Oil change","service_date":"2025-01-15","odometer_km":42000,"cost":"49.99","notes":"5W-30"}'

# List with filters + pagination
curl -H "Authorization: Bearer $TOKEN" \
     "localhost:8000/vehicles/1/services?service_type=oil%20change&date_from=2025-01-01&limit=10&offset=0"

# Summary: total cost, last service date, count
curl -H "Authorization: Bearer $TOKEN" localhost:8000/vehicles/1/summary
```

| Method | Path | Description |
| --- | --- | --- |
| GET | `/health` | Liveness + DB check |
| POST | `/auth/register` Â· `/auth/login` | Create account Â· get JWT |
| POST/GET | `/vehicles` | Create Â· list (paginated) |
| GET | `/vehicles/decode/{vin}` | Decode VIN via NHTSA |
| GET/PUT/DELETE | `/vehicles/{id}` | Read Â· update Â· delete |
| GET | `/vehicles/{id}/summary` | Aggregated stats |
| POST/GET | `/vehicles/{id}/services` | Create Â· list (filter + paginate) |
| PUT/DELETE | `/services/{id}` | Update Â· delete a record |

Other users' vehicles/records return `404` (not `403`) so IDs cannot be probed.

## Running the tests

Tests use a **separate database** (`TEST_DATABASE_URL`, default `vehicle_tracker_test`; it is created
automatically if missing) and the NHTSA API is fully mocked.

```bash
pytest                      # runs ~50 tests and prints the coverage report (fails under 85%)
```

With the Docker Postgres from `docker compose up db` running, the default URL works as-is. To use
another database: `TEST_DATABASE_URL=postgresql+psycopg://user:pass@host/dbname pytest`.

Lint: `ruff check . && ruff format --check .`

## Deploying to AWS EC2

1. Launch an Ubuntu 22.04 EC2 instance (t3.small is plenty). Security group: allow 22 (your IP only)
   and 80/443 (or 8000 while testing).
2. Install Docker: `sudo apt update && sudo apt install -y docker.io docker-compose-v2 && sudo usermod -aG docker $USER`
   (log out and back in).
3. Clone the repo and create the environment file:
   ```bash
   git clone https://github.com/Rpram980/vehicle-service-tracker-api.git && cd vehicle-service-tracker-api
   cp .env.example .env
   # set a strong SECRET_KEY and POSTGRES_PASSWORD
   ```
4. `docker compose up -d --build` â€“ migrations run on container start.
5. Put Nginx (or an ALB) in front for TLS (e.g. Let's Encrypt via `certbot`) and proxy to port 8000.
   For production, consider RDS instead of the Postgres container and remove the published `5432` port.

## What I learned

- Keeping **routers thin** and pushing logic into service classes and SQL into repositories made the
  code easy to test and made ownership checks (always scope queries by `owner_id`) hard to forget.
- SQLAlchemy 2.0's typed `Mapped[...]` models, plus a **naming convention** for constraints, keep
  Alembic migrations deterministic.
- Calling third-party APIs needs **explicit timeouts and error mapping**: NHTSA being slow or down
  becomes a clean `504`/`502` instead of a hung request or a stack trace.
- Dependency injection in FastAPI makes it trivial to swap the real NHTSA client for a fake in tests.
- Returning `404` instead of `403` for other users' resources avoids leaking which IDs exist.
- Doing totals in the database (`SUM`, `MAX`, `COUNT`) beats loading rows into Python, and money
  belongs in `Numeric`/`Decimal`, never floats.
- A consistent error envelope and global handlers give clients one predictable shape to parse.
