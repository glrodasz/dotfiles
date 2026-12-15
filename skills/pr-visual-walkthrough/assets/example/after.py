"""PR 42, after: the tool pauses and the next turn resumes the same quote.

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
    pending = tool_context.state.get(PENDING)
    tool_context.state[PENDING] = None

    if pending and option:
        raw = fake_shipping(pending["question"], pending["quote_id"], option)
    else:
        raw = fake_shipping(question)

    if raw["status"] == "paused":
        tool_context.state[PENDING] = {"question": question, "quote_id": raw["quote_id"]}
        return {"state": "needs_choice",
                "prompt": raw["ask"]["prompt"],
                "options": raw["ask"]["options"]}

    return {"state": "found", "answer": raw["answer"]}


def simulated_model(user_text, session_state):
    """Plays the LLM: picks the tool call, as the agent instruction asks."""
    if session_state.get(PENDING):
        return {"question": "shipping cost Lisbon", "option": user_text}
    return {"question": user_text}


def main():
    session_state = {}
    for text in ["How much is shipping to Lisbon?", "Express"]:
        print(f"User: {text}")
        call = simulated_model(text, session_state)
        result = lookup(tool_context=FakeToolContext(session_state), **call)
        print(f"[tool lookup] -> {result['state']}")


if __name__ == "__main__":
    main()
