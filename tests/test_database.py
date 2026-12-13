# checks the seed script builds the database we expect


def count(conn, table):
    return conn.execute(f"SELECT COUNT(*) FROM {table}").fetchone()[0]


def test_row_counts(test_database):
    assert count(test_database, "locations") == 5
    assert count(test_database, "employees") == 69
    assert count(test_database, "daily_sales") == 5 * 548  # 548 days of history
    assert count(test_database, "operating_expenses") == 5 * 18 * 4  # 4 bills a month


def test_foreign_keys_are_valid(test_database):
    # every location_id and employee_id points to a row that exists
    assert test_database.execute("PRAGMA foreign_key_check").fetchall() == []


def test_history_ends_yesterday(test_database):
    first, last = test_database.execute(
        "SELECT MIN(business_date), MAX(business_date) FROM daily_sales"
    ).fetchone()
    assert first == "2025-06-01"
    assert last == "2026-11-30"


def test_same_data_every_run(test_database):
    # the fixed random seed means everyone gets the same employee names
    first_employee = test_database.execute(
        "SELECT name FROM employees WHERE employee_id = 1"
    ).fetchone()[0]
    assert first_employee == "Danielle Johnson"
