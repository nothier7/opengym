import csv
import io

REPORT = "/api/staff/reports/maintenance"


def _csv_rows(response):
    return list(csv.DictReader(io.StringIO(response.content.decode("utf-8-sig"))))


def test_report_only_covers_own_municipality(client, sign_in_as):
    sign_in_as(3, "staff", 1)
    rows = client.get(REPORT).json()
    assert [(r["gym_id"], r["status"], r["request_count"]) for r in rows] == [(1, "open", 1)]


def test_report_and_csv_follow_a_resolution(client, db, sign_in_as):
    sign_in_as(3, "staff", 1)
    db.execute("CALL resolve_maintenance_request(1, 1)")
    rows = client.get(REPORT).json()
    assert [(r["status"], r["request_count"]) for r in rows] == [("resolved", 1)]
    exported = _csv_rows(client.get(REPORT + ".csv"))
    assert exported == [{k: str(v) for k, v in row.items()} for row in rows]


def test_csv_neutralizes_formulas(client, db, sign_in_as):
    sign_in_as(3, "staff", 1)
    db.execute("UPDATE gyms SET name = '=1+1' WHERE gym_id = 1")
    assert _csv_rows(client.get(REPORT + ".csv"))[0]["gym_name"] == "'=1+1"


def test_revenue_uses_billing_cycle_price(client, db, sign_in_as):
    sign_in_as(3, "staff", 1)
    # Keep the dates current so the test does not expire with the seed.
    db.execute("UPDATE municipal_subscriptions SET end_date = CURRENT_DATE + 30")
    body = client.get("/api/staff/revenue").json()
    assert (body["plan_name"], body["billing_cycle"], body["price"]) == ("Community", "annual", 900)
    db.execute("UPDATE municipal_subscriptions SET billing_cycle = 'monthly'")
    assert client.get("/api/staff/revenue").json()["price"] == 89


def test_revenue_404_without_active_subscription(client, sign_in_as):
    sign_in_as(99, "staff", 2)
    assert client.get("/api/staff/revenue").status_code == 404


def test_residents_are_refused(client, sign_in_as):
    sign_in_as(1, "resident", None)
    for path in (REPORT, REPORT + ".csv", "/api/staff/revenue"):
        assert client.get(path).status_code == 403


def test_only_running_ads_are_public(client, db):
    assert client.get("/api/ads/active").json()[0]["partner_name"] == "Hudson Cycle & Repair"
    db.execute("UPDATE ads SET status = 'paused'")
    assert client.get("/api/ads/active").json() == []
