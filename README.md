# Interactive Restaurant SQL Query Generator

### Created by Shelby Howard

An interactive SQL query generator that helps non-technical users get answers from a database. Ask a question in plain English, and the agent asks for more detail if your request is unclear, writes and runs the SQL, and explains the result.

## How to use it

The agent has access to all of the restaurants in your region. You can ask it to pull data, compare locations and calculate percentages for a quick performance check on your stores.

For example, ask for the net sales of each location, then compare them with labor costs to see how each store is doing.

**Questions to try**

- What was the best performing location last month?
- What were net sales by location last month?
- How did downtown do last month?
- How many employees are at each location?

**Commands**

| Type | What it does |
|---|---|
| `sql` | Shows the SQL behind the last answer |
| `quit` | Closes the chat |

**Example chat**

```text
You: What was the best performing location last month?

Agent: Which metric should we use to rank the best performing location for last month?
Options: total net sales, total profit after purchases, full profit, profit percentage.
You: profit after everything

Agent: Huntington Beach Boardwalk was the top location, earning $19,117.32 in profit last month.

Location                    Full Profit
Huntington Beach Boardwalk  19,117.32
Orange Circle               16,105.94
Downtown Disney             4,429.78
Downtown Brea               3,885.17
Downtown LA                 2,033.74
```

## Startup instructions

**You will need**

- Python 3.10 or newer
- [uv](https://docs.astral.sh/uv/)
- A free API key from [Groq](https://console.groq.com)

**1. Download the project and install the packages**

```bash
git clone https://github.com/Shelbyyhowardd/SQL-Query-Generator.git
cd SQL-Query-Generator
uv sync
```

**2. Add your API key**

Create a file named `.env` in the project folder with this line:

```text
GROQ_API_KEY=your_key_here
```

**3. Build the database**

```bash
uv run python -m sql_query_generator.db.seed
```

**4. Run the agent**

```bash
uv run python -m sql_query_generator.agent
```

**5. Run the tests (optional)**

```bash
uv run pytest
```

These tests use a fake AI, so they don't use any Groq tokens. The accuracy test, `uv run python tests/run_eval.py`, uses about 100,000 tokens for a full run.

Run the commands from the project folder. If the agent pauses, it is usually waiting on Groq's free usage limit.

## Project status

### Completed

- Custom SQLite database with 6 tables, built by a seed script from the SQL schema file
- Database checked with a temporary test file
- Groq API connection
- Structured responses, so every AI reply follows the same format
- Clarifying questions and follow-up questions
- Automated tests for the database, the read-only connection and the chat loop (17 tests, no Groq tokens needed)
- Accuracy testing with 17 clear, unclear and harder questions, checked against an answer key. See the [testing and accuracy log](docs/EVALUATION.md)

### Corrections along the way

- The agent now knows the location names, so it can handle shortened or misspelled ones
- If a query fails, the agent reads the error and tries once more
- `quit` now works at any point in the chat
- Six prompt changes from accuracy testing, covering calculations, percentages, definitions and questions the data can't answer. Details are in the [testing and accuracy log](docs/EVALUATION.md)

### Status

The project is ready for review, but it could always be improved. The [testing and accuracy log](docs/EVALUATION.md) records every test run, what went wrong and how it was fixed.

## Current database

The data is made up for this project.

| Name | Type | Description | Columns | Rows |
|---|---|---|---|---|
| **`store.db`** | SQLite database | Generated sales, labor and cost data for a group of five restaurants in Southern California, covering about 18 months. Money is stored in whole cents. | 6 tables | About 31,000 |
| `locations` | Table | The five restaurants and where they are | `location_id`, `name`, `city`, `region`, `opening_date` | 5 |
| `daily_sales` | Table | One sales summary per restaurant per day | `sales_id`, `location_id`, `business_date`, `gross_sales_cents`, `discounts_cents`, `refunds_cents`, `order_count` | About 2,800 |
| `employees` | Table | Staff, with their home restaurant, role and current hourly pay | `employee_id`, `location_id`, `name`, `role`, `hourly_rate_cents` | 69 |
| `labor_records` | Table | Hours worked, overtime and labor cost per employee per day | `labor_id`, `employee_id`, `location_id`, `business_date`, `hours_worked`, `overtime_hours`, `labor_cost_cents` | About 25,000 |
| `purchases` | Table | Food, packaging, cleaning supplies and other purchases from vendors | `purchase_id`, `location_id`, `date`, `category`, `vendor`, `amount_cents` | About 3,200 |
| `operating_expenses` | Table | Monthly rent, utilities, marketing and other costs | `expense_id`, `location_id`, `date`, `category`, `amount_cents` | 380 |

## Current architecture

The project is written in Python and managed with uv. It has two parts: a SQLite database, and an AI agent that can read the database but not change it.

### How a question is answered

```mermaid
flowchart TD
    A[User asks a question] --> B[AI checks the question against the schema]
    B --> C{Is it clear?}
    C -- No --> D[Agent asks a clarifying question]
    D --> E[User answers]
    E --> B
    C -- Yes --> F[AI writes the SQL]
    F --> G[Query runs on a read-only connection]
    G -- Error, one retry --> B
    G -- Success --> H[Agent explains the answer and shows the table]
```

### Project files

All of these are in `src/sql_query_generator/`.

| File | What it does |
|---|---|
| `agent.py` | Runs the chat, sends questions to the AI and handles the clarifying loop |
| `db/schema.sql` | Defines the tables, columns and data rules |
| `db/seed.py` | Builds the database and fills it with sample data |
| `db/connection.py` | Opens the database as read-only, reads the schema and runs queries |

### Tools

| Tool | Used for |
|---|---|
| Groq (`openai/gpt-oss-120b`) | Understanding questions, writing SQL and explaining results |
| SQLite | Storing the restaurant data |
| Faker | Generating employee names |
| uv | Managing Python packages |
| Claude Code | Creating the test files and running the accuracy tests |

### Design choices

- **Custom agent loop:** The loop is written in plain Python instead of using an agent framework, which keeps it small and easy to follow.
- **Structured responses:** Each AI reply is either a clarifying question or a SQL query, so the program always knows what to do next.
- **Read-only access:** The agent cannot change or delete data, even if the AI writes a query that tries to.
- **Query limits:** Queries stop after 5 seconds and return no more than 100 rows.
- **Results from the database:** The table comes directly from the query, so users can check the AI's explanation against the real numbers.
