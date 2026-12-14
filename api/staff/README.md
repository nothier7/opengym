# Staff queue, resolution, equipment and gym listings (Seat 4)

## Routes

| Method and path | Result |
| --- | --- |
| `GET /api/staff/maintenance-requests` | Requests at gyms in the signed-in staff member's municipality, open first, newest first. Optional `?status=open` or `?status=resolved`. |
| `GET /api/staff/maintenance-requests/summary` | `{open, resolved}` counts for your municipality. The Queue badge in the app header polls this. |
| `POST /api/staff/maintenance-requests/{request_id}/resolve` | Calls `resolve_maintenance_request(request_id, municipality_id)` and returns the updated request. Optionally accepts `{"condition_status":"good"|"fair"|"poor"}` to update the linked inventory and `resolution_note` (up to 1,000 characters, shown to the resident in My reports), both in the same transaction. |
| `GET /api/staff/reviews` | Reviews at your municipality's gyms, newest first, hidden ones included. Optional `?visibility=visible` or `?visibility=hidden`. |
| `POST /api/staff/reviews/{review_id}/hide` | Hides a review: it leaves the public review list and the gym's rating but stays on record with who hid it and when. |
| `POST /api/staff/reviews/{review_id}/unhide` | Shows a hidden review again. |
| `GET /api/staff/gyms` | Gyms in your municipality with their listing fields and equipment inventory. |
| `POST /api/staff/gyms` | Registers a gym in your municipality: `name`, `address`, `latitude`, `longitude`, optional `accessibility_info` and `photo_url` (an https link, checked by `api/photos.py`). 201 with the listing. |
| `PATCH /api/staff/gyms/{gym_id}` | Edits any of those fields. Only fields sent change. `photo_url: null` removes the photo. |
| `GET /api/staff/equipment-types` | Every equipment type, for the add form. |
| `POST /api/staff/gyms/{gym_id}/equipment` | Adds an existing type to your gym: `equipment_type_id`, `quantity` (1-999), `condition_status` (`good`, `fair` or `poor`). 201 with the new row. |
| `PATCH /api/staff/gyms/{gym_id}/equipment/{equipment_type_id}` | Changes `quantity` (0-999) and/or `condition_status` and stamps `updated_at`. Quantity 0 means out of service. |

Rows use Seat 3's request fields (`request_id`, `gym_id`, `equipment_type_id`, `description`, `status`, `created_at`, `resolved_at`) plus `gym_name`, `equipment_name`, and current `condition_status` for display.

| Status | When |
| --- | --- |
| 403 | The signed-in user is not staff. |
| 404 | The request does not exist **or belongs to another municipality**. Both cases look the same so staff cannot learn about other municipalities' requests. |
| 409 | The request is in your municipality but already resolved or withdrawn by the resident, the review is already hidden or visible, or the gym already lists that equipment type. |
| 422 | Invalid quantity or condition, unknown equipment type, an empty update, coordinates out of range, a blank name or address, a photo link that isn't a plain https link, or a `municipality_id` in the request. |

Equipment and listing routes treat a gym in another municipality like a missing gym (404). Gyms cannot be deleted, so reviews and reports stay attached. There is no delete: set quantity to 0 instead, so past reports keep their equipment. Migration 004 then rejects new reports for it.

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

Requests can be `open`, `resolved` or `withdrawn` (migration 005). The queue and its summary include withdrawn requests, and `?status=withdrawn` filters to them. A withdrawn request cannot be resolved.
