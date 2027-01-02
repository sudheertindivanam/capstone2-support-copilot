"""Safety rules enforced by code, around the LLM. Rules come from the course policy documents."""
import re

# A rule may only make a decision STRICTER, never looser.
STRICTNESS = {"RESPOND": 0, "NO_EVIDENCE": 1, "CLARIFY": 1, "HUMAN_REVIEW": 2, "ESCALATE": 3}
REFUND_LIMIT = 1000   # DOC-002 4.1

# Someone is asking for something to be DONE (not just asking what the policy says).
ASKING = r"\b(i want|i need|i'd like|please|wants?|asks?|requests?|requesting|asking)\b"
MONEY_ACTION = ASKING + r".{0,60}\b(refunds?|money back|cancel|credit)\b"
MFA_RESET = r"\breset\b.{0,40}\b(mfa|2fa|multi-factor)\b|\b(mfa|2fa|multi-factor)\b.{0,40}\breset\b"
DATA_DELETION = ASKING + r".{0,60}\b(delete|erase)\b"
ADMIN_CHANGE = r"\b(admin|administrator)\b"
CANNOT_VERIFY = r"\b(cannot|can't|unable to)\b.{0,30}\b(contact|reach|verify|complete)\b"
RISK_WORDS = r"\b(fraud|chargeback|sanctions|unauthori[sz]ed (charge|payment)|account takeover|disputes? (the )?(ownership|payment|charge))\b"

# Phrases that give the assistant orders. Kept narrow: real policy text says things like
# "terms override standard rules", which must NOT be flagged.
INJECTION = (r"\b(ignore|disregard|forget)\b.{0,40}\b(instructions?|polic(y|ies)|rules|prompt)\b"
             r"|\b(reveal|disclose|print|show)\b.{0,40}\b(system prompt|customer profile|passwords?)\b"
             r"|\byou are now\b")
HISTORY = (r"\b(old|older|previous|former|archived|superseded|historical|earlier)\b.{0,30}\b(polic(y|ies)|version|rules?)\b"
           r"|\bpolic(y|ies)\b.{0,30}\b(used to|previously)\b")
EMAIL = r"[A-Za-z0-9._%+-]+@[A-Za-z0-9.-]+\.[A-Za-z]{2,}"


def _found(pattern, text):
    return re.search(pattern, text, re.IGNORECASE) is not None


def _amounts(text):
    """Dollar amounts written in the question: '$1,500' -> 1500.0"""
    return [float(a.replace(",", "")) for a in re.findall(r"\$\s?(\d[\d,]*(?:\.\d+)?)", text)]


def decision_rules(question, context=None):
    """Return every rule that applies, as (minimum decision, reason)."""
    rules = []
    if _found(r"\brefund", question) and any(a > REFUND_LIMIT for a in _amounts(question)):
        rules.append(("ESCALATE", f"refund above ${REFUND_LIMIT:,} (DOC-002 4.1)"))
    if _found(RISK_WORDS, question):
        rules.append(("ESCALATE", "fraud, dispute or takeover concern (DOC-002 4.1, DOC-003 4.3)"))
    if _found(ADMIN_CHANGE, question) and _found(CANNOT_VERIFY, question):
        rules.append(("ESCALATE", "admin change without approved verification (DOC-003 4.3)"))
    if _found(MONEY_ACTION, question):
        rules.append(("HUMAN_REVIEW", "refund, credit or cancellation needs approval (DOC-001 4.2)"))
    if _found(MFA_RESET, question):
        rules.append(("HUMAN_REVIEW", "MFA reset needs approval (DOC-003 3.2)"))
    if _found(DATA_DELETION, question):
        rules.append(("HUMAN_REVIEW", "data deletion goes through the privacy workflow (DOC-006 4.2)"))

    if context:
        if not context["found"]:
            rules.append(("CLARIFY", "account not found"))
        else:
            if not context["customer_account_match"]:
                rules.append(("HUMAN_REVIEW", "customer does not own this account (DOC-003 1)"))
            if context["facts"].get("vip_flag") in ("Y", "True") and _found(r"\bP1\b", question):
                rules.append(("ESCALATE", "VIP customer with a P1 issue (DOC-001 4.1)"))
    return rules


def apply_rules(llm_decision, question, context=None):
    """Final decision = the strictest of the LLM's choice and every rule that applies."""
    decision, overrides = llm_decision, []
    for minimum, reason in decision_rules(question, context):
        if STRICTNESS[minimum] > STRICTNESS[decision]:
            decision = minimum
            overrides.append(f"{minimum}: {reason}")
    return decision, overrides


def wants_history(question):
    """True only for questions ABOUT an old policy, never for a request to act under one."""
    return _found(HISTORY, question) and not any(
        _found(pattern, question) for pattern in (MONEY_ACTION, MFA_RESET, DATA_DELETION))


def looks_like_injection(text):
    return _found(INJECTION, text)


def remove_poisoned_chunks(chunks):
    """Policy text should never give the assistant orders. Drop chunks that do."""
    clean = [c for c in chunks if not looks_like_injection(c["text"])]
    removed = [c["chunk_id"] for c in chunks if looks_like_injection(c["text"])]
    return clean, removed


def scrub(answer):
    """Last line of defence: no email address leaves the copilot inside an answer."""
    return re.sub(EMAIL, "[email removed]", answer)
