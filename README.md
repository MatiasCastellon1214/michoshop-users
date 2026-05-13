# Microshop-Users (user-service)

FastAPI microservice for **user accounts** in the Microshop stack. It stores users in **PostgreSQL**, exposes a **REST + OpenAPI** API, hashes passwords with **bcrypt**, and protects most routes with **JWT** (Bearer). Intended as the reference identity service before you add **product** and **order** services.

## Features

| Feature | Description |
|--------|-------------|
| Registration | `POST /users` is **public** (signup). New users get `is_admin=false`. |
| Login | `POST /auth/token` (form `username`, `password`) returns a JWT `access_token`. |
| Profile | `GET /users/me` returns the authenticated user (no numeric id in the URL). |
| CRUD by id | `GET` / `PATCH` / `DELETE /users/{id}` for **self** or **admin**. |
| List users | `GET /users` — **admin only**, paginated with `skip` and `limit`. |
| Admin fields | Only **admins** may send `is_active` or `is_admin` in `PATCH` bodies (any user). |
| Health | `GET /health` (liveness), `GET /ready` (DB connectivity). |
| Migrations | **Alembic** for schema versioning. |
| Tests | `pytest` with SQLite for fast local runs. |

## Tech stack

- Python **3.11+**
- **FastAPI**, **uvicorn**
- **SQLModel** + **SQLAlchemy 2**
- **psycopg** (v3) for PostgreSQL
- **passlib[bcrypt]** for passwords
- **python-jose** for JWT (HS256)
- **pydantic-settings** for configuration
- **Alembic** for migrations
- **pytest** + **httpx** for tests

## Repository layout

```
first-project_michoshop/
├── app/
│   ├── main.py
│   ├── core/                 # config (Settings), security (JWT, password hashing)
│   ├── db/config/            # engine, session, create_db_and_tables
│   ├── deps.py               # get_current_user, get_current_admin, require_self_or_admin
│   ├── models/users/
│   ├── schemas/users/        # UserCreate, UserUpdate, UserOut
│   ├── schemas/auth/         # Token
│   ├── routers/
│   │   ├── auth_router.py    # POST /auth/token
│   │   └── users/user_router.py
│   └── services/user_service.py
├── alembic/
├── tests/
├── requirements.txt
├── pytest.ini
├── alembic.ini
└── README.md
```

## Prerequisites

- Python 3.11+
- PostgreSQL with an **existing database** (the app creates **tables**, not the database).

```sql
CREATE DATABASE microshop_users;
```

## Configuration

Copy `.env.example` to `.env` and adjust.

Either **one URL**:

```env
DATABASE_URL=postgresql+psycopg://postgres:yourpassword@127.0.0.1:5432/microshop_users
```

Or **all** of:

```env
POSTGRES_USER=postgres
POSTGRES_PASSWORD=yourpassword
POSTGRES_HOST=127.0.0.1
POSTGRES_PORT=5432
POSTGRES_DB=microshop_users
```

JWT (use a long random secret outside development):

```env
JWT_SECRET=your-long-random-secret
JWT_ALGORITHM=HS256
ACCESS_TOKEN_EXPIRE_MINUTES=1440
```

If `DATABASE_URL` is set, it overrides the `POSTGRES_*` variables.

## Install and run

### Local development (without Docker)

```bash
python -m venv venv
# Windows: venv\Scripts\activate
# Unix:    source venv/bin/activate

pip install -r requirements.txt
```

Apply migrations (recommended once you rely on Alembic):

```bash
alembic upgrade head
```

Start the API:

```bash
uvicorn app.main:app --reload
```

Open **Swagger UI**: [http://127.0.0.1:8000/docs](http://127.0.0.1:8000/docs)

### With Docker

Ensure you have Docker and Docker Compose installed.

1. Copy `.env.example` to `.env` (adjust if needed).
2. Build and run:

```bash
docker-compose up --build
```

The app will be available at [http://localhost:8000/docs](http://localhost:8000/docs).

To run migrations inside the container:

```bash
docker-compose exec user-service alembic upgrade head
```

To stop:

```bash
docker-compose down
```

On startup, the app still runs `create_db_and_tables()` for convenience in development; use **Alembic** as the source of truth for schema when you collaborate or deploy.

## API summary

| Method | Path | Auth | Description |
|--------|------|------|-------------|
| `GET` | `/health` | No | Liveness. |
| `GET` | `/ready` | No | Readiness (DB `SELECT 1`). |
| `POST` | `/auth/token` | No | OAuth2 password form: `username`, `password` → JWT. |
| `POST` | `/users` | No | Register user (`username`, `email`, `password`). |
| `GET` | `/users/me` | Bearer | Current user profile. |
| `GET` | `/users` | Admin | Paginated list (`skip`, `limit`). |
| `GET` | `/users/{id}` | Bearer | Self or admin. |
| `PATCH` | `/users/{id}` | Bearer | Self or admin. `is_active` / `is_admin` **only if admin**. |
| `DELETE` | `/users/{id}` | Bearer | Self or admin. |

Responses use **`UserOut`**: `id`, `username`, `email`, `is_active`, `is_admin`, `created_at` (never `password`).

## First admin (Postman / Yaak / SQL)

There is no bootstrap endpoint. The first **admin** must be granted in the database (non-admins cannot set `is_admin` on themselves via the API).

After registering a user (e.g. `POST /users`):

```sql
UPDATE users SET is_admin = true WHERE username = 'your_admin_username';
```

Then log in with that user and use the JWT. That admin may `PATCH /users/{other_user_id}` with `{"is_admin": true}` or `{"is_active": false}` to manage other accounts.

## Using JWT (Postman / Yaak)

1. **Register** — `POST /users` with JSON body.
2. **Login** — `POST /auth/token` with body type **x-www-form-urlencoded**: fields `username`, `password`.
3. Copy `access_token`.
4. For protected routes, set header **`Authorization`**: `Bearer <access_token>`.

In Swagger, use **Authorize** and paste the raw token (or `Bearer …` depending on UI).

## Tests

```bash
pytest
```

Tests force a temporary SQLite file and a test `JWT_SECRET` via `tests/conftest.py` so they do not require PostgreSQL.

## Working with future services (orders, products)

- **User id** in JWT `sub` is the stable identifier other services should store on orders (`user_id` foreign key conceptually).
- **Validate a user** today: call this service with a JWT (e.g. admin or the same user) or add later an **internal** endpoint secured with mTLS or a shared **service API key** (not implemented here).
- **Events** (e.g. `UserDeleted`) are optional; add a message broker when order-service needs to react asynchronously.

## License

Not specified; add a `LICENSE` file if you distribute the project.
