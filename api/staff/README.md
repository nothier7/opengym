# Staff queue and resolution (Seat 4)

## Routes

| Method and path | Result |
| --- | --- |
| `GET /api/staff/maintenance-requests` | Requests at gyms in the signed-in staff member's municipality, open first, newest first. Optional `?status=open` or `?status=resolved`. |
| `POST /api/staff/maintenance-requests/{request_id}/resolve` | Calls `resolve_maintenance_request(request_id, municipality_id)` and returns the updated request. |

Rows use Seat 3's request fields (`request_id`, `gym_id`, `equipment_type_id`, `description`, `status`, `created_at`, `resolved_at`) plus `gym_name` and `equipment_name` for display.

| Status | When |
| --- | --- |
| 403 | The signed-in user is not staff. |
| 404 | The request does not exist **or belongs to another municipality**. Both cases look the same so staff cannot learn about other municipalities' requests. |
| 409 | The request is in your municipality but already resolved. |

The municipality always comes from the signed-in account, never from the request.

## Run locally

From the repository root, with `DATABASE_URL` in `.env` pointing at a database loaded with `db/`:

```sh
python3 -m venv .venv
.venv/bin/pip install -r api/staff/requirements.txt
.venv/bin/uvicorn api.staff.dev_app:app --reload
```

## Tests

```sh
.venv/bin/python -m pytest api/staff/tests
```

The tests resolve requests and reload `db/seeds/demo_seed.sql` before and after each test, so they refuse to run unless `DATABASE_URL` points at a local database.

## Hand-off notes for Seat 5

- `deps.get_current_user` is a temporary stand-in that loads user `OPENGYM_DEV_USER_ID`. Only `dev_app.py` sets it (to 3, the seeded staff account); anywhere else every staff request gets 401 until real auth is plugged in. Replace it with the real bearer-token dependency, or register yours with `app.dependency_overrides[get_current_user] = ...`. It must return `user_id`, `role`, and `municipality_id`.
- `db.get_conn` can be swapped for a shared connection dependency that yields a psycopg connection with `dict_row`.
- `dev_app.py` is a temporary launcher. Delete it after `app.include_router(api.staff.router)` is in the shared app.
