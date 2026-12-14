"""Contract estimates only. Each contract contributes one order on its start date."""
import csv
import io
from typing import Literal

from fastapi import APIRouter, Depends, Query, Response

from .db import get_conn
from .deps import get_current_staff
from .tableau import workbook

router = APIRouter()

HISTORY = """
WITH months AS (
    SELECT m::date AS month,
           least(current_date, (m + interval '1 month - 1 day')::date) AS as_of
    FROM generate_series(date_trunc('month', current_date) - (%s - 1) * interval '1 month',
                         date_trunc('month', current_date), interval '1 month') m
), contracts AS (
    SELECT 'Subscription' AS service, s.start_date, s.end_date,
           CASE WHEN s.billing_cycle = 'annual' THEN p.annual_price / 12
                ELSE p.monthly_price END AS monthly
    FROM municipal_subscriptions s JOIN subscription_plans p USING (plan_id)
    WHERE s.municipality_id = %s AND (s.status = 'active'
          OR (s.status = 'expired' AND s.end_date < current_date))
    UNION ALL
    SELECT 'Advertising', start_date, end_date, monthly_fee FROM ads
    WHERE status = 'active' OR (status = 'ended' AND end_date < current_date)
)
SELECT to_char(m.month, 'YYYY-MM') AS month, services.service,
       count(c.start_date) FILTER (WHERE c.start_date >= m.month) AS orders,
       round(coalesce(sum(c.monthly) FILTER (
           WHERE c.end_date IS NULL OR c.end_date >= m.as_of), 0), 2) AS revenue
FROM months m CROSS JOIN (VALUES ('Subscription'), ('Advertising')) services(service)
LEFT JOIN contracts c ON c.service = services.service AND c.start_date <= m.as_of
                      AND (c.end_date IS NULL OR c.end_date >= m.month)
GROUP BY m.month, services.service ORDER BY m.month, services.service DESC
"""


@router.get("/api/staff/reports/revenue")
def history(months: int = Query(12, ge=1, le=12),
            service: Literal["All", "Subscription", "Advertising"] = "All",
            export: Literal["json", "csv", "twbx"] = "json",
            staff: dict = Depends(get_current_staff), conn=Depends(get_conn)):
    rows = conn.execute(HISTORY, (months, staff["municipality_id"])).fetchall()
    if service != "All":
        rows = [row for row in rows if row["service"] == service]
    if export == "json":
        return rows
    buf = io.StringIO()
    writer = csv.DictWriter(buf, fieldnames=["month", "service", "orders", "revenue"])
    writer.writeheader()
    writer.writerows(rows)
    data = buf.getvalue().encode()
    packaged = export == "twbx"
    return Response(workbook(data) if packaged else data,
                    media_type="application/octet-stream" if packaged else "text/csv",
                    headers={"Content-Disposition": f'attachment; filename="opengym-revenue.{export}"',
                             "Cache-Control": "private, no-store"})
