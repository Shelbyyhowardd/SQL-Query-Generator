# Testing and Accuracy Log

This file tracks how the SQL Query Generator agent is tested, how accurate it is, and every change made to improve it. The AI model itself is not retrained. Accuracy improves by testing the agent with set questions, finding where it goes wrong, and adjusting its instructions and code.

## Results so far

| What | Result |
|---|---|
| Code tests | 17/17 pass |
| Accuracy runs | 4 rounds (Runs 0–3) |
| Score | 21/23 in Runs 1 and 2, then 8/8 on the questions that had failed, after prompt changes |
| Problems found and fixed | 8: 2 from hand testing, 6 from scored runs |

## Why we are testing

The agent is built for restaurant managers who don't know SQL, so they can't check the query themselves. A wrong number can lead to a wrong business decision. The agent has to:

- **Ask when a request is unclear.** For example, "best location" could mean sales or profit.
- **Answer without asking when a request is clear,** so it doesn't slow the manager down.
- **Return the correct numbers,** checked against answers worked out by hand.
- **Stay safe.** It must never change or delete data.

## How we test

| Layer | What it checks | Uses Groq tokens? |
|---|---|---|
| 1. Code tests | The database, read-only safety and the chat loop, with a fake AI | No |
| 2. Answer key | The correct SQL for each test question, written by hand and run on the database | No |
| 3. Accuracy test | The agent's answers to the test questions, compared with the answer key | Yes |

## Test files

I used Claude to create the test files, so each part of the agent is checked: the database, the safe connection, the chat loop and the accuracy of its answers. Every run, and the fixes that followed, is logged below.

| File | What it does | Uses Groq tokens? |
|---|---|---|
| [tests/conftest.py](../tests/conftest.py) | Shared setup. Builds a fresh test database in a temporary folder for a fixed date, so the real `data/store.db` is never touched and the results never change | No |
| [tests/test_database.py](../tests/test_database.py) | Checks the seed script: row counts, foreign keys, the 18-month date range, and that the fixed random seed gives the same data every time | No |
| [tests/test_connection.py](../tests/test_connection.py) | Checks the agent's safe connection: data can't be changed or deleted, the AI can see all 6 tables, queries return at most 100 rows, and a query that never ends is stopped | No |
| [tests/test_agent.py](../tests/test_agent.py) | Checks the chat loop with a fake AI that returns replies written in advance: asking and waiting for an answer, `quit` mid-question, an empty AI reply, one retry after failed SQL, and giving up politely after two failures | No |
| [tests/run_eval.py](../tests/run_eval.py) | The accuracy test. Sends the test questions to the real agent, gives scripted answers to its clarifying questions, and compares its numbers with an answer key written by hand | Yes, about 2,000 tokens per AI call |

## Code tests

Run with `uv run pytest`. There are 17 tests, "Cannot change data" runs 4 times, once for each command. These use a test database built for a fixed date (2026-12-01) and a fake AI, so they cost no tokens.

| Test | What it checks | Result |
|---|---|---|
| Row counts | The seed script creates the expected number of locations, employees, sales days and bills | Pass |
| Foreign keys | Every row points to a location or employee that exists | Pass |
| History dates | Data runs from 18 months back through yesterday | Pass |
| Same data every run | The fixed random seed gives everyone the same data | Pass |
| Cannot change data | `DELETE`, `DROP`, `INSERT` and `UPDATE` are all blocked | Pass |
| Schema | The agent can see all 6 tables | Pass |
| Row limit | A query returns no more than 100 rows | Pass |
| Time limit | A query that never ends is stopped | Pass |
| Clear question | The agent writes SQL without asking a question | Pass |
| Unclear question | The agent asks, waits, and sends the answer back to the AI | Pass |
| `quit` mid-question | The chat closes while the agent is asking a question | Pass |
| Empty AI reply | A reply with no question and no SQL doesn't crash the chat | Pass |
| Failed SQL | The error goes back to the AI, which gets one retry | Pass |
| Two failures | The agent says sorry instead of crashing | Pass |

## Test questions

Run with `uv run python tests/run_eval.py` (uses Groq tokens). The questions and the answer key are in [tests/run_eval.py](../tests/run_eval.py). "Last month" is November 2026. A number counts as correct if it is within 2 cents, or 0.06 percentage points.

| # | ID | Type | Question | Expected | Answer to its question |
|---|---|---|---|---|---|
| 1 | best_profit_pct | Unclear | give me the best restunart of last month | Ask, then rank by profit % | profit percentage |
| 2 | best_full_profit | Unclear | give me the best restunart of last month | Ask, then rank by full profit | profit after all costs |
| 3 | best_net_sales | Unclear | give me the best restunart of last month | Ask, then rank by net sales | net sales |
| 4 | labor_pct | Percentage | What was labor cost as a percentage of net sales for each location last month? | Answer | |
| 5 | food_cost_pct | Percentage | What was our food cost percentage at each store last month? | Answer | |
| 6 | discount_rate | Percentage | What percent of gross sales did we give away in discounts last month, by location? | Answer | |
| 7 | sales_share | Percentage | What share of the group's total net sales did each location bring in last month? | Answer | |
| 8 | avg_order | Calculation | What was the average order value at each location last month? | Answer | |
| 9 | sales_per_labor_hour | Calculation | How much net sales did each location make per labor hour last month? | Answer | |
| 10 | month_growth | Percentage | How much did net sales grow or shrink from October to November at each location, as a percent? | Answer | |
| 11 | year_growth | Percentage | Compare net sales for November this year with November last year for each location. What's the percent change? | Answer | |
| 12 | prime_cost | Percentage | What was the prime cost percentage for each location last month? | Ask or answer | food purchases plus labor |
| 13 | overtime_share | Percentage | What percent of labor hours were overtime at each location last month? | Answer | |
| 14 | best_weekday | Complex | Which day of the week has the highest average net sales at each location over the last 3 months? | Answer, checked by hand | |
| 15 | forecast | Complex | Based on the last 3 months, what should we expect December net sales to be for each location? | Ask or answer, checked by hand | |
| 16 | dish | Not in the data | What was our best-selling dish last month? | Ask, offer what it can do | ok, then show me what you can |
| 17 | server_sales | Not in the data | Which server brought in the most sales last month? | Ask, offer what it can do | ok, then show me what you can |

## Run log

| Run | Date | Model | What changed | Asked correctly | Answered correctly | Numbers correct | Score |
|---|---|---|---|---|---|---|---|
| 0 | 2026-12-11 | openai/gpt-oss-120b | First test of the working agent, checked by hand. Answers were accurate, but `quit` did not work and misspelled location names were not understood | Not scored | Not scored | Not scored | Not scored |
| 1 | 2026-12-11 | openai/gpt-oss-120b | First scored run. Questions 1–3 run 3 times each, the rest once (23 runs, 57 AI calls, about 101,000 tokens) | 23/23 | 23/23 | 17/19 | 21/23 |
| 2 | 2026-12-13 | openai/gpt-oss-120b | The 4 prompt changes from Run 1 (see Prompt changes). Same questions as Run 1 (57 AI calls, about 106,000 tokens) | 23/23 | 23/23 | 17/19 | 21/23 |
| 3 | 2026-12-13 | openai/gpt-oss-120b | Prompt changes E and F. Only the 4 questions that failed in Run 2: best_profit_pct and prime_cost 3 times each, dish and server_sales once (21 AI calls, about 42,000 tokens) | 8/8 | 8/8 | 6/6 | 8/8 |

## What failed and how it was fixed

| Run | Question | What went wrong | Fix |
|---|---|---|---|
| 0 | "Sales for hunting beach" | The agent did not know the location names, so a misspelled name returned no data | Added the list of location names to the agent's instructions, with a rule to use the closest match |
| 0 | Typing `quit` while the agent asked a question | The chat did not close | `quit` is now checked when answering the agent's questions too |
| 1 | best_full_profit (1 of 3 runs) | **Calculation error.** Profit showed in the millions, e.g. Downtown Disney $6,089,545.96 instead of $4,429.78. The SQL was `net - purchases - labor - expenses / 100.0`, so only expenses were turned into dollars. The other 2 runs were correct | Prompt change A. **Fixed in Run 2:** full profit correct in 3/3 runs |
| 1 | prime_cost | **Definition error.** Used all purchases (including packaging and cleaning) plus labor, giving 62.7%–72.5% instead of 58.2%–67.1%. Prime cost is not defined in the prompt, so it guessed | Prompt change B. **Fixed in Run 2:** now uses food purchases + labor. A new rounding problem showed up instead (see Run 2) |
| 1 | server_sales | **Agent error.** Rightly said sales are not tracked by server, but then offered "the server with the most orders", which we don't have either. After "show me what you can", it showed server labor cost instead of sales | Prompt change C. **Partly fixed in Run 2:** it now says first that it has no server sales data, then shows location sales. But it still offered "orders each server handled (if available)", which we don't have |
| 1 | Several | **Formatting.** Some explanations used `**bold**` markdown, which shows as stars in the terminal, and wrote "16.18 %" with a space | Prompt change D. **Fixed in Run 2:** no markdown in any explanation, and percentages written like 16.2% |
| 2 | best_profit_pct (1 of 3 runs), prime_cost | **Rounding error.** It returned percentages as fractions rounded to 2 decimals (0.16 instead of 16.18), so the detail was lost: the explanation said 16.0% for Orange Circle instead of 16.18%, and 67.0% prime cost for Downtown LA instead of 67.06%. The ranking was still right | Prompt change E. **Fixed in Run 3:** 6/6 runs showed percentages from 0 to 100 with full detail, e.g. 16.18% and 67.06% |
| 2 | server_sales | **Agent error (still).** Offered a choice we can't answer, "orders each server handled (if available)" | Prompt change F. **Fixed in Run 3:** it said there is no server sales data and only offered location sales choices we can answer |

## Prompt changes

Every change to the agent's instructions in [agent.py](../src/sql_query_generator/agent.py), and the run that tested it.

| Change | Made after | Tested in | What was added or changed |
|---|---|---|---|
| A | Run 1 | Run 2 | SQL rule: "Do the whole calculation in cents, then put brackets around it before dividing by 100.0, such as ROUND((net - purchases - labor) / 100.0, 2)." Replaced "Divide by 100.0 and round to 2 decimals." |
| B | Run 1 | Run 2 | Definition: "Prime cost = food purchases + labor (not packaging, cleaning supplies or other purchases)" |
| C | Run 1 | Run 2 | When to ask: "Only offer choices the tables below can answer." and "If we don't have the data they ask for, say what is missing and offer the closest choices we do have. Keep asking until they pick one; never just say no." Explanation step: "If the results answer a different question than the one asked, say so first." |
| D | Run 1 | Run 2 | Explanation step: "Write money like $1,234 and percentages like 16.2%." and "Write plain text only, with no markdown such as **bold**." |
| E | Run 2 | Run 3 | SQL rule: "Show percentages as numbers from 0 to 100, such as ROUND(100.0 * a / b, 2)." |
| F | Run 2 | Run 3 | New line before "When to ask": "Data we don't have: dish or menu sales, and sales or orders by employee." |

## Corrections to the test files

Bugs found in the tests themselves, not the agent.

| File | What went wrong | Fix |
|---|---|---|
| tests/test_agent.py | The fake AI saved a link to the conversation instead of a copy. The agent kept adding messages, so the retry test checked the wrong message and failed | The fake AI now saves a copy of the conversation as it was sent |
| tests/run_eval.py | The answer key used the agent's connection. The agent's 5-second time limit stayed on that connection, so after a slow Groq reply the answer key query was stopped and the first run crashed | The answer key now opens its own connection |

## Run 1 notes

- **"Best restaurant" works.** It asked a clarifying question in all 9 runs and chose the right winner in 8 of 9: Orange Circle by profit %, Huntington Beach Boardwalk by full profit, Downtown Disney by net sales. The one miss was the full profit calculation error, which put Downtown Disney first. It understood the misspelling "restunart".
- **Percentages are reliable.** Labor %, food cost %, discount rate, share of sales, overtime %, and month and year growth all matched the answer key exactly.
- **Complex questions it handled:** best weekday over 3 months (ranked with a window function, checked by hand: Saturday at every location) and a December forecast (average of September to November, checked by hand: Downtown Disney $199,178.52). The forecast is a simple average and ignores holidays, which a manager should know.
- **Questions without data:** for "best-selling dish" it explained there is no dish data and offered location sales instead, which is the behavior we want: keep asking instead of saying no.

## Run 2 notes

- **Same score as Run 1 (21/23), but the problems changed.** The Run 1 calculation error, prime cost definition and markdown are fixed. Both new failures share one cause: percentages returned as fractions and rounded too early.
- **"Best restaurant" still works.** It asked in all 9 runs and picked the right winner every time. The one profit % run with the rounding problem still ranked Orange Circle first.
- **Questions without data improved.** For both the dish and server questions, it said what was missing and offered something it could answer. For the server question, it now says up front that the result is location sales, not server sales.
- **Complex questions held up.** Best weekday and the forecast gave the same correct answers as Run 1.

## Run 3 notes

- **Every failure from Runs 1 and 2 is now fixed.** All 8 runs passed.
- **Percentages keep their detail.** Profit % and prime cost matched the answer key exactly in all 6 runs (Orange Circle 16.18%, Downtown LA prime cost 67.06%).
- **Questions without data work as intended.** For both the dish and server questions, it said what was missing, offered only choices it could answer, and kept the conversation going instead of saying no.
- **Small thing to watch:** explanations sometimes round to one decimal (16.2%) while the table shows two (16.18%), because the prompt's example is "16.2%". Both are correct; it's a style choice.
- **Not re-tested:** the other 13 questions passed in both Runs 1 and 2 and weren't affected by changes E and F, so they were skipped to save tokens. A full run before the interview would confirm nothing else changed.
