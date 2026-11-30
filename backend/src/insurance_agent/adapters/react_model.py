from __future__ import annotations

from contextlib import contextmanager
from contextvars import ContextVar
import json
import os
from urllib.parse import urlsplit

import httpx

from insurance_agent.orchestration.react import Action, Observation, SelectionError


_GATEWAY = "https://ai-gateway.vercel.sh/v1"
_request_identity: ContextVar[str | None] = ContextVar("week3_request_identity", default=None)


@contextmanager
def use_vercel_identity(token: str | None):
    marker = _request_identity.set(token if os.getenv("VERCEL") == "1" else None)
    try:
        yield
    finally:
        _request_identity.reset(marker)


_INSTRUCTIONS = (
    "Help a resident compare Swiss basic insurance. Select exactly one available tool per turn. "
    "Search preferred prices before guidance so the guidance can reflect the best plan. "
    "If the search misses the budget and wider search is permitted, search other models next. "
    "Once pricing and relevant guidance are available, finish the review. "
    "Use the observations from tools. Complete the task using tool calls only."
)
_TOOL_DESCRIPTIONS = {
    Action.SEARCH_PREFERRED: "Read published premiums for the resident's existing choices. Start here.",
    Action.SEARCH_OTHER_MODELS: (
        "Read published premiums across other insurance models, keeping all other choices. "
        "Use after an initial budget miss when wider search is permitted."
    ),
    Action.RETRIEVE_GUIDANCE: "Read official guidance relevant to the resulting plan or accident cover.",
    Action.FINISH: "Return the verified comparison and source links to the resident for review.",
}


class ChatToolSelector:
    def __init__(self, model: str, base_url: str, api_key: str | None = None) -> None:
        self._model = model
        self._url = base_url.rstrip("/") + "/chat/completions"
        self._api_key = api_key
        self._gateway = base_url.rstrip("/") == _GATEWAY

    @classmethod
    def from_environment(cls) -> ChatToolSelector | None:
        model = os.getenv("WEEK3_REACT_MODEL")
        if not model:
            return None
        base_url = os.getenv("WEEK3_REACT_BASE_URL", "https://api.openai.com/v1")
        target = urlsplit(base_url)
        loopback = target.hostname in {"127.0.0.1", "localhost", "::1"}
        if target.scheme != "https" and not (loopback and target.scheme == "http"):
            raise ValueError("Use an HTTPS model URL or a local HTTP endpoint.")
        api_key = os.getenv("WEEK3_REACT_API_KEY")
        if not loopback and base_url.rstrip("/") != _GATEWAY and not api_key:
            raise ValueError("Set WEEK3_REACT_API_KEY for a remote model endpoint.")
        return cls(model, base_url, api_key)

    def choose(
        self, actions: tuple[Action, ...], observations: tuple[Observation, ...], timeout: float,
    ) -> Action:
        messages: list[dict[str, object]] = [
            {"role": "system", "content": _INSTRUCTIONS},
            {"role": "user", "content": "Find an appropriate published comparison for the saved choices."},
        ]
        for index, observation in enumerate(observations):
            call_id = f"call_step_{index}"
            messages.extend([
                {"role": "assistant", "tool_calls": [{
                    "id": call_id, "type": "function",
                    "function": {"name": observation.action.value, "arguments": "{}"},
                }]},
                {"role": "tool", "tool_call_id": call_id, "content": json.dumps(observation.facts)},
            ])

        # Keep prior tool definitions available to providers that validate message history.
        available = tuple(dict.fromkeys((*actions, *(item.action for item in observations))))
        tools = [{
            "type": "function",
            "function": {
                "name": action.value,
                "description": (
                    _TOOL_DESCRIPTIONS[action] if action in actions
                    else "Already used or currently unavailable. Select an available tool."
                ),
                "parameters": {"type": "object", "properties": {}, "additionalProperties": False},
            },
        } for action in available]
        messages.append({
            "role": "user", "content": "Available now: " + ", ".join(action.value for action in actions),
        })
        key = self._api_key or (_request_identity.get() if self._gateway else None)
        if self._gateway and not key:
            raise SelectionError("The hosted model identity is unavailable")
        payload = {
            "model": self._model, "messages": messages, "tools": tools,
            "tool_choice": "required", "parallel_tool_calls": False,
            "temperature": 0, "max_tokens": 96,
        }
        if self._gateway:
            payload["reasoning"] = {"effort": "none"}
        try:
            response = httpx.post(
                self._url, headers={"Authorization": f"Bearer {key}"} if key else {},
                follow_redirects=False, timeout=min(timeout, 4.0), json=payload,
            )
            response.raise_for_status()
            calls = response.json()["choices"][0]["message"]["tool_calls"]
            if len(calls) != 1:
                raise SelectionError("The model must select one tool")
            function = calls[0]["function"]
            action = Action(function["name"])
            if json.loads(function["arguments"]) != {} or action not in actions:
                raise SelectionError("The requested tool or arguments are outside the allowed set")
            return action
        except (httpx.HTTPError, KeyError, IndexError, TypeError, ValueError) as exc:
            if isinstance(exc, httpx.HTTPStatusError):
                error_type = _error_type(exc.response)
                status = f"Model endpoint returned HTTP {exc.response.status_code}"
                raise SelectionError(f"{status} ({error_type})" if error_type else status) from exc
            if isinstance(exc, httpx.TimeoutException):
                raise SelectionError("Model endpoint timed out") from exc
            raise SelectionError("The model returned no valid tool selection") from exc


def _error_type(response: httpx.Response) -> str | None:
    try:
        error_type = response.json()["error"]["type"]
    except (KeyError, TypeError, ValueError):
        return None
    if isinstance(error_type, str) and len(error_type) < 64 and error_type.isidentifier():
        return error_type
    return None
