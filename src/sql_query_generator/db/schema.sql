-- Tables to build the database for the SQL Query Generator project, used to generate SQL queries defined in SQLite format

-- Databases notes:
    -- Restaurant group database uses SQLite 3.37+
    -- Money columns end in _cents and hold whole cents: $12.50 is stored as 1250 to avoid rounding errors
    -- Dates are stored as text: YYYY-MM-DD. The '+0 days' checks reject impossible dates like 2026-02-30

-- --------------- Table 1: locations ----------------
CREATE TABLE locations (
    -- Table 1: Holds restaurant locations and their store ID, can also be found from city, region and opening date
    location_id  INTEGER PRIMARY KEY,
    name         TEXT NOT NULL UNIQUE,  -- restaurant name managers use
    city         TEXT NOT NULL,
    region       TEXT NOT NULL,         -- area the restaurant belongs to
    opening_date TEXT NOT NULL          -- YYYY-MM-DD
        CHECK (opening_date IS date(opening_date, '+0 days'))
) STRICT;

-- --------------- Table 2: Daily Sales ----------------
CREATE TABLE daily_sales (
    -- Table 2: Holds daily sales that each restaurant location has, including gross sales, discounts, refunds and order count
    -- Each row is a summary of the day for that location
    sales_id          INTEGER PRIMARY KEY,
    location_id       INTEGER NOT NULL REFERENCES locations (location_id),
    business_date     TEXT NOT NULL                                    -- YYYY-MM-DD; sales after midnight count toward the previous day
        CHECK (business_date IS date(business_date, '+0 days')),
    gross_sales_cents INTEGER NOT NULL CHECK (gross_sales_cents >= 0), -- before discounts and refunds; excludes tax and tips
    discounts_cents   INTEGER NOT NULL DEFAULT 0                       -- stored as a positive number
        CHECK (discounts_cents BETWEEN 0 AND gross_sales_cents),
    refunds_cents     INTEGER NOT NULL DEFAULT 0                       -- stored as a positive number, on the day refunded
        CHECK (refunds_cents >= 0),
    order_count       INTEGER NOT NULL CHECK (order_count >= 0),       -- number of orders that day
    UNIQUE (location_id, business_date)                                -- one summary per location per day
) STRICT;

-- -------------- Table 3: Employees ----------------
CREATE TABLE employees (
    -- Table 3: Holds employees, their home restaurant, role and current hourly rate
    employee_id       INTEGER PRIMARY KEY,
    location_id       INTEGER NOT NULL REFERENCES locations (location_id), -- home restaurant
    name              TEXT NOT NULL,                                       -- full name; two employees can share one
    role              TEXT NOT NULL
        CHECK (role IN ('server', 'cook', 'host', 'busser', 'bartender', 'manager')),
    hourly_rate_cents INTEGER NOT NULL CHECK (hourly_rate_cents > 0)       -- current rate only; use labor_cost_cents for past pay
) STRICT;

-- ------------- Table 4: Labor Records ----------------
CREATE TABLE labor_records (
    -- Table 4: Holds labor records for each employee, including hours worked, overtime and total pay
    labor_id         INTEGER PRIMARY KEY,
    employee_id      INTEGER NOT NULL REFERENCES employees (employee_id),
    location_id      INTEGER NOT NULL REFERENCES locations (location_id), -- where they worked; may differ from home restaurant
    business_date    TEXT NOT NULL                                        -- YYYY-MM-DD; a shift past midnight counts toward the day it started
        CHECK (business_date IS date(business_date, '+0 days')),
    hours_worked     REAL NOT NULL                                        -- total hours, including overtime
        CHECK (hours_worked > 0 AND hours_worked <= 24),
    overtime_hours   REAL NOT NULL DEFAULT 0                              -- the part of hours_worked paid at the overtime rate
        CHECK (overtime_hours BETWEEN 0 AND hours_worked),
    labor_cost_cents INTEGER NOT NULL CHECK (labor_cost_cents >= 0),      -- actually paid that day, including overtime
    UNIQUE (employee_id, location_id, business_date)                      -- one total per employee, location and day
) STRICT;

-- ------------- Table 5: Purchases ----------------
CREATE TABLE purchases (
    -- Table 5: Holds purchases made by each restaurant location, including date, category, vendor and amount
    purchase_id  INTEGER PRIMARY KEY,
    location_id  INTEGER NOT NULL REFERENCES locations (location_id),
    date         TEXT NOT NULL                        -- date bought, not date used; YYYY-MM-DD
        CHECK (date IS date(date, '+0 days')),
    category     TEXT NOT NULL
        CHECK (category IN ('food', 'packaging', 'cleaning_supplies', 'other')),
    vendor       TEXT NOT NULL,                       -- supplier name
    amount_cents INTEGER NOT NULL CHECK (amount_cents >= 0)
) STRICT;

-- ------------- Table 6: Operating Expenses ----------------
CREATE TABLE operating_expenses (
    -- Table 6: Holds operating expenses for each restaurant location, including date, category and amount
    expense_id   INTEGER PRIMARY KEY,
    location_id  INTEGER NOT NULL REFERENCES locations (location_id),
    date         TEXT NOT NULL                        -- date charged; monthly bills use the 1st; YYYY-MM-DD
        CHECK (date IS date(date, '+0 days')),
    category     TEXT NOT NULL                        -- never labor or purchases; those have their own tables
        CHECK (category IN ('rent', 'utilities', 'marketing', 'other')),
    amount_cents INTEGER NOT NULL CHECK (amount_cents >= 0)
) STRICT;



-- Indexes for filtering by location and date.
-- daily_sales needs none: its UNIQUE rule already creates one.
CREATE INDEX idx_employees_location ON employees (location_id);
CREATE INDEX idx_labor_records_location_date ON labor_records (location_id, business_date);
CREATE INDEX idx_purchases_location_date ON purchases (location_id, date);
CREATE INDEX idx_operating_expenses_location_date ON operating_expenses (location_id, date);
