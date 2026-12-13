# Accuracy test: sends real questions to the agent on Groq (uses tokens) and
# compares its numbers with answers worked out by hand (the answer key).
#
# Run all:        uv run python tests/run_eval.py
# Run some, 3x:   uv run python tests/run_eval.py best_profit_pct labor_pct --repeat 3
import builtins
import json
import sqlite3
import sys
from datetime import date
from pathlib import Path

from dotenv import load_dotenv
from groq import Groq

from sql_query_generator import agent
from sql_query_generator.db.connection import connect, get_schema, run_query

RESULTS_PATH = Path(__file__).with_name("eval_results.json")

# ------------- The answer key ----------------
# every number for last month (November 2026), worked out by hand
MONTH = "BETWEEN '2026-11-01' AND '2026-11-30'"
LAST_MONTH = f"""
WITH sales AS (SELECT location_id,
                      SUM(gross_sales_cents - discounts_cents - refunds_cents) AS net,
                      SUM(discounts_cents) AS discounts, SUM(gross_sales_cents) AS gross,
                      SUM(order_count) AS orders
               FROM daily_sales WHERE business_date {MONTH} GROUP BY location_id),
     buys AS (SELECT location_id, SUM(amount_cents) AS purchases,
                     SUM(CASE WHEN category = 'food' THEN amount_cents END) AS food
              FROM purchases WHERE date {MONTH} GROUP BY location_id),
     labor AS (SELECT location_id, SUM(labor_cost_cents) AS labor,
                      SUM(hours_worked) AS hours, SUM(overtime_hours) AS overtime
               FROM labor_records WHERE business_date {MONTH} GROUP BY location_id),
     bills AS (SELECT location_id, SUM(amount_cents) AS expenses
               FROM operating_expenses WHERE date {MONTH} GROUP BY location_id)
SELECT name, {{value}}
FROM sales JOIN buys USING (location_id) JOIN labor USING (location_id)
           JOIN bills USING (location_id) JOIN locations USING (location_id)
"""


def per_location(value):
    return LAST_MONTH.replace("{value}", value)


def growth(this_month, last_period):
    return f"""
    WITH t AS (SELECT location_id, SUM(gross_sales_cents - discounts_cents - refunds_cents) AS net
               FROM daily_sales WHERE business_date {this_month} GROUP BY location_id),
         b AS (SELECT location_id, SUM(gross_sales_cents - discounts_cents - refunds_cents) AS net
               FROM daily_sales WHERE business_date {last_period} GROUP BY location_id)
    SELECT name, 100.0 * (t.net - b.net) / b.net
    FROM t JOIN b USING (location_id) JOIN locations USING (location_id)"""


# ------------- The test questions ----------------
# expect: "clarify" = should ask first, "sql" = should answer straight away
# answers: what the "user" types if the agent asks a question
# percent: True if the value is a percentage (16.2 and 0.162 both count as right)
CASES = [
    {
        "id": "best_profit_pct",
        "question": "give me the best restunart of last month",
        "expect": "clarify",
        "answers": ["profit percentage"],
        "reference": per_location("100.0 * (net - purchases - labor - expenses) / net"),
        "percent": True,
    },
    {
        "id": "best_full_profit",
        "question": "give me the best restunart of last month",
        "expect": "clarify",
        "answers": ["profit after all costs"],
        "reference": per_location("(net - purchases - labor - expenses) / 100.0"),
    },
    {
        "id": "best_net_sales",
        "question": "give me the best restunart of last month",
        "expect": "clarify",
        "answers": ["net sales"],
        "reference": per_location("net / 100.0"),
    },
    {
        "id": "labor_pct",
        "question": "What was labor cost as a percentage of net sales for each location last month?",
        "expect": "sql",
        "reference": per_location("100.0 * labor / net"),
        "percent": True,
    },
    {
        "id": "food_cost_pct",
        "question": "What was our food cost percentage at each store last month?",
        "expect": "sql",
        "reference": per_location("100.0 * food / net"),
        "percent": True,
    },
    {
        "id": "discount_rate",
        "question": "What percent of gross sales did we give away in discounts last month, by location?",
        "expect": "sql",
        "reference": per_location("100.0 * discounts / gross"),
        "percent": True,
    },
    {
        "id": "sales_share",
        "question": "What share of the group's total net sales did each location bring in last month?",
        "expect": "sql",
        "reference": per_location("100.0 * net / (SELECT SUM(net) FROM sales)"),
        "percent": True,
    },
    {
        "id": "avg_order",
        "question": "What was the average order value at each location last month?",
        "expect": "sql",
        "reference": per_location("net / 100.0 / orders"),
    },
    {
        "id": "sales_per_labor_hour",
        "question": "How much net sales did each location make per labor hour last month?",
        "expect": "sql",
        "reference": per_location("net / 100.0 / hours"),
    },
    {
        "id": "month_growth",
        "question": "How much did net sales grow or shrink from October to November at each location, as a percent?",
        "expect": "sql",
        "reference": growth(
            "BETWEEN '2026-11-01' AND '2026-11-30'",
            "BETWEEN '2026-10-01' AND '2026-10-31'",
        ),
        "percent": True,
    },
    {
        "id": "year_growth",
        "question": "Compare net sales for November this year with November last year for each location. What's the percent change?",
        "expect": "sql",
        "reference": growth(
            "BETWEEN '2026-11-01' AND '2026-11-30'",
            "BETWEEN '2025-11-01' AND '2025-11-30'",
        ),
        "percent": True,
    },
    {
        "id": "prime_cost",
        "question": "What was the prime cost percentage for each location last month?",
        "expect": "either",  # prime cost is not defined in the prompt, so asking is fair
        "answers": ["food purchases plus labor"],
        "reference": per_location("100.0 * (food + labor) / net"),
        "percent": True,
    },
    {
        "id": "overtime_share",
        "question": "What percent of labor hours were overtime at each location last month?",
        "expect": "sql",
        "reference": per_location("100.0 * overtime / hours"),
        "percent": True,
    },
    # ---- harder questions: checked by reading the output ----
    {
        "id": "best_weekday",
        "question": "Which day of the week has the highest average net sales at each location over the last 3 months?",
        "expect": "sql",
    },
    {
        "id": "forecast",
        "question": "Based on the last 3 months, what should we expect December net sales to be for each location?",
        "expect": "either",
    },
    {
        "id": "dish",
        "question": "What was our best-selling dish last month?",
        "expect": "clarify",  # there is no menu data, so it should not make up SQL
        "answers": ["ok, then show me what you can"],
    },
    {
        "id": "server_sales",
        "question": "Which server brought in the most sales last month?",
        "expect": "clarify",  # sales are not linked to servers
        "answers": ["ok, then show me what you can"],
    },
]


# ------------- Checking the agent's numbers ----------------
def matches(expected, value, percent):
    if not isinstance(value, (int, float)):
        return False
    tolerance = 0.06 if percent else 0.02
    if abs(value - expected) <= tolerance:
        return True
    return percent and abs(value * 100 - expected) <= tolerance  # 0.162 means 16.2%


def check_numbers(case, rows):
    """For each location in the answer key, look for its row and the right number."""
    key_conn = connect()  # own connection, without the agent's time limit
    expected = key_conn.execute(case["reference"]).fetchall()
    key_conn.close()
    wrong = []
    for name, value in expected:
        row = next((r for r in rows if name in r), None)
        if row is None or not any(matches(value, v, case.get("percent")) for v in row):
            wrong.append(f"{name}: expected {value:,.2f}, got {row}")
    return wrong


# ------------- Running one question ----------------
def run_case(client, conn, system_message, case):
    messages = [system_message, {"role": "user", "content": case["question"]}]
    answers = list(case.get("answers", []))
    asked = []

    def fake_input(prompt=""):
        asked.append(messages[-1]["content"])  # the agent's question
        return answers.pop(0) if answers else "quit"

    builtins.input = fake_input
    result = {"id": case["id"], "question": case["question"], "expect": case["expect"]}
    try:
        for _ in range(2):  # same retry rule as the chat
            sql = agent.get_sql(client, messages)
            try:
                columns, rows = run_query(conn, sql)
                break
            except sqlite3.Error as error:
                result.setdefault("sql_errors", []).append(str(error))
                messages.append(
                    {
                        "role": "user",
                        "content": f"That SQL failed: {error}. Please fix it.",
                    }
                )
        else:
            result["outcome"] = "gave up after 2 SQL errors"
            return result
    except SystemExit:
        result["outcome"] = "kept asking (ran out of scripted answers)"
        result["questions_asked"] = [json.loads(q)["question"] for q in asked]
        return result

    result["questions_asked"] = [json.loads(q)["question"] for q in asked]
    result["sql"] = sql
    result["columns"] = columns
    result["rows"] = [list(r) for r in rows]
    result["explanation"] = agent.explain_answer(client, messages, columns, rows)

    # score it
    did_ask = bool(asked)
    result["asked_correctly"] = case["expect"] == "either" or did_ask == (
        case["expect"] == "clarify"
    )
    if "reference" in case:
        result["wrong_numbers"] = check_numbers(case, rows)
    result["outcome"] = "answered"
    return result


def main():
    load_dotenv()
    client = Groq(max_retries=5)

    # count tokens used
    tokens = {"total": 0, "calls": 0}
    original_create = client.chat.completions.create

    def counting_create(**kwargs):
        response = original_create(**kwargs)
        tokens["total"] += response.usage.total_tokens
        tokens["calls"] += 1
        return response

    client.chat.completions.create = counting_create

    conn = connect()
    locations = [row[0] for row in conn.execute("SELECT name FROM locations")]
    system_message = {
        "role": "system",
        "content": agent.build_instructions(get_schema(conn), date.today(), locations),
    }

    args = sys.argv[1:]
    repeat = 1
    if "--repeat" in args:
        repeat = int(args[args.index("--repeat") + 1])
        args = args[: args.index("--repeat")]
    cases = [c for c in CASES if not args or c["id"] in args]

    results = []
    for case in cases:
        for attempt in range(repeat):
            result = run_case(client, conn, system_message, case)
            result["attempt"] = attempt + 1
            results.append(result)
            ok = result.get("asked_correctly") and not result.get("wrong_numbers")
            print(
                f"{'PASS' if ok else 'CHECK'}  {case['id']} #{attempt + 1}: {result['outcome']}"
            )

    RESULTS_PATH.write_text(json.dumps(results, indent=2, default=str))
    print(
        f"\n{tokens['calls']} AI calls, {tokens['total']:,} tokens. Saved to {RESULTS_PATH}"
    )


if __name__ == "__main__":
    main()
