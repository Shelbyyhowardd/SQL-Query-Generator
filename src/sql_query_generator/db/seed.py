# import needed libraries
import math
import random
import sqlite3
from datetime import date, timedelta
from pathlib import Path

from faker import Faker

# database file path
database_path = Path("data/store.db")
schema_path = Path(__file__).with_name("schema.sql")

# fixed random seed, so everyone who runs this gets the same data
RANDOM_SEED = 42

# -------------------------- Custom Database using Tables 1-6 ----------------

# ------------- Table 1: ----------------
LOCATIONS = [
    # location_id, name, city, region, opening_date
    (110, "Downtown LA", "Los Angeles", "LA", "2010-05-15"),
    (111, "Downtown Disney", "Anaheim", "OC", "2012-08-22"),
    (112, "Downtown Brea", "Brea", "OC", "2015-03-10"),
    (113, "Huntington Beach Boardwalk", "Huntington Beach", "OC", "2018-07-01"),
    (114, "Orange Circle", "Orange", "OC", "2020-11-05"),
]

# ------------- Table 2: ----------------
# average net sales per month, in cents

MONTHLY_NET_SALES = {
    110: 13_500_000,  # Downtown LA
    111: 20_000_000,  # Downtown Disney
    112: 7_000_000,  # Downtown Brea
    113: 12_500_000,  # Huntington Beach Boardwalk
    114: 10_000_000,  # Orange Circle
}

# how busy each day is compared to average, Monday first; adds up to 7
WEEKDAY_FACTORS = [0.75, 0.80, 0.85, 0.95, 1.25, 1.35, 1.05]

AVERAGE_ORDER_CENTS = 5000  # about $50 per order
HISTORY_MONTHS = 18

# ------------- Table 3: ----------------
# base pay in cents per hour, the same at every location
BASE_RATES = {
    "server": 1750,
    "host": 1750,
    "busser": 1750,
    "bartender": 1750,
    "cook": 2100,
}

# manager base pay is different at each restaurant; both managers there earn the same
MANAGER_RATES = {
    110: 3800,  # Downtown LA
    111: 3400,  # Downtown Disney (3600 after the bonus)
    112: 2900,  # Downtown Brea
    113: 3500,  # Huntington Beach Boardwalk
    114: 3200,  # Orange Circle
}

# extra cents per hour for everyone at a location
LOCATION_BONUS = {111: 200}  # Downtown Disney

# how many people work each role at each location
STAFFING = {
    110: {"manager": 2, "server": 5, "cook": 3, "host": 2, "busser": 2, "bartender": 2},
    111: {"manager": 2, "server": 6, "cook": 5, "host": 2, "busser": 2, "bartender": 2},
    112: {"manager": 2, "server": 2, "cook": 2, "host": 1, "busser": 1, "bartender": 1},
    113: {"manager": 2, "server": 4, "cook": 3, "host": 2, "busser": 1, "bartender": 2},
    114: {"manager": 2, "server": 3, "cook": 3, "host": 1, "busser": 1, "bartender": 1},
}

# ------------- Table 4: ----------------
# average hours per week for each role
WEEKLY_HOURS = {
    "manager": 40,
    "cook": 35,
    "bartender": 30,
    "server": 28,
    "host": 28,
    "busser": 24,
}

# busier restaurants give staff more hours; managers work full time everywhere
LOCATION_HOURS_FACTOR = {
    110: 1.05,  # Downtown LA
    111: 1.20,  # Downtown Disney
    112: 0.90,  # Downtown Brea
    113: 1.00,  # Huntington Beach Boardwalk
    114: 0.95,  # Orange Circle
}

OVERTIME_AFTER_HOURS = 40  # per week, Monday to Sunday
OVERTIME_MULTIPLIER = 1.5
MAX_SHIFT_HOURS = 8

# ------------- Table 5: ----------------
# purchases as a share of net sales
PURCHASE_SHARE = {
    110: 0.34,  # Downtown LA
    111: 0.33,  # Downtown Disney
    112: 0.31,  # Downtown Brea
    113: 0.30,  # Huntington Beach Boardwalk
    114: 0.29,  # Orange Circle
}

# category, vendor, and share of each delivery; shares add up to 1
PURCHASE_CATEGORIES = [
    ("food", "US Foods", 0.85),
    ("packaging", "Sysco", 0.07),
    ("cleaning_supplies", "Ecolab", 0.05),
    ("other", "Restaurant Depot", 0.03),
]

DELIVERY_WEEKDAYS = [0, 3]  # Monday and Thursday

# ------------- Table 6: ----------------
# operating expenses as a share of net sales
EXPENSE_SHARE = {
    110: 0.25,  # Downtown LA
    111: 0.28,  # Downtown Disney
    112: 0.25,  # Downtown Brea
    113: 0.21,  # Huntington Beach Boardwalk
    114: 0.21,  # Orange Circle
}

# share of each month's expenses; adds up to 1
EXPENSE_CATEGORIES = {"rent": 0.55, "utilities": 0.20, "marketing": 0.10, "other": 0.15}


# ------------------- Functions to create and seed the database ----------------
# creating the database function
def create_database():
    # create a folder for the database if it doesn't exist
    database_path.parent.mkdir(parents=True, exist_ok=True)
    database_path.unlink(missing_ok=True)  # delete the database if it exists

    # connect to the database
    conn = sqlite3.connect(database_path)
    conn.execute("PRAGMA foreign_keys = ON")  # enable foreign key support
    conn.executescript(schema_path.read_text())  # execute the schema script
    return conn


# seed the locations table
def seed_locations(conn):
    # insert the data into the locations table
    conn.executemany(
        "INSERT INTO locations (location_id, name, city, region, opening_date) VALUES (?, ?, ?, ?, ?)",
        LOCATIONS,
    )


# seed the employees table
def seed_employees(conn):
    fake = Faker("en_US")
    fake.seed_instance(RANDOM_SEED)  # same names on every run

    employees = []
    for location_id, roles in STAFFING.items():
        bonus = LOCATION_BONUS.get(location_id, 0)  # 0 if the location has no bonus
        for role, count in roles.items():
            if role == "manager":
                base_rate = MANAGER_RATES[location_id]
            else:
                base_rate = BASE_RATES[role]
            for _ in range(count):
                name = f"{fake.first_name()} {fake.last_name()}"
                employees.append((location_id, name, role, base_rate + bonus))

    # employee_id is left out, so SQLite numbers them 1, 2, 3...
    conn.executemany(
        "INSERT INTO employees (location_id, name, role, hourly_rate_cents) VALUES (?, ?, ?, ?)",
        employees,
    )


# every date from the 1st of the month, 18 months ago, through yesterday
def get_business_dates(today):
    month_number = today.year * 12 + (today.month - 1) - HISTORY_MONTHS
    start = date(month_number // 12, month_number % 12 + 1, 1)
    return [start + timedelta(days=n) for n in range((today - start).days)]


# seed the daily_sales table
def seed_daily_sales(conn, business_dates):
    rng = random.Random(RANDOM_SEED)

    sales = []
    for location_id, monthly_net in MONTHLY_NET_SALES.items():
        average_day = monthly_net * 12 / 365
        for day in business_dates:
            net = average_day * WEEKDAY_FACTORS[day.weekday()] * rng.uniform(0.9, 1.1)
            gross = round(net / 0.95)  # discounts and refunds take about 5%
            discounts = round(gross * rng.uniform(0.03, 0.05))
            refunds = round(gross * rng.uniform(0.005, 0.015))
            orders = round(gross / (AVERAGE_ORDER_CENTS * rng.uniform(0.95, 1.05)))
            sales.append(
                (location_id, day.isoformat(), gross, discounts, refunds, orders)
            )

    conn.executemany(
        """INSERT INTO daily_sales
        (location_id, business_date, gross_sales_cents, discounts_cents, refunds_cents, order_count)
        VALUES (?, ?, ?, ?, ?, ?)""",
        sales,
    )


# seed the labor_records table
def seed_labor_records(conn, business_dates):
    rng = random.Random(RANDOM_SEED)
    first_day, last_day = business_dates[0], business_dates[-1]
    first_monday = first_day - timedelta(days=first_day.weekday())

    employees = conn.execute(
        "SELECT employee_id, location_id, role, hourly_rate_cents FROM employees ORDER BY employee_id"
    ).fetchall()

    records = []
    for employee_id, location_id, role, rate in employees:
        average_hours = WEEKLY_HOURS[role]

        if role != "manager":
            average_hours *= LOCATION_HOURS_FACTOR[location_id]

        monday = first_monday
        while monday <= last_day:
            # split this week's hours into equal shifts on random days
            week_hours = average_hours * rng.uniform(0.9, 1.1)
            shift_count = math.ceil(week_hours / MAX_SHIFT_HOURS)
            shift_hours = round(week_hours / shift_count * 4) / 4  # nearest 15 minutes
            work_days = sorted(rng.sample(range(7), shift_count))

            hours_so_far = 0
            for weekday in work_days:
                hours_so_far += shift_hours
                # only the part of this shift past 40 hours is overtime

                overtime = min(shift_hours, max(0, hours_so_far - OVERTIME_AFTER_HOURS))
                regular = shift_hours - overtime

                cost = round(rate * (regular + overtime * OVERTIME_MULTIPLIER))
                day = monday + timedelta(days=weekday)

                if first_day <= day <= last_day:
                    records.append(
                        (
                            employee_id,
                            location_id,
                            day.isoformat(),
                            shift_hours,
                            overtime,
                            cost,
                        )
                    )
            monday += timedelta(days=7)

    conn.executemany(
        """INSERT INTO labor_records
        (employee_id, location_id, business_date, hours_worked, overtime_hours, labor_cost_cents)
        VALUES (?, ?, ?, ?, ?, ?)""",
        records,
    )


# seed the purchases table
def seed_purchases(conn, business_dates):
    rng = random.Random(RANDOM_SEED)

    purchases = []
    for location_id, share in PURCHASE_SHARE.items():
        average_week = MONTHLY_NET_SALES[location_id] * 12 / 365 * 7
        average_delivery = average_week * share / len(DELIVERY_WEEKDAYS)

        for day in business_dates:
            if day.weekday() in DELIVERY_WEEKDAYS:
                for category, vendor, category_share in PURCHASE_CATEGORIES:
                    amount = round(
                        average_delivery * category_share * rng.uniform(0.9, 1.1)
                    )
                    purchases.append(
                        (location_id, day.isoformat(), category, vendor, amount)
                    )

    conn.executemany(
        "INSERT INTO purchases (location_id, date, category, vendor, amount_cents) VALUES (?, ?, ?, ?, ?)",
        purchases,
    )


# seed the operating_expenses table
def seed_operating_expenses(conn, business_dates):
    rng = random.Random(RANDOM_SEED)

    expenses = []
    for location_id, share in EXPENSE_SHARE.items():
        average_month = MONTHLY_NET_SALES[location_id] * share
        for day in business_dates:
            if day.day == 1:  # bills are charged on the 1st
                for category, category_share in EXPENSE_CATEGORIES.items():
                    amount = average_month * category_share
                    if category != "rent":  # rent is the same every month
                        amount *= rng.uniform(0.9, 1.1)
                    expenses.append(
                        (location_id, day.isoformat(), category, round(amount))
                    )

    conn.executemany(
        "INSERT INTO operating_expenses (location_id, date, category, amount_cents) VALUES (?, ?, ?, ?)",
        expenses,
    )


def main() -> None:
    business_dates = get_business_dates(date.today())
    conn = create_database()  # create the database

    with conn:
        seed_locations(conn)  # seed the locations table
        seed_employees(conn)  # seed the employees table
        seed_daily_sales(conn, business_dates)  # seed the daily_sales table
        seed_labor_records(conn, business_dates)  # seed the labor_records table
        seed_purchases(conn, business_dates)  # seed the purchases table
        seed_operating_expenses(
            conn, business_dates
        )  # seed the operating_expenses table
    print(
        conn.execute("SELECT COUNT(*) FROM locations").fetchone()[0],
        "locations inserted.",
    )
    print(
        conn.execute("SELECT COUNT(*) FROM employees").fetchone()[0],
        "employees inserted.",
    )
    print(
        conn.execute("SELECT COUNT(*) FROM daily_sales").fetchone()[0],
        "daily sales rows inserted.",
    )
    print(
        conn.execute("SELECT COUNT(*) FROM labor_records").fetchone()[0],
        "labor records inserted.",
    )
    print(
        conn.execute("SELECT COUNT(*) FROM purchases").fetchone()[0],
        "purchases inserted.",
    )
    print(
        conn.execute("SELECT COUNT(*) FROM operating_expenses").fetchone()[0],
        "operating expenses inserted.",
    )
    print(f"Database created and seeded at {database_path}")
    conn.close()  # close the connection


if __name__ == "__main__":
    main()  # run the main function
