"""Seat 6: maintenance report, CSV export, revenue and active ads."""

import csv
import io

import psycopg
from fastapi import APIRouter, Depends, HTTPException, Response

from .db import get_conn
from .deps import get_current_staff

router = APIRouter()

REPORT_COLUMNS = ["gym_id", "gym_name", "status", "request_count"]

REPORT_SQL = """
    SELECT g.gym_id, g.name AS gym_name, r.status, COUNT(*) AS request_count
    FROM maintenance_requests AS r
    JOIN gyms AS g ON g.gym_id = r.gym_id
    WHERE g.municipality_id = %s
    GROUP BY g.gym_id, g.name, r.status
    ORDER BY g.name, g.gym_id, r.status
"""

REVENUE_SQL = """
    SELECT p.name AS plan_name, s.billing_cycle,
           CASE s.billing_cycle
               WHEN 'monthly' THEN p.monthly_price
               ELSE p.annual_price
           END AS price,
           s.start_date, s.end_date
    FROM municipal_subscriptions AS s
    JOIN subscription_plans AS p ON p.plan_id = s.plan_id
    WHERE s.municipality_id = %s
      AND s.status = 'active'
      AND s.start_date <= CURRENT_DATE
      AND (s.end_date IS NULL OR s.end_date >= CURRENT_DATE)
    ORDER BY s.start_date DESC, s.subscription_id DESC
    LIMIT 1
"""

ADS_SQL = """
    SELECT p.name AS partner_name, a.image_url
    FROM ads AS a
    JOIN partners AS p ON p.partner_id = a.partner_id
    WHERE a.status = 'active'
      AND CURRENT_DATE BETWEEN a.start_date AND a.end_date
    ORDER BY a.ad_id
"""


def _report_rows(conn: psycopg.Connection, municipality_id: int) -> list[dict]:
    return conn.execute(REPORT_SQL, (municipality_id,)).fetchall()


def _excel_safe(value):
    """Stop Excel from running a text cell as a formula."""
    if isinstance(value, str) and value.startswith(("=", "+", "-", "@", "\t", "\r")):
        return "'" + value
    return value


@router.get("/api/staff/reports/maintenance")
def maintenance_report(
    staff: dict = Depends(get_current_staff),
    conn: psycopg.Connection = Depends(get_conn),
):
    return _report_rows(conn, staff["municipality_id"])


@router.get("/api/staff/reports/maintenance.csv")
def maintenance_report_csv(
    staff: dict = Depends(get_current_staff),
    conn: psycopg.Connection = Depends(get_conn),
):
    buffer = io.StringIO()
    writer = csv.DictWriter(buffer, fieldnames=REPORT_COLUMNS)
    writer.writeheader()
    for row in _report_rows(conn, staff["municipality_id"]):
        writer.writerow({key: _excel_safe(row[key]) for key in REPORT_COLUMNS})
    return Response(
        # The byte order mark tells Excel the file is UTF-8.
        content=buffer.getvalue().encode("utf-8-sig"),
        media_type="text/csv; charset=utf-8",
        headers={"Content-Disposition": 'attachment; filename="maintenance-report.csv"'},
    )


@router.get("/api/staff/revenue")
def revenue(
    staff: dict = Depends(get_current_staff),
    conn: psycopg.Connection = Depends(get_conn),
):
    row = conn.execute(REVENUE_SQL, (staff["municipality_id"],)).fetchone()
    if row is None:
        raise HTTPException(404, "No active subscription.")
    return {**row, "price": float(row["price"])}


@router.get("/api/ads/active")
def active_ads(conn: psycopg.Connection = Depends(get_conn)):
    return conn.execute(ADS_SQL).fetchall()
