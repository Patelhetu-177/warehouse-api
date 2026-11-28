# Warehouse Management System — Backend API

Django REST Framework API for the 5×5 GridFlow Warehouse Management System.

- **API Repository**: https://github.com/Patelhetu-177/warehouse-api
- **UI Repository**: https://github.com/Patelhetu-177/warehouse-ui
- **Hosted API (Vercel)**: https://warehouse-api-beige.vercel.app
- **Hosted UI (Vercel)**: https://warehouse-ui-green.vercel.app

## Supported Python Version

- **Python 3.10+** (verified on Python 3.10.0)

## Local Setup & Execution

```bash
python -m venv .venv
# Windows: .venv\Scripts\activate
# Linux/macOS: source .venv/bin/activate
pip install -r requirements.txt
```

Run migrations and seed demo data:

```bash
export EVAL_ADMIN_USERNAME=demo_admin
export EVAL_ADMIN_PASSWORD=<your-local-password>
export EVAL_AUDITOR_USERNAME=demo_auditor
export EVAL_AUDITOR_PASSWORD=<your-local-password>
export EVAL_TECHNICIAN_USERNAME=demo_technician
export EVAL_TECHNICIAN_PASSWORD=<your-local-password>

python manage.py migrate --noinput
python manage.py seed_demo
python manage.py runserver 127.0.0.1:8000 --noreload
```

## Database Configuration (Local vs. Hosted)

- **Local / Evaluation (`SQLITE_PATH`)**: When `DATABASE_URL` is unset, Django uses SQLite and honours `SQLITE_PATH` (defaulting to `db.sqlite3` in the project root).
- **Hosted Deployment (`DATABASE_URL`)**: Deployed on Vercel Python Serverless Functions backed by **Neon PostgreSQL** via `DATABASE_URL` (`dj-database-url` + `psycopg2-binary` with `ssl_require=True` when `DJANGO_DEBUG=false`).
- **Material differences**: SQLite is single-file local storage suitable for evaluation; Neon PostgreSQL provides durable concurrent multi-request persistence across stateless serverless invocations.

## `evaluation.json`

`evaluation.json` configures `DJANGO_ALLOWED_HOSTS`, `CORS_ALLOWED_ORIGINS` (`{ui_url}`), `setup_commands` (`python manage.py seed_demo`), and `ready_path` (`/health/`).

## API Endpoints

- `GET /health/` — Unauthenticated DB readiness check
- `POST /api/auth/login/` — Obtain JWT access/refresh tokens + user role
- `POST /api/auth/refresh/` — Refresh access token
- `GET /api/auth/me/` — Current authenticated user
- `GET/POST /api/users/`, `PATCH/DELETE /api/users/<id>/`, `POST /api/users/<id>/reset-password/` — Admin-only user management
- `GET /api/warehouse/map/` — Full 5×5 floor state (`A1`–`E5`) and summary counts
- `GET /api/warehouse/pallets/<location_code>/` — Pallet details for an occupied location
- `POST /api/warehouse/load/` — Load pallet at `A1` and transfer to free storage location (Technician/Admin)
- `POST /api/warehouse/unload/` — Unload pallet back to `A1` and remove from stock (Technician/Admin)
- `GET /api/shuttle/` — Shuttle identifier, status, and battery percentage
- `GET /api/auditor/dashboard/` — Current counts, 7-day occupancy history, and pallet table (Auditor/Admin)

## Backend Test Suite

```bash
python manage.py test
```

Verified: `9/9` tests passing (auth, role permissions, `A1` protection, load/unload conflicts, and idempotent `seed_demo`).
