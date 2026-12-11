# Interactive Resturant SQL Query Generator
### Create by Shelby Howard 
An interactive SQL Query Generator that assist non-technical user query a database.

## WIP/TD:

- Finished custom database to test data with working seed file pulling from schema sql file
- Tested with SQL database temp test.py file/ passed test

## Current Database:

| Name | Type | Description | Columns | Rows |
|---|---|---|---|---|
| **`store.db`** | SQLite database | Generated sales, labor and cost data for a group of five restaurants in Southern California, covering about 18 months. Money is stored in whole cents. | 6 tables | About 31,000 |
| `locations` | Table | The five restaurants and where they are | `location_id`, `name`, `city`, `region`, `opening_date` | 5 |
| `daily_sales` | Table | One sales summary per restaurant per day | `sales_id`, `location_id`, `business_date`, `gross_sales_cents`, `discounts_cents`, `refunds_cents`, `order_count` | About 2,800 |
| `employees` | Table | Staff, with their home restaurant, role and current hourly pay | `employee_id`, `location_id`, `name`, `role`, `hourly_rate_cents` | 69 |
| `labor_records` | Table | Hours worked, overtime and labor cost per employee per day | `labor_id`, `employee_id`, `location_id`, `business_date`, `hours_worked`, `overtime_hours`, `labor_cost_cents` | About 25,000 |
| `purchases` | Table | Food, packaging, cleaning supplies and other purchases from vendors | `purchase_id`, `location_id`, `date`, `category`, `vendor`, `amount_cents` | About 3,200 |
| `operating_expenses` | Table | Monthly rent, utilities, marketing and other costs | `expense_id`, `location_id`, `date`, `category`, `amount_cents` | 380 |
