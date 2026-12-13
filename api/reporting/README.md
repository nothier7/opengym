# Seat 6: reporting and revenue API

| Route | Who | Returns |
| --- | --- | --- |
| `GET /api/staff/reports/maintenance` | staff | `gym_id, gym_name, status, request_count` |
| `GET /api/staff/reports/maintenance.csv` | staff | the same rows as CSV |
| `GET /api/staff/revenue` | staff | `plan_name, billing_cycle, price, start_date, end_date` |
| `GET /api/staff/advertising` | staff | `partner_name, monthly_fee` for active platform campaigns in the integrated app |
| `GET /api/ads/active` | public | `partner_name, image_url` |

Maintenance and plan queries are scoped to the signed-in staff member's municipality. Ads are platform-wide.

## Run

From the repository root, after loading the database (see `db/Deb API contract.md`):

```sh
python -m venv .venv
.venv/bin/pip install -r api/reporting/requirements.txt
.venv/bin/uvicorn api.reporting.dev_app:app --reload
```

The screen is at `/reporting.html` on the Vite server. Without
`VITE_API_BASE_URL` it shows sample data.

Tests reload the demo seed, so use a local database only:

```sh
.venv/bin/pytest api/reporting/tests
```

## For Seat 5

- Register `router` from `api.reporting`.
- Override `get_current_user` in `api/reporting/deps.py` with real auth, then delete `dev_app.py`.
- Call `setAuthToken(token)` from `reportingApi.js` after sign-in.
- Add a route for `ReportingPage`, then delete `web/reporting.html` and `devEntry.jsx`.
