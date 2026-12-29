"""One call per document (DESIGN.md §4), behind a backend interface so another
model can be added later.

Transport errors (timeout, lost connection, HTTP 429 or 5xx) are retried with
backoff; any other HTTP error stops the run. A refusal, truncated or empty
answer is a model outcome: returned as is, never retried, counted as a failed
document. Each result keeps the request and response exactly as sent and
received.
"""

from __future__ import annotations

import json
import time
from abc import ABC, abstractmethod
from dataclasses import asdict, dataclass, field
from datetime import datetime, timezone

MODEL = "gpt-5.2-2025-12-11"
MAX_OUTPUT_TOKENS = 16384
RETRIES = 3
BACKOFF_SECONDS = (5, 20, 60)
TIMEOUT_SECONDS = 300


class TransportError(Exception):
    def __init__(self, message: str, http_status: int | None = None):
        super().__init__(message)
        self.http_status = http_status
        self.attempts: list[dict] = []      # every attempt, set by complete()


class RequestError(Exception):
    """An HTTP error that is not a transport error (400, 401, 404 ...)."""

    def __init__(self, message: str, http_status: int | None = None):
        super().__init__(message)
        self.http_status = http_status
        self.attempts: list[dict] = []


@dataclass
class Sent:
    """What the transport returned."""
    http_status: int
    headers: dict
    body: str


@dataclass
class Result:
    request: dict                       # as sent, every attempt the same
    http_status: int
    headers: dict
    body: str                           # the response body, unchanged
    attempts: list[dict]                # one per attempt: time, seconds, outcome
    seconds: float                      # the successful attempt
    model_returned: str | None
    finish_reason: str | None           # "completed", or why not ("max_output_tokens", ...)
    refusal: str | None
    output_text: str | None
    usage: dict = field(default_factory=dict)   # input_tokens, cached_tokens, output_tokens

    def to_json(self) -> dict:
        return asdict(self)


def _utc() -> str:
    return datetime.now(timezone.utc).strftime("%Y-%m-%dT%H:%M:%S.%fZ")


class Backend(ABC):
    name: str

    @abstractmethod
    def params(self) -> dict:
        """The fixed call parameters, for the manifest."""

    @abstractmethod
    def build_request(self, system: str, user: str, schema: dict, name: str = "extraction_v1") -> dict:
        """The request body. An empty system message is left out."""

    @abstractmethod
    def send(self, request: dict) -> Sent:
        """Send once. Raise TransportError or RequestError."""

    @abstractmethod
    def read(self, body: str) -> dict:
        """model_returned, finish_reason, refusal, output_text, usage."""

    def complete(self, system: str, user: str, schema: dict, sleep=time.sleep,
                 name: str = "extraction_v1") -> Result:
        request = self.build_request(system, user, schema, name)
        frozen = json.dumps(request, sort_keys=True)
        attempts = []
        for attempt in range(1, RETRIES + 2):
            if json.dumps(request, sort_keys=True) != frozen:
                raise RuntimeError("the request changed between attempts")
            started, t0 = _utc(), time.monotonic()
            try:
                sent = self.send(request)
            except TransportError as e:
                attempts.append({"attempt": attempt, "started_utc": started,
                                 "seconds": round(time.monotonic() - t0, 3), "outcome": "transport_error",
                                 "http_status": e.http_status, "error": str(e)})
                if attempt > RETRIES:
                    final = TransportError(f"{attempt} attempts failed in transport; last: {e}",
                                           e.http_status)
                    final.attempts = attempts
                    raise final from e
                sleep(BACKOFF_SECONDS[attempt - 1])
                continue
            except RequestError as e:
                attempts.append({"attempt": attempt, "started_utc": started,
                                 "seconds": round(time.monotonic() - t0, 3),
                                 "outcome": "request_error", "http_status": e.http_status,
                                 "error": str(e)})
                e.attempts = attempts
                raise
            seconds = round(time.monotonic() - t0, 3)
            attempts.append({"attempt": attempt, "started_utc": started, "seconds": seconds,
                             "outcome": "response", "http_status": sent.http_status})
            return Result(request, sent.http_status, sent.headers, sent.body, attempts, seconds,
                          **self.read(sent.body))
        raise AssertionError("unreachable")


class OpenAIBackend(Backend):
    """The Responses API, as in checks/model_check_2026-10-25.py: the pinned
    snapshot, reasoning effort none, temperature 0, store false, no tools,
    strict json_schema output. The SDK's own retries are off, so every
    attempt is made and logged here."""

    name = "openai"

    def __init__(self, model: str = MODEL, max_output_tokens: int = MAX_OUTPUT_TOKENS, client=None):
        self.model, self.max_output_tokens, self._client = model, max_output_tokens, client

    def params(self) -> dict:
        return {"backend": self.name, "api": "responses", "model": self.model,
                "reasoning": {"effort": "none"}, "temperature": 0, "store": False, "tools": "none",
                "text_format": {"type": "json_schema", "name": "extraction_v1", "strict": True},
                "max_output_tokens": self.max_output_tokens, "sdk_retries": 0,
                "timeout_seconds": TIMEOUT_SECONDS}

    def build_request(self, system: str, user: str, schema: dict, name: str = "extraction_v1") -> dict:
        messages = ([{"role": "system", "content": system}] if system else []) \
            + [{"role": "user", "content": user}]
        return {"model": self.model, "reasoning": {"effort": "none"}, "temperature": 0,
                "store": False, "max_output_tokens": self.max_output_tokens, "input": messages,
                "text": {"format": {"type": "json_schema", "name": name, "strict": True,
                                    "schema": schema}}}

    def client(self):
        if self._client is None:
            from openai import OpenAI
            self._client = OpenAI(max_retries=0, timeout=TIMEOUT_SECONDS)
        return self._client

    def send(self, request: dict) -> Sent:
        import openai
        try:
            raw = self.client().responses.with_raw_response.create(**request)
        except (openai.APITimeoutError, openai.APIConnectionError) as e:
            raise TransportError(f"{type(e).__name__}: {e}") from e
        except openai.APIStatusError as e:
            if e.status_code == 429 or e.status_code >= 500:
                raise TransportError(f"HTTP {e.status_code}: {e}", e.status_code) from e
            raise RequestError(f"HTTP {e.status_code}: {e}", e.status_code) from e
        keep = ("x-request-id", "openai-processing-ms", "openai-model", "date")
        return Sent(raw.status_code, {k: raw.headers[k] for k in keep if k in raw.headers}, raw.text)

    def read(self, body: str) -> dict:
        r = json.loads(body)
        texts, refusals = [], []
        for item in r.get("output") or []:
            if item.get("type") != "message":
                continue
            for c in item.get("content") or []:
                if c.get("type") == "output_text":
                    texts.append(c.get("text", ""))
                elif c.get("type") == "refusal":
                    refusals.append(c.get("refusal", ""))
        status = r.get("status")
        finish = "completed" if status == "completed" else \
            ((r.get("incomplete_details") or {}).get("reason") or status)
        u = r.get("usage") or {}
        return {"model_returned": r.get("model"), "finish_reason": finish,
                "refusal": "\n".join(refusals) if refusals else None,
                "output_text": "".join(texts) if texts else None,
                "usage": {"input_tokens": u.get("input_tokens"),
                          "cached_tokens": (u.get("input_tokens_details") or {}).get("cached_tokens"),
                          "output_tokens": u.get("output_tokens")}}


class MockBackend(OpenAIBackend):
    """For tests: the OpenAI request and response shapes, no network.
    answer(request) returns the response body as a dict, or raises
    TransportError / RequestError. Every request sent is kept in sent."""

    name = "mock"

    def __init__(self, answer, model: str = MODEL, max_output_tokens: int = MAX_OUTPUT_TOKENS):
        super().__init__(model, max_output_tokens, client=False)
        self.answer, self.sent = answer, []

    def send(self, request: dict) -> Sent:
        self.sent.append(json.loads(json.dumps(request)))
        return Sent(200, {"x-request-id": f"mock-{len(self.sent)}"}, json.dumps(self.answer(request)))


def response_body(output: dict | None = None, *, refusal: str | None = None, status: str = "completed",
                  reason: str | None = None, model: str = MODEL, usage=(1000, 800, 50)) -> dict:
    """A Responses API body, for the mock."""
    content = [{"type": "refusal", "refusal": refusal}] if refusal else \
        ([{"type": "output_text", "text": json.dumps(output) if not isinstance(output, str) else output}]
         if output is not None else [])
    return {"id": "resp_mock", "object": "response", "model": model, "status": status,
            "incomplete_details": {"reason": reason} if reason else None,
            "output": [{"type": "message", "role": "assistant", "content": content}],
            "usage": {"input_tokens": usage[0], "input_tokens_details": {"cached_tokens": usage[1]},
                      "output_tokens": usage[2]}}
