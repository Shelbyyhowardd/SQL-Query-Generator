# shared setup for the tests: builds a fresh test database in a temporary folder
from datetime import date

import pytest

from sql_query_generator.db import connection, seed

TEST_TODAY = date(2026, 12, 1)  # fixed date, so the test data never changes


@pytest.fixture
def test_database(tmp_path, monkeypatch):
    database_path = tmp_path / "test_store.db"

    # point the seed script and the agent's connection at the test database
    monkeypatch.setattr(seed, "database_path", database_path)
    monkeypatch.setattr(connection, "database_path", database_path)

    business_dates = seed.get_business_dates(TEST_TODAY)
    conn = seed.create_database()
    with conn:
        seed.seed_locations(conn)
        seed.seed_employees(conn)
        seed.seed_daily_sales(conn, business_dates)
        seed.seed_labor_records(conn, business_dates)
        seed.seed_purchases(conn, business_dates)
        seed.seed_operating_expenses(conn, business_dates)
    yield conn
    conn.close()
