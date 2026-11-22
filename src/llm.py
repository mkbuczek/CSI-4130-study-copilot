import hashlib
import json
import os
import re
import sys
import threading
from pathlib import Path

import yaml
from dotenv import load_dotenv
from openai import OpenAI
from pydantic import BaseModel

load_dotenv() # read api key

FALLBACK_MODEL = "nvidia/nemotron-3-ultra-550b-a55b:free"
CACHE_DIR = Path(".cache/llm")
_client = None

# create the client on first use, so importing this file never needs a key
def _get_client() -> OpenAI:
    global _client
    if _client is None:
        _client = OpenAI(
            base_url="https://openrouter.ai/api/v1",
            api_key=os.getenv("OPENROUTER_API_KEY"),
            max_retries=5, # SDK retries on 429s and server errors
            timeout=120,
        )
    return _client

# look up a model name in config.yaml (generator / validator)
def get_model(role: str = "generator") -> str:
    try:
        with open("config.yaml", encoding="utf-8") as f:
            cfg = yaml.safe_load(f) or {}
    except FileNotFoundError:
        cfg = {}
    return cfg.get("models", {}).get(role, FALLBACK_MODEL)

def _cache_key(prompt, model, temperature, max_tokens, system) -> str:
    reasoning = get_reasoning()
    blob = json.dumps(
        [prompt, model, temperature, max_tokens, system] + ([reasoning] if reasoning else []),
        sort_keys=True,
    )
    return hashlib.sha256(blob.encode("utf-8")).hexdigest()

def _cache_get(key: str):
    path = CACHE_DIR / f"{key}.json"
    if path.exists():
        try:
            return json.loads(path.read_text(encoding="utf-8"))["response"]
        except (OSError, ValueError, KeyError, TypeError):
            # a half-written or damaged file counts as a miss. the fresh reply overwrites it
            print(f"[llm] ignoring unreadable cache file {path.name}", file=sys.stderr)
    return None

def _cache_put(key: str, response: str, model: str, temperature: float) -> None:
    CACHE_DIR.mkdir(parents=True, exist_ok=True)
    record = {"model": model, "temperature": temperature, "response": response}
    path = CACHE_DIR / f"{key}.json"
    # write to a temp file, then swap it in, so a crash can't leave a half-written entry
    tmp = CACHE_DIR / f"{key}.{os.getpid()}.{threading.get_ident()}.tmp"
    tmp.write_text(json.dumps(record, ensure_ascii=False), encoding="utf-8")
    os.replace(tmp, path)

def _call(prompt, model, temperature, max_tokens, system) -> str:
    messages = []
    if system:
        messages.append({"role": "system", "content": system})
    messages.append({"role": "user", "content": prompt})
    kwargs = {}
    reasoning = get_reasoning()
    if reasoning:
        kwargs["extra_body"] = {"reasoning": reasoning}
    response = _get_client().chat.completions.create(
        model=model,
        messages=messages,
        temperature=temperature,
        max_tokens=max_tokens,
        **kwargs,
    )
    return response.choices[0].message.content or ""

# send a prompt, return the text reply.
# identical calls are served from .cache/llm (use_cache=False forces a fresh sample)
def ask(prompt: str, model: str | None = None, temperature: float = 0.7, max_tokens: int = 4000, system: str | None = None, use_cache: bool = True) -> str:
    model = model or get_model("generator")
    key = _cache_key(prompt, model, temperature, max_tokens, system)
    if use_cache:
        hit = _cache_get(key)
        if hit is not None:
            return hit
    text = _call(prompt, model, temperature, max_tokens, system)
    if not text.strip():
        raise RuntimeError(
            "Empty reply. Try a larger max_tokens."
        )
    if use_cache:
        _cache_put(key, text, model, temperature)
    return text

# find the JSON answer in a reply that may start with thinking text, code fences, or chatter. prefers the last object that has a "questions" key.
def extract_json(text: str):
    text = re.sub(r"<think>.*?</think>", "", text, flags=re.DOTALL)
    decoder = json.JSONDecoder()
    found = []
    for m in re.finditer(r"[\{\[]", text):
        try:
            obj, _ = decoder.raw_decode(text[m.start():])
        except ValueError:
            continue
        found.append(obj)
    if not found:
        raise ValueError("no JSON found in reply")
    with_questions = [o for o in found if isinstance(o, dict) and "questions" in o]
    if with_questions:
        return with_questions[-1]
    return max(found, key=lambda o: len(json.dumps(o)))

# ask for JSON and validate against a pydantic model.
# on a bad reply it retries and tells the model what was wrong. only valid replies are cached
def ask_json(prompt: str, schema: type[BaseModel], model: str | None = None, temperature: float = 0.7, max_tokens: int = 4000, system: str | None = None, attempts: int = 3) -> BaseModel:
    model = model or get_model("generator")
    key = _cache_key(prompt, model, temperature, max_tokens, system)

    hit = _cache_get(key)
    if hit is not None:
        try:
            return schema.model_validate(extract_json(hit))
        except ValueError as e:
            print(f"[llm] cached reply failed validation, calling the model again: "
                  f"{str(e)[:300]}", file=sys.stderr)

    current_prompt = prompt
    last_error = None
    for attempt in range(1, attempts + 1):
        raw = _call(current_prompt, model, temperature, max_tokens, system)
        try:
            if not raw.strip():
                raise ValueError("empty reply (likely ran out of tokens while reasoning)")
            obj = schema.model_validate(extract_json(raw))
        except ValueError as e: # covers bad JSON and pydantic validation errors
            last_error = e
            print(f"[llm] attempt {attempt}/{attempts} invalid: {str(e)[:300]}", file=sys.stderr)
            print(f"[llm] reply began: {raw[:150]!r}", file=sys.stderr)
            current_prompt = (
                prompt + "\n\nYour previous reply was invalid: "
                + str(e)[:300] + "\nReply again with only valid JSON."
            )
            continue
        _cache_put(key, raw, model, temperature)
        return obj
    raise RuntimeError(f"No valid JSON after {attempts} attempts. Last error: {last_error}")

# optional OpenRouter reasoning control from config.yaml (reasoning_effort)
def get_reasoning() -> dict | None:
    try:
        with open("config.yaml", encoding="utf-8") as f:
            cfg = yaml.safe_load(f) or {}
    except FileNotFoundError:
        return None
    effort = cfg.get("reasoning_effort")
    return {"effort": effort} if effort else None

if __name__ == "__main__":
    print(ask("What's the capital of France?"))