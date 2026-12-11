# safe, read-only access to the database for the AI agent
import sqlite3
import time
from pathlib import Path

# ------------- Settings ----------------
database_path = Path("data/store.db")
MAX_ROWS = 100  # most rows a query can return
TIMEOUT_SECONDS = 5  # stop any query that runs longer than this


# ------------- Step 1: connect ----------------
# open the database as read-only, so the AI can't change or delete data
def connect():
    mode = "ro"  # read-only mode
    uri = f"file:{database_path}?mode={mode}"

    return sqlite3.connect(uri, uri=True, timeout=TIMEOUT_SECONDS)
    raise NotImplementedError


# ------------- Step 2: get the schema ----------------
# return the CREATE TABLE text for every table, including the comments
def get_schema(conn):
    sql = "SELECT sql FROM sqlite_master WHERE type='table';"
    rows = conn.execute(sql)
    return "\n\n".join(row[0] for row in rows)
    raise NotImplementedError


# ------------- Step 3: run a query ----------------
# run the AI's SQL and return the column names and rows

def run_query(conn, sql):
    deadline = time.monotonic() + TIMEOUT_SECONDS
    conn.set_progress_handler(lambda: time.monotonic() > deadline, 10_000)
    cursor = conn.execute(sql)
    columns = [column[0] for column in cursor.description]
    return columns, cursor.fetchmany(MAX_ROWS)


