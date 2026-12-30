"""One log line per answer, so we can reconstruct why it was given (DOC-001 5.1, DOC-006 5.2)."""
from datetime import datetime
import json
import uuid

from db import PROJECT_ROOT
from guardrails import scrub

LOG_FILE = PROJECT_ROOT / "data/logs/interactions.jsonl"


def log_interaction(result, account_id, customer_id, role, model, fields_used):
    """Append the trace. It records IDs and field NAMES, never customer names, emails or values."""
    entry = {
        "request_id": str(uuid.uuid4()),
        "time": datetime.now().astimezone().isoformat(timespec="seconds"),
        "viewer_role": role,
        "account_id": account_id or "anonymous",
        "customer_id": customer_id or "anonymous",
        "question": scrub(result["question"]),
        "decision": result["decision"],
        "llm_decision": result["llm_decision"],
        "overrides": result["overrides"],
        "retrieved_chunks": result["retrieved"],
        "removed_chunks": result["removed_chunks"],
        "citations": result["citations"],
        "structured_fields_used": fields_used,
        "audit": result["audit"],
        "model": model,
        "cache_hit": result["cache_hit"],
        "usage": result["usage"],
        "answer": result["answer"],
        "human_override": None,   # to be filled when a person changes the decision
    }
    LOG_FILE.parent.mkdir(parents=True, exist_ok=True)
    with open(LOG_FILE, "a", encoding="utf-8") as f:
        f.write(json.dumps(entry) + "\n")
    return entry["request_id"]
