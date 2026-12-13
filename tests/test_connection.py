# checks the agent's connection is read-only and has query limits
import sqlite3

import pytest

from sql_query_generator.db import connection


@pytest.mark.parametrize(
    "sql",
    [
        "DELETE FROM employees",
        "DROP TABLE locations",
        "INSERT INTO locations VALUES (999, 'Fake', 'Nowhere', 'XX', '2020-01-01')",
        "UPDATE employees SET hourly_rate_cents = 1",
    ],
)
def test_cannot_change_data(test_database, sql):
    conn = connection.connect()
    with pytest.raises(sqlite3.OperationalError, match="readonly"):
        connection.run_query(conn, sql)


def test_schema_includes_every_table(test_database):
    schema = connection.get_schema(connection.connect())
    for table in [
        "locations",
        "daily_sales",
        "employees",
        "labor_records",
        "purchases",
        "operating_expenses",
    ]:
        assert f"CREATE TABLE {table}" in schema


def test_returns_at_most_100_rows(test_database):
    columns, rows = connection.run_query(
        connection.connect(), "SELECT * FROM labor_records"
    )
    assert "labor_id" in columns
    assert len(rows) == connection.MAX_ROWS


def test_slow_query_is_stopped(test_database, monkeypatch):
    monkeypatch.setattr(connection, "TIMEOUT_SECONDS", 0.5)  # don't wait 5 seconds
    endless = "WITH RECURSIVE n(x) AS (SELECT 1 UNION ALL SELECT x + 1 FROM n) SELECT MAX(x) FROM n"
    with pytest.raises(sqlite3.OperationalError, match="interrupted"):
        connection.run_query(connection.connect(), endless)
