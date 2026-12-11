"""A scripted stand-in for the language model, shared by the agent tests."""

import json
from types import SimpleNamespace

from agent.llm import LLM, LLMConfig


def msg_text(text):
    return SimpleNamespace(content=text, tool_calls=None)


def msg_tools(*calls):
    return SimpleNamespace(
        content=None,
        tool_calls=[
            SimpleNamespace(
                id=f"call_{i}",
                function=SimpleNamespace(
                    name=name, arguments=args if isinstance(args, str) else json.dumps(args)
                ),
            )
            for i, (name, args) in enumerate(calls)
        ],
    )


class ScriptedClient:
    """Looks like the OpenAI client; answers from a fixed script, then from `default`."""

    def __init__(self, script, default=None):
        self.script, self.default, self.requests = list(script), default, []
        self.chat = SimpleNamespace(completions=SimpleNamespace(create=self._create))

    def _create(self, **kwargs):
        # snapshot: the agent keeps appending to its own message list after this call
        self.requests.append({**kwargs, "messages": [dict(m) for m in kwargs["messages"]]})
        message = self.script.pop(0) if self.script else self.default
        return SimpleNamespace(choices=[SimpleNamespace(message=message)])


def make_llm(script, default=None):
    config = LLMConfig("test", "http://unused", "key", "test-model", 0.0)
    return LLM(config, client=ScriptedClient(script, default))


# ------------------------------- shared by the triage, checker and orchestrator tests ---


def triage_json(intent, order_id=None, urgency="normal", summary="test"):
    return msg_text(
        json.dumps({"intent": intent, "order_id": order_id, "urgency": urgency, "summary": summary})
    )


APPROVE = msg_text('{"approved": true, "problems": []}')

# the original pipeline: the model triages every message and reviews every reply
STRICT = {"triage": "model", "checker": "full"}


def step(tool, result, **arguments):
    return {"tool": tool, "arguments": arguments, "result": result}
