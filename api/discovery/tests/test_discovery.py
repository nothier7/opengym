"""Discovery filter and distance tests.

They rebuild the public schema and an ``opengym`` schema in TEST_DATABASE_URL,
so point it at a throwaway local database only (never Supabase).
"""
import os
from pathlib import Path
from urllib.parse import urlparse

import psycopg
import pytest
from fastapi.testclient import TestClient
from psycopg import sql

from api.main import app, use_database
from api.staff.db import get_conn
from api.supabase import provider

ROOT = Path(__file__).resolve().parents[3]
MIGRATIONS = sorted((ROOT / "db/migrations").glob("*.sql"))
SEEDS = [ROOT / "db/seeds/demo_seed.sql", ROOT / "db/seeds/queens_gyms.sql"]
TIMES_SQUARE = {"lat": 40.758, "lng": -73.9855}
TROY = {"lat": 42.7284, "lng": -73.6918}


def _load(conn, schema):
    conn.execute(sql.SQL("DROP SCHEMA IF EXISTS {} CASCADE").format(sql.Identifier(schema)))
    conn.execute(sql.SQL("CREATE SCHEMA {}").format(sql.Identifier(schema)))
    conn.execute(sql.SQL("SET search_path TO {}").format(sql.Identifier(schema)))
    for migration in MIGRATIONS:
        conn.execute(migration.read_text())
    for seed in SEEDS:
        conn.execute(seed.read_text())


@pytest.fixture
def db_url():
    url = os.environ.get("TEST_DATABASE_URL")
    if not url:
        pytest.skip("Set TEST_DATABASE_URL to a throwaway local database.")
    if urlparse(url).hostname not in (None, "", "localhost", "127.0.0.1"):
        pytest.exit("These tests rebuild schemas; use a local TEST_DATABASE_URL.", returncode=2)
    with psycopg.connect(url, autocommit=True) as conn:
        _load(conn, "public")
    return url


@pytest.fixture
def client(db_url):
    use_database(provider(db_url, "public"))
    yield TestClient(app)
    use_database(get_conn)


def ids(response):
    assert response.status_code == 200, response.text
    return [gym["gym_id"] for gym in response.json()]


def test_equipment_types_for_the_filter(client):
    rows = client.get("/api/equipment-types").json()
    assert [r["name"] for r in rows] == ["Parallel bars", "Pull-up bars", "Sit-up bench"]
    assert {r["category"] for r in rows} == {"strength"}


def test_filter_by_equipment_type(client):
    assert ids(client.get("/api/gyms")) == [3, 4, 1, 5, 2]
    assert ids(client.get("/api/gyms", params={"equipment_type_id": 3})) == [4, 1, 5]
    assert ids(client.get("/api/gyms", params={"equipment_type_id": 1})) == [3, 4, 1, 2]
    assert ids(client.get("/api/gyms", params={"equipment_type_id": 999})) == []


def test_filter_by_category(client):
    assert ids(client.get("/api/gyms", params={"category": "Strength"})) == [3, 4, 1, 5, 2]
    assert ids(client.get("/api/gyms", params={"category": "cardio"})) == []


def test_out_of_service_equipment_does_not_match(client, db_url):
    with psycopg.connect(db_url, autocommit=True) as conn:
        conn.execute("UPDATE gym_equipment SET quantity = 0 WHERE gym_id = 1 AND equipment_type_id = 3")
    assert ids(client.get("/api/gyms", params={"equipment_type_id": 3})) == [4, 5]
    # Still in service at the Queens gyms, so the filter keeps offering it.
    assert "Sit-up bench" in {t["name"] for t in client.get("/api/equipment-types").json()}


def test_nearest_first_with_distance(client):
    nyc = client.get("/api/gyms", params=TIMES_SQUARE).json()
    assert len(nyc) == 5 and nyc[0]["gym_id"] == 1
    assert 1 < nyc[0]["distance_km"] < 5
    assert 200 < nyc[-1]["distance_km"] < 240
    troy = client.get("/api/gyms", params=TROY).json()
    assert troy[0]["gym_id"] == 2
    assert [gym["distance_km"] for gym in troy] == sorted(gym["distance_km"] for gym in troy)


def test_filter_and_distance_together(client):
    rows = client.get("/api/gyms", params={**TROY, "equipment_type_id": 3}).json()
    assert {g["gym_id"] for g in rows} == {1, 4, 5}
    assert all(row["distance_km"] > 200 for row in rows)


def test_bad_location_is_422(client):
    assert client.get("/api/gyms", params={"lat": 40.7}).status_code == 422
    assert client.get("/api/gyms", params={"lat": 91, "lng": 0}).status_code == 422


def test_follows_opengym_schema_like_supabase(db_url):
    """The Supabase launcher selects OPENGYM_SCHEMA through api.supabase.provider."""
    with psycopg.connect(db_url, autocommit=True) as conn:
        _load(conn, "opengym")
        conn.execute("UPDATE opengym.gym_equipment SET quantity = 0 WHERE gym_id = 2")  # differs from public
    use_database(provider(db_url, "opengym"))
    try:
        client = TestClient(app)
        assert ids(client.get("/api/gyms", params={"equipment_type_id": 1})) == [3, 4, 1]
        assert {e["quantity"] for e in client.get("/api/gyms/2").json()["equipment"]} == {0}
        assert ids(TestClient(app).get("/api/gyms", params={"equipment_type_id": 2})) == [3, 1, 5]
    finally:
        use_database(get_conn)
        with psycopg.connect(db_url, autocommit=True) as conn:
            conn.execute("DROP SCHEMA opengym CASCADE")


def test_ratings_stay_on_filtered_and_nearby_lists(client):
    """Seat 1's average_rating and review_count survive filtering and distance sorting."""
    plain = {g["gym_id"]: g for g in client.get("/api/gyms").json()}
    assert plain[1]["review_count"] >= 1 and plain[1]["average_rating"] is not None
    for params in ({"equipment_type_id": 3}, TIMES_SQUARE, {**TIMES_SQUARE, "category": "strength"}):
        for gym in client.get("/api/gyms", params=params).json():
            assert gym["review_count"] == plain[gym["gym_id"]]["review_count"]
            assert gym["average_rating"] == plain[gym["gym_id"]]["average_rating"]


def test_hidden_reviews_do_not_count_toward_ratings(client, db_url):
    """Staff moderation (migration 005) hides a review from the averages too."""
    before = {g["gym_id"]: g for g in client.get("/api/gyms").json()}[1]
    with psycopg.connect(db_url, autocommit=True) as conn:
        conn.execute("UPDATE reviews SET hidden_at = now(), hidden_by = 3 WHERE gym_id = 1")
    after = {g["gym_id"]: g for g in client.get("/api/gyms").json()}[1]
    assert before["review_count"] >= 1
    assert after["review_count"] == 0 and after["average_rating"] is None
