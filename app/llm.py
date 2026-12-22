"""Thin wrapper around an OpenAI-compatible chat API (Groq by default) used by every bot.

Free-tier friendly: it tracks tokens used in the last 60 seconds (TPM), clamps each request to
fit under the limit, waits for the budget to refill, and learns the real limit from API errors.
"""
import collections
import json
import os
import re
import threading
import time

import requests

DEFAULT_BASE_URL = "https://api.groq.com/openai/v1"
DEFAULT_MODEL = "openai/gpt-oss-120b"
# Tried in order if the configured model no longer exists on the provider.
FALLBACK_MODELS = ["openai/gpt-oss-120b", "openai/gpt-oss-20b", "qwen/qwen3.6-27b"]
NETWORK_ERRORS = (requests.ConnectionError, requests.Timeout, requests.exceptions.ChunkedEncodingError)

_active_model: str | None = None
_limit_override: int | None = None  # tokens-per-minute limit learned from an API error
_window: collections.deque = collections.deque()  # (timestamp, tokens) used in the last 60s
_lock = threading.Lock()


# ---------- configuration ----------
def api_key() -> str | None:
    raw = os.getenv("LLM_API_KEY") or os.getenv("GROQ_API_KEY") or ""
    return raw.strip().strip("\"'").strip() or None  # tolerate stray quotes or spaces in .env


def key_hint() -> str:
    """Masked key, so you can see WHICH key was loaded without exposing it."""
    k = api_key()
    if not k:
        return "(no key loaded)"
    return f"{k[:7]}...{k[-4:]}" if len(k) > 14 else "(key looks too short)"


def check_key() -> tuple[bool, str]:
    """Asks the provider for its model list: a cheap way to verify the key works."""
    k = api_key()
    if not k:
        return False, "No API key loaded. Put GROQ_API_KEY=... in the .env file next to requirements.txt, then restart."
    try:
        r = requests.get(f"{base_url()}/models", headers={"Authorization": f"Bearer {k}"}, timeout=15)
    except NETWORK_ERRORS as err:
        return False, f"Could not reach {base_url()} ({type(err).__name__}). Check your internet or VPN."
    if r.status_code == 401:
        return False, (f"Groq rejected the loaded key {key_hint()} (401). Create a new key at "
                       "console.groq.com/keys, paste it into .env, and restart the server.")
    if not r.ok:
        return False, f"Key check returned HTTP {r.status_code}."
    return True, f"API key {key_hint()} is valid."


def base_url() -> str:
    return os.getenv("LLM_BASE_URL", DEFAULT_BASE_URL).rstrip("/")


def model() -> str:
    return _active_model or os.getenv("LLM_MODEL", DEFAULT_MODEL)


def tpm_limit() -> int:
    """Tokens-per-minute budget. 0 means unlimited (paid plans / other providers)."""
    if _limit_override:
        return _limit_override
    return int(os.getenv("TPM_LIMIT", "8000"))


CHARS_PER_TOKEN = 3.5  # typical for code with this model family; slightly conservative


class TooBig(RuntimeError):
    """The prompt alone does not fit the tokens-per-minute limit."""


def est_tokens(text: str) -> int:
    return int(len(text) / CHARS_PER_TOKEN) + 1


def _prompt_tokens(messages: list[dict], system: str | None) -> int:
    return sum(est_tokens(m["content"]) for m in messages) + (est_tokens(system) if system else 0) + 30


def _learn_limit(detail: str) -> bool:
    """Reads 'Limit 8000, Requested 8555' style errors so the app adapts to the real limit."""
    global _limit_override
    m = re.search(r"Limit (\d+)", detail)
    if m and "per minute" in detail:
        _limit_override = int(m.group(1))
        return True
    return False


# ---------- token budget / pacing ----------
def _reserve(prompt_tokens: int, max_tokens: int) -> int:
    """Clamp max_tokens to fit the TPM limit, then wait until the 60s window has room."""
    limit = tpm_limit()
    if not limit:
        return max_tokens
    room = limit - prompt_tokens - 150
    if room < 400:
        raise TooBig(
            f"This request is about {prompt_tokens} tokens, too big for your {limit} tokens-per-minute limit. "
            "Use a shorter request, raise TPM_LIMIT if your plan allows it, or use a provider with a higher limit."
        )
    max_tokens = min(max_tokens, room)
    need = prompt_tokens + max_tokens
    while True:
        with _lock:
            now = time.time()
            while _window and now - _window[0][0] >= 60:
                _window.popleft()
            used = sum(t for _, t in _window)
            if used + need <= limit or not _window:
                return max_tokens
            wait = 60 - (now - _window[0][0]) + 0.5
        print(f"[token limit] waiting {wait:.0f}s for the per-minute budget to refill...", flush=True)
        time.sleep(min(max(wait, 1), 60))


def _record(tokens: int) -> None:
    with _lock:
        _window.append((time.time(), int(tokens * 1.15)))


# ---------- model fallback ----------
def _available_models(key: str) -> list[str]:
    r = requests.get(f"{base_url()}/models", headers={"Authorization": f"Bearer {key}"}, timeout=30)
    r.raise_for_status()
    return [m["id"] for m in r.json().get("data", [])]


def _switch_to_available_model(key: str, missing: str) -> str:
    """The configured model is gone: pick the first usable fallback, or explain what is available."""
    global _active_model
    available = _available_models(key)
    for candidate in FALLBACK_MODELS:
        if candidate in available and candidate != missing:
            _active_model = candidate
            return candidate
    chat_models = [m for m in available if not any(x in m for x in ("whisper", "guard", "orpheus"))]
    raise RuntimeError(
        f"Model '{missing}' is not available to your key. Set LLM_MODEL in .env to one of: " + ", ".join(chat_models)
    )


# ---------- chat ----------
def _stream_reply(resp) -> tuple[str, str | None]:
    """Reads a streamed (SSE) chat completion and returns (text, finish_reason)."""
    resp.encoding = "utf-8"
    parts: list[str] = []
    reason = None
    for line in resp.iter_lines(decode_unicode=True):
        if not line or not line.startswith("data:"):
            continue
        data = line[5:].strip()
        if data == "[DONE]":
            break
        obj = json.loads(data)
        if "error" in obj:
            raise RuntimeError(f"LLM API error: {obj['error'].get('message', obj['error'])}")
        for choice in obj.get("choices", []):
            piece = (choice.get("delta") or {}).get("content")
            if piece:
                parts.append(piece)
            if choice.get("finish_reason"):
                reason = choice["finish_reason"]
    return "".join(parts), reason


def chat(messages: list[dict], max_tokens: int = 4096, system: str | None = None) -> tuple[str, str | None]:
    """One chat call. Returns (text, finish_reason); finish_reason == 'length' means the reply was cut off.

    Streams the reply, paces itself under the TPM limit, and retries on rate limits and network drops.
    """
    key = api_key()
    if not key:
        raise RuntimeError("GROQ_API_KEY is not set. Add it to your .env file and restart the server.")
    switched = False
    net_failures = rate_limits = adapts = 0
    pt = _prompt_tokens(messages, system)
    while True:
        budget = _reserve(pt, max_tokens)
        payload = {
            "model": model(),
            "max_completion_tokens": budget,
            "stream": True,
            "messages": ([{"role": "system", "content": system}] if system else []) + messages,
        }
        if model().startswith("openai/gpt-oss"):
            payload["reasoning_effort"] = "low"  # keep the token budget for the actual answer
        try:
            resp = requests.post(
                f"{base_url()}/chat/completions",
                headers={"Authorization": f"Bearer {key}"},
                json=payload,
                timeout=(15, 120),  # connect timeout, then max silence between chunks
                stream=True,
            )
            if not resp.ok:
                try:
                    detail = resp.json()["error"]["message"]
                except Exception:
                    detail = resp.text[:300]
                if resp.status_code in (413, 429) and adapts < 3 and _learn_limit(detail):
                    adapts += 1  # we now know the real limit: recompute the budget and retry
                    continue
                if resp.status_code == 429 and rate_limits < 4:
                    rate_limits += 1
                    wait = float(resp.headers.get("retry-after", 0) or 0) or 8 * rate_limits
                    print(f"[rate limit] waiting {wait:.0f}s...", flush=True)
                    time.sleep(min(wait, 60))
                    continue
                if resp.status_code == 404 and not switched:  # model retired or not accessible
                    switched = True
                    _switch_to_available_model(key, model())
                    continue
                if resp.status_code == 401:
                    raise RuntimeError(
                        f"The API rejected your key {key_hint()} (401). Create a new key at console.groq.com/keys, "
                        "put it in .env as GROQ_API_KEY=..., and restart the server."
                    )
                raise RuntimeError(f"LLM API error {resp.status_code}: {detail}")
            text, reason = _stream_reply(resp)
        except NETWORK_ERRORS as err:
            net_failures += 1
            if net_failures > 4:
                raise RuntimeError(
                    "Could not keep a stable connection to the LLM API after 5 tries "
                    f"({type(err).__name__}). Check your internet, VPN, firewall or antivirus, then try again."
                ) from err
            time.sleep(min(2 ** net_failures, 20))
            continue
        if not text.strip():
            raise RuntimeError("The model returned an empty reply. Try raising BUILD_MAX_TOKENS.")
        _record(pt + est_tokens(text))
        return text, reason


def ask(system: str, user: str, max_tokens: int = 4096) -> str:
    return chat([{"role": "user", "content": user}], max_tokens, system)[0].strip()


def ask_long(system: str, user: str, max_tokens: int = 4096, max_continuations: int = 3) -> str:
    """Like ask(), but if the reply is cut off by the token limit, asks the model to continue."""
    messages = [{"role": "user", "content": user}]
    full, reason = chat(messages, max_tokens, system)
    for _ in range(max_continuations):
        if reason != "length":
            break
        messages = [
            {"role": "user", "content": user},
            {"role": "assistant", "content": full},
            {"role": "user", "content": "Your reply was cut off. Continue exactly where it stopped. "
                                        "Do not repeat anything and do not restart the file."},
        ]
        limit = tpm_limit()
        if limit and limit - _prompt_tokens(messages, system) < 1200:
            break  # no room to continue under the token limit; the caller will see the cut-off and retry
        more, reason = chat(messages, max_tokens, system)
        full += more
    return full.strip()


# ---------- JSON helpers ----------
def parse_json(text: str) -> dict:
    text = re.sub(r"^```(?:json)?\s*|\s*```$", "", text.strip(), flags=re.M)
    start, end = text.find("{"), text.rfind("}")
    if start == -1 or end <= start:
        raise ValueError("No JSON object found in model output")
    return json.loads(text[start : end + 1])


def ask_json(system: str, user: str, max_tokens: int = 1500) -> dict:
    """Ask for JSON and retry once if the reply can't be parsed."""
    last_err = None
    for _ in range(2):
        try:
            return parse_json(ask(system, user, max_tokens))
        except (ValueError, json.JSONDecodeError) as err:
            last_err = err
            user += "\n\nReturn ONLY a valid JSON object, with no commentary."
    raise ValueError(f"Model did not return valid JSON: {last_err}")
