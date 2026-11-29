"""LLM adapters for the migration agents. All speak the harness protocol:
`chat(messages, tools) -> (assistant message in OpenAI chat format, usage {prompt_tokens, completion_tokens})`,
raising `harness.llm.LLMError` on failure (recoverable=True for unusable output the agent can retry).

Spec strings (`--llm` or config harness.llm):
    groq:<model>        Groq (GROQ_API_KEY), the existing adapter
    openai:<model>      any OpenAI-compatible endpoint: OPENAI_BASE_URL (default https://api.openai.com/v1)
                        + OPENAI_API_KEY; works for OpenRouter, Ollama (/v1), vLLM, Together, ...
    anthropic:<model>   Claude through the official `anthropic` SDK (pip install anthropic; ANTHROPIC_API_KEY
                        or an `ant auth login` profile). Default model claude-opus-5-5.
    replay:<dir>        deterministic stand-in (migrate.replay) for demos and tests, no network
"""
from __future__ import annotations

import json
import os
import time
import urllib.error
import urllib.request

from harness.llm import LLMError


def make_llm(spec, **kw):
    if isinstance(spec, dict):
        spec = dict(spec)
        adapter = spec.pop("adapter", "groq")
        model = spec.pop("model", None)
        kw = {**spec, **kw}
    else:
        adapter, _, model = str(spec).partition(":")
        model = model or None
    if ":" in adapter and "." in adapter:  # a harness-style "package.module:Class" adapter path
        from harness.registry import load_adapter
        return load_adapter(adapter, **({"model": model} if model else {}), **kw)
    if adapter == "groq":
        from harness.llm.groq import GroqLLM
        return GroqLLM(model=model, **kw)
    if adapter == "openai":
        return OpenAICompatLLM(model=model or "gpt-4o-mini", **kw)
    if adapter == "anthropic":
        return AnthropicLLM(model=model or "claude-opus-5-5", **kw)
    if adapter == "replay":
        from .replay import ReplayLLM
        return ReplayLLM(model or "demo/replay", **kw)
    raise LLMError(f"unknown LLM adapter {adapter!r}; use groq:, openai:, anthropic: or replay:")


class OpenAICompatLLM:
    """Plain HTTP against /chat/completions (stdlib only)."""

    def __init__(self, model: str, base_url: str | None = None, api_key: str | None = None,
                 temperature: float = 0.2, max_tokens: int = 8000, timeout: int = 300):
        self.model = model
        self.base_url = (base_url or os.environ.get("OPENAI_BASE_URL") or "https://api.openai.com/v1").rstrip("/")
        self.api_key = api_key or os.environ.get("OPENAI_API_KEY", "")
        self.temperature, self.max_tokens, self.timeout = temperature, max_tokens, timeout

    def chat(self, messages, tools=None, retries: int = 6):
        body = {"model": self.model, "messages": [_strip_private(m) for m in messages],
                "temperature": self.temperature, "max_tokens": self.max_tokens}
        if tools:
            body["tools"], body["tool_choice"] = tools, "auto"
        data = json.dumps(body).encode()
        headers = {"Content-Type": "application/json", "User-Agent": "cobol-migration-harness/0.3"}
        if self.api_key:
            headers["Authorization"] = f"Bearer {self.api_key}"
        for i in range(retries + 1):
            req = urllib.request.Request(f"{self.base_url}/chat/completions", data=data, headers=headers)
            try:
                with urllib.request.urlopen(req, timeout=self.timeout) as r:
                    out = json.load(r)
                return out["choices"][0]["message"], out.get("usage", {})
            except urllib.error.HTTPError as e:
                detail = e.read().decode(errors="replace")
                if e.code in (408, 409, 429, 500, 502, 503, 504) and i < retries:
                    time.sleep(min(2 ** (i + 1), 60))
                    continue
                raise LLMError(f"HTTP {e.code} from {self.base_url}: {detail[:500]}",
                               recoverable=e.code == 400 and "tool" in detail.lower())
            except (urllib.error.URLError, TimeoutError) as e:
                if i < retries:
                    time.sleep(min(2 ** (i + 1), 60))
                    continue
                raise LLMError(f"connection error to {self.base_url}: {e}")
            except (KeyError, IndexError, ValueError) as e:
                raise LLMError(f"unexpected response from {self.base_url}: {e}", recoverable=True)


def _strip_private(m: dict) -> dict:
    return {k: v for k, v in m.items() if not k.startswith("_")}


class AnthropicLLM:
    """Claude via the official SDK. Converts the harness's OpenAI-format history to Messages API blocks.
    Thinking blocks are not replayed (the harness elides old tool output, which edits history); text and
    tool calls are."""

    def __init__(self, model: str = "claude-opus-5-5", max_tokens: int = 16000, effort: str = "high"):
        try:
            import anthropic
        except ImportError as e:
            raise LLMError("the anthropic adapter needs the SDK: pip install anthropic") from e
        self._anthropic = anthropic
        self.client = anthropic.Anthropic()
        self.model, self.max_tokens, self.effort = model, max_tokens, effort

    @staticmethod
    def convert(messages: list[dict]) -> tuple[str, list[dict]]:
        system = messages[0]["content"] if messages and messages[0]["role"] == "system" else ""
        out: list[dict] = []
        for m in messages[1:] if system else messages:
            if m["role"] == "user":
                out.append({"role": "user", "content": [{"type": "text", "text": m["content"] or "(empty)"}]})
            elif m["role"] == "assistant":
                blocks = [{"type": "text", "text": m["content"]}] if m.get("content") else []
                for c in m.get("tool_calls") or []:
                    try:
                        args = json.loads(c["function"]["arguments"] or "{}")
                    except json.JSONDecodeError:
                        args = {}
                    blocks.append({"type": "tool_use", "id": c["id"], "name": c["function"]["name"],
                                   "input": args if isinstance(args, dict) else {}})
                out.append({"role": "assistant", "content": blocks or [{"type": "text", "text": "(no output)"}]})
            elif m["role"] == "tool":
                block = {"type": "tool_result", "tool_use_id": m["tool_call_id"], "content": m["content"] or "(empty)"}
                if out and out[-1]["role"] == "user" and all(b["type"] == "tool_result" for b in out[-1]["content"]):
                    out[-1]["content"].append(block)  # all results of one turn in a single user message
                else:
                    out.append({"role": "user", "content": [block]})
        return system, out

    def chat(self, messages, tools=None):
        a = self._anthropic
        system, msgs = self.convert(messages)
        kwargs = {"model": self.model, "max_tokens": self.max_tokens, "system": system, "messages": msgs,
                  "output_config": {"effort": self.effort}}
        if tools:
            kwargs["tools"] = [{"name": t["function"]["name"], "description": t["function"].get("description", ""),
                                "input_schema": t["function"].get("parameters") or {"type": "object", "properties": {}}}
                               for t in tools]
        try:
            resp = self.client.messages.create(**kwargs)
        except a.BadRequestError as e:
            raise LLMError(f"Anthropic 400: {e.message}")
        except a.AuthenticationError as e:
            raise LLMError(f"Anthropic authentication failed: {e.message}")
        except a.RateLimitError as e:
            raise LLMError(f"Anthropic rate limit after SDK retries: {e.message}")
        except a.APIStatusError as e:
            raise LLMError(f"Anthropic HTTP {e.status_code}: {e.message}")
        except a.APIConnectionError as e:
            raise LLMError(f"Anthropic connection error: {e}")
        if resp.stop_reason == "refusal":
            raise LLMError("the model declined the request (stop_reason=refusal)")
        text = "".join(b.text for b in resp.content if b.type == "text")
        calls = [{"id": b.id, "type": "function", "function": {"name": b.name, "arguments": json.dumps(b.input)}}
                 for b in resp.content if b.type == "tool_use"]
        msg = {"role": "assistant", "content": text}
        if calls:
            msg["tool_calls"] = calls
        elif resp.stop_reason == "max_tokens":
            raise LLMError("response hit max_tokens before a tool call", recoverable=True)
        return msg, {"prompt_tokens": resp.usage.input_tokens, "completion_tokens": resp.usage.output_tokens}
