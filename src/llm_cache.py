"""Answer cache: if the LLM has already seen exactly this input, reuse its reply."""
import hashlib
import json

from db import PROJECT_ROOT

CACHE_FILE = PROJECT_ROOT / "data/cache/llm_cache.json"


def cache_key(model, system_prompt, user_prompt):
    """A fingerprint of everything the LLM receives.

    The user prompt holds the date, question, account facts and policy text, so if any of
    them changes the fingerprint changes and the old answer is not reused.
    """
    return hashlib.sha256("\n".join([model, system_prompt, user_prompt]).encode()).hexdigest()


def _load():
    return json.loads(CACHE_FILE.read_text(encoding="utf-8")) if CACHE_FILE.exists() else {}


def get(key):
    return _load().get(key)


def put(key, entry):
    entries = _load()
    entries[key] = entry
    CACHE_FILE.parent.mkdir(parents=True, exist_ok=True)
    CACHE_FILE.write_text(json.dumps(entries, indent=1), encoding="utf-8")
