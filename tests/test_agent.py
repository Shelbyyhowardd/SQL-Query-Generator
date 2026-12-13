# checks the agent loop with a fake AI, so no Groq tokens are used
import json
from types import SimpleNamespace

import pytest

from sql_query_generator import agent

GOOD_SQL = "SELECT name FROM locations ORDER BY location_id"


class FakeClient:
    """Stands in for Groq: hands back the replies we give it, in order."""

    def __init__(self, replies):
        self.replies = list(replies)
        self.calls = []  # every message list the agent sent
        self.chat = SimpleNamespace(completions=SimpleNamespace(create=self.create))

    def create(self, **kwargs):
        self.calls.append(list(kwargs["messages"]))  # a copy, as it was when sent
        reply = self.replies.pop(0)
        content = reply if isinstance(reply, str) else json.dumps(reply)
        return SimpleNamespace(
            choices=[SimpleNamespace(message=SimpleNamespace(content=content))]
        )


def sql_reply(sql):
    return {"reason": "clear", "action": "sql", "question": None, "sql": sql}


def clarify_reply(question):
    return {"reason": "unclear", "action": "clarify", "question": question, "sql": None}


def type_in(monkeypatch, *answers):
    """Pretend the user types these answers, one per input() call."""
    answers = iter(answers)
    monkeypatch.setattr("builtins.input", lambda prompt="": next(answers))


# ------------- get_sql: the clarify loop ----------------
def test_clear_question_gets_sql_without_asking(monkeypatch):
    type_in(monkeypatch)  # input() would fail if the agent asked anything
    client = FakeClient([sql_reply(GOOD_SQL)])
    assert (
        agent.get_sql(client, [{"role": "user", "content": "list locations"}])
        == GOOD_SQL
    )


def test_unclear_question_waits_for_answer(monkeypatch):
    type_in(monkeypatch, "net sales")
    client = FakeClient(
        [clarify_reply("Best by sales or profit?"), sql_reply(GOOD_SQL)]
    )
    messages = [{"role": "user", "content": "best location?"}]

    assert agent.get_sql(client, messages) == GOOD_SQL
    assert (
        messages[-2]["content"] == "net sales"
    )  # the user's answer went back to the AI


def test_quit_while_agent_is_asking(monkeypatch):
    type_in(monkeypatch, "quit")
    client = FakeClient([clarify_reply("Which downtown?")])
    with pytest.raises(SystemExit):
        agent.get_sql(client, [{"role": "user", "content": "how did downtown do?"}])


def test_reply_with_no_question_and_no_sql(monkeypatch, capsys):
    type_in(monkeypatch, "list the locations")
    empty = {"reason": "?", "action": "sql", "question": None, "sql": None}
    client = FakeClient([empty, sql_reply(GOOD_SQL)])

    assert agent.get_sql(client, [{"role": "user", "content": "hmm"}]) == GOOD_SQL
    assert "Could you say that another way?" in capsys.readouterr().out


# ------------- main: the full chat ----------------
def run_chat(monkeypatch, replies, *typed):
    client = FakeClient(replies)
    monkeypatch.setattr(agent, "Groq", lambda **kwargs: client)
    type_in(monkeypatch, *typed)
    agent.main()
    return client


def test_failed_sql_gets_one_retry(test_database, monkeypatch, capsys):
    replies = [
        sql_reply("SELECT * FROM menu"),
        sql_reply(GOOD_SQL),
        "Here are your locations.",
    ]
    client = run_chat(monkeypatch, replies, "list locations", "quit")

    assert (
        "That SQL failed" in client.calls[1][-1]["content"]
    )  # the error went back to the AI
    output = capsys.readouterr().out
    assert "Here are your locations." in output
    assert "Downtown LA" in output  # the table was printed


def test_gives_up_after_two_failures(test_database, monkeypatch, capsys):
    replies = [sql_reply("SELECT * FROM menu"), sql_reply("SELECT * FROM menu")]
    run_chat(monkeypatch, replies, "list locations", "quit")
    assert "Sorry, I couldn't work that one out" in capsys.readouterr().out
