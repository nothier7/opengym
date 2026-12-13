# Resident reviews and reports (Seat 3)

## Routes

| Method and path | Who | Result |
| --- | --- | --- |
| `GET /api/gyms/{gym_id}/reviews` | anyone | The gym's reviews, newest first. |
| `POST /api/gyms/{gym_id}/reviews` | resident | Body `{rating, comment, photo_url}`; `comment` and `photo_url` are optional. 201 with the created review. |
| `POST /api/maintenance-requests` | resident | Body `{gym_id, equipment_type_id, description}`. 201 with the created request, `status: "open"`. |
| `GET /api/me/maintenance-requests` | resident | The signed-in resident's requests, newest first. |

Rows use the README contract fields. A review's `photo_url` is a link to an image hosted elsewhere: only an absolute https link to a named host, with no spaces, username or password, up to 2,048 characters, is accepted (see `api/photos.py`), and a blank link is stored as no photo. Reviews add `reviewer_name` ("Maya B."); requests add `gym_name` and `equipment_name`, the same extras as the staff queue.

| Status | When |
| --- | --- |
| 401 | Not signed in. |
| 403 | A staff account tried a resident route. |
| 404 | The gym does not exist. |
| 422 | Rating outside 1–5, blank or over-1000-character text, or equipment that gym doesn't have. |

The user always comes from the signed-in account; a `user_id` in the body is ignored.

## Run locally

From the repository root, with `DATABASE_URL` in `.env` pointing at a database loaded with `db/`:

```sh
python -m venv .venv
.venv\Scripts\activate            # macOS/Linux: source .venv/bin/activate
pip install -r api/resident/requirements.txt
uvicorn api.resident.dev_app:app --reload --port 8001
```

Port 8001 lets it run next to the staff launcher on 8000. The dev launcher turns on the `X-Dev-User-Id` test header (1 = Maya, 2 = Evan, 3 = Sam, staff); the screen at `/resident.html` sends it. Outside `dev_app.py` the header is ignored unless `OPENGYM_DEV_AUTH=1` is set, so the router fails closed. `dev_app.py` also has a stand-in for Seat 2's `GET /api/gyms/{gym_id}` until `api/discovery` exists.

## Tests

The tests drop and rebuild the schema in `TEST_DATABASE_URL`, and refuse to run unless it is a local database.

```sh
createdb opengym_test
set TEST_DATABASE_URL=postgresql://postgres:PASSWORD@localhost:5432/opengym_test
python -m pytest api/resident/tests
```

## Hand-off notes for Seat 5

- Register the router and the real dependencies, as for the staff routes:

  ```python
  from api.resident import router as resident_router
  from api.resident import deps as resident_deps
  app.include_router(resident_router)
  app.dependency_overrides[resident_deps.get_current_user] = auth.get_current_user
  app.dependency_overrides[resident_deps.get_conn] = db.get_conn
  ```

  `get_current_user` must return a dict with `user_id`, `role` and `municipality_id`, the same shape `api/staff` expects.
- `dev_app.py` is a temporary launcher. Delete it once the router is in the shared app.
