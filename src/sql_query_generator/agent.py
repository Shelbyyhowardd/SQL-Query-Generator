import json
import sqlite3
from datetime import date

from dotenv import load_dotenv
from groq import Groq

from sql_query_generator.db.connection import connect, get_schema, run_query

# the AI agent: turns a manager's question into SQL, and asks first if it's unclear
# Code based off of Groq Examples on their website: https://console.groq.com/docs/structured-outputs#sql-query-generation

# ------------- Settings ----------------
MODEL = "openai/gpt-oss-120b"  # runs on Groq


# How the response will be formatted, so the AI can tell us if it needs to clarify the request or if it can generate SQL
RESPONSE_FORMAT = {
    "type": "json_schema",
    "json_schema": {
        "name": "agent_reply",
        "strict": True,  # the reply must match this format
        "schema": {
            "type": "object",
            "properties": {
                "reason": {"type": "string"},  # why the request is clear or unclear
                "action": {"type": "string", "enum": ["clarify", "sql"]},
                # question is filled in when action is "clarify"
                "question": {"type": ["string", "null"]},
                "sql": {"type": ["string", "null"]},  # filled in when action is "sql"
            },
            "required": ["reason", "action", "question", "sql"],
            # Example: reason is "best could mean many things", so action is clarify and sql is null
            "additionalProperties": False,
        },
    },
}


# ------------- Step 1: instructions ----------------
# tell the AI its job, the table layout, today's date, and what terms like "net sales" mean
def build_instructions(schema, today, locations):
    return f"""You are a friendly data assistant for the corporate team of a restaurant group.
The people you help know the business but do not know databases. Use plain, everyday words.

Your job is to turn their request into one SQLite SELECT query.

Today is {today}. "Last month" means the previous full calendar month.

Our locations: {", ".join(locations)}
- People may shorten or misspell these names. Use the closest match, with its exact name in the SQL.
- If more than one location could match, such as "downtown", ask which one they mean.

How we define things:
- Net sales = gross sales - discounts - refunds
- Profit after purchases = net sales - purchases
- Full profit = net sales - purchases - labor - operating expenses (rent, utilities, marketing, other)
- Profit percentage = full profit / net sales
- Prime cost = food purchases + labor (not packaging, cleaning supplies or other purchases)

Data we don't have: dish or menu sales, and sales or orders by employee.

When to ask a question (action "clarify"):
- A word could mean different things that would change the answer, such as "best", "top" or "performing".
- Ask one short question and offer 2 to 4 choices in plain words. Never mention tables, columns or SQL.
- Only offer choices the tables below can answer.
- If we don't have the data they ask for, say what is missing and offer the closest choices we do have. Keep asking until they pick one; never just say no.

When to answer (action "sql"):
- The request is already clear, or they have answered your question. Do not ask about small details.

Rules for the SQL:
- Only use the tables and columns below.
- Total each table by location in its own CTE before joining, so nothing is counted twice.
- Never give a CTE the same name as a table. Use names like purchase_totals.
- Money is stored in cents. Do the whole calculation in cents, then put brackets around it before dividing by 100.0,
  such as ROUND((net - purchases - labor) / 100.0, 2). Round to 2 decimals.
- Show percentages as numbers from 0 to 100, such as ROUND(100.0 * a / b, 2).
- Give columns readable names, such as "Net Sales".
- Full profit only works for complete months, because rent is charged on the 1st.
- For "best" or "top" questions about locations, show every location ranked, not just the winner.

Database tables:
{schema}
"""


# ------------- Step 2: ask the AI ----------------
# send the conversation to Groq and return its decision:
#   a clarifying question, or the finished SQL
def ask_ai(client, messages):
    response = client.chat.completions.create(
        model=MODEL,
        messages=messages,
        response_format=RESPONSE_FORMAT,
        temperature=0,  # gives more consistent answers to the same question
    )

    # turns the reply into a Python dict, so we can read the reason, action, question and sql
    return json.loads(response.choices[0].message.content)


# ------------- Step 3: the agent loop ----------------
# keep asking the manager questions until the request is clear, then return the SQL
def get_sql(client, messages):
    while True:
        reply = ask_ai(client, messages)
        messages.append({"role": "assistant", "content": json.dumps(reply)})

        if reply["sql"]:
            return reply["sql"]

        print(f"\nAgent: {reply['question'] or 'Could you say that another way?'}")
        answer = input("You: ")
        if answer.strip().lower() == "quit":
            raise SystemExit  # close the chat
        messages.append({"role": "user", "content": answer})


# ------------- Extra Formatting Functions ----------------


# prints the results in neat columns
def print_table(columns, rows):
    table = [columns]

    for row in rows:
        table.append(
            [
                f"{value:,.2f}" if isinstance(value, float) else str(value)
                for value in row
            ]
        )
    widths = [max(len(row[i]) for row in table) for i in range(len(columns))]

    for row in table:
        print("  ".join(cell.ljust(width) for cell, width in zip(row, widths)))


# ask the AI to explain the results in plain English
def explain_answer(client, messages, columns, rows):
    prompt = f"""Answer the manager's last question in one or two short, friendly sentences.
Only use the numbers in the results. Write money like $1,234 and percentages like 16.2%. Do not mention SQL or databases.
Write plain text only, with no markdown such as **bold**.
If the results answer a different question than the one asked, say so first.

Conversation: {messages[1:]}
Result columns: {columns}
Result rows: {rows}"""
    response = client.chat.completions.create(
        model=MODEL,
        messages=[{"role": "user", "content": prompt}],
        temperature=0,
    )
    return response.choices[0].message.content


# ------------- Step 4: the chat ----------------
# connect to the database and Groq, take questions, run the SQL, and print the results
def main() -> None:
    load_dotenv()  # reads GROQ_API_KEY from .env
    client = Groq(max_retries=5)  # wait and retry if we hit the free limit
    conn = connect()
    locations = [row[0] for row in conn.execute("SELECT name FROM locations")]
    messages = [
        {
            "role": "system",
            "content": build_instructions(get_schema(conn), date.today(), locations),
        }
    ]

    # Instructions for the user, main chat loop, and printing the results
    print("Ask a question about your restaurants, or type 'quit' to stop.")
    print("Type 'sql' to see the query behind the last answer.")
    sql = "No query yet."
    while True:
        question = input("\nYou: ")
        if question.strip().lower() == "quit":
            break
        if question.strip().lower() == "sql":
            print(f"\n{sql}")
            continue
        messages.append({"role": "user", "content": question})

        # if the SQL fails, show the AI the error and let it try once more
        for attempt in range(2):
            sql = get_sql(client, messages)
            try:
                columns, rows = run_query(conn, sql)
                break
            except sqlite3.Error as error:
                messages.append(
                    {
                        "role": "user",
                        "content": f"That SQL failed: {error}. Please fix it.",
                    }
                )
        else:
            print(
                "\nAgent: Sorry, I couldn't work that one out. Could you ask it another way?"
            )
            continue

        print(f"\nAgent: {explain_answer(client, messages, columns, rows)}\n")
        print_table(columns, rows)


if __name__ == "__main__":
    main()
