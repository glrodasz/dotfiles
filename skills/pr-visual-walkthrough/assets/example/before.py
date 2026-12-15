"""PR 42, before: the tool ignores the pause, so the service's question is lost.

simulated_model plays the LLM so the example runs without an API key.
"""

PENDING = "pending_choice"


class FakeToolContext:
    """Stands in for google.adk.tools.ToolContext. Only state is used."""

    def __init__(self, state):
        self.state = state

    def __repr__(self):
        return f"ToolContext(state={self.state})"


def fake_shipping(question, quote_id=None, option=None):
    if option is None:
        return {"status": "paused", "quote_id": "quote-1",
                "ask": {"prompt": "Standard or express shipping?",
                        "options": ["Standard", "Express"]}}
    return {"status": "completed", "answer": f"{option} shipping to Lisbon: 12 EUR"}


def lookup(question, tool_context, option=""):
    raw = fake_shipping(question)

    if raw.get("answer"):
        return {"state": "found", "answer": raw["answer"]}

    return {"state": "not_found"}


def simulated_model(user_text, session_state):
    """Plays the LLM: picks the tool call, as the agent instruction asks."""
    return {"question": user_text}


def main():
    session_state = {}
    for text in ["How much is shipping to Lisbon?"]:
        print(f"User: {text}")
        call = simulated_model(text, session_state)
        result = lookup(tool_context=FakeToolContext(session_state), **call)
        print(f"[tool lookup] -> {result['state']}")


if __name__ == "__main__":
    main()
