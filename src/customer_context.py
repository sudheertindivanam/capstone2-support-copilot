"""Look up a customer's account facts, masking personal data by viewer role (rules from DOC-006)."""
from datetime import date
import csv

from psycopg.rows import dict_row

from db import PROJECT_ROOT, get_connection

GOLDEN = PROJECT_ROOT / "docs/course_brief/Capstone2_Customer_Knowledge_Support_Dataset_v2/developer_aid/golden_questions_responses.csv"
PII_FIELDS = ("customer_name", "email_address")

# What each viewer role may see (DOC-006 sections 1 and 2.1).
ROLES = {
    "agent": {"customer_name": "full", "email_address": "masked"},          # authorized support agent
    "restricted": {"customer_name": "masked", "email_address": "masked"},   # restricted or demo viewer
}

QUERY = """
    SELECT a.account_id, a.customer_id, c.customer_name, c.email_address, c.customer_segment, c.region,
           c.vip_flag, p.product_name || ' ' || p.plan_tier AS product, a.account_status, a.start_date,
           a.renewal_date, a.licensed_seats, a.auto_renew_flag, a.monthly_price, e.support_sla,
           e.refund_policy_type, e.admin_support_flag, e.support_region
    FROM accounts a
    JOIN customers c ON c.customer_id = a.customer_id
    JOIN products p ON p.product_sku = a.product_sku
    LEFT JOIN entitlements e ON e.account_id = a.account_id
    WHERE a.account_id = %s"""


def mask_name(name):
    """'Aria Garcia' -> 'A*** G*****'"""
    return " ".join(part[0] + "*" * (len(part) - 1) for part in name.split())


def mask_email(email):
    """'aria_garcia1@example.com' -> 'a***@example.com'"""
    local, _, domain = email.partition("@")
    return f"{local[:1]}***@{domain}"


def get_customer_context(account_id, customer_id=None, role="agent"):
    """Account facts for the copilot, plus name/email masked according to the viewer's role."""
    with get_connection() as conn, conn.cursor(row_factory=dict_row) as cur:
        cur.execute(QUERY, (account_id,))
        row = cur.fetchone()
    if row is None:
        return {"found": False, "account_id": account_id, "role": role}

    match = customer_id is None or customer_id == row["customer_id"]
    rules = ROLES[role] if match else ROLES["restricted"]   # no customer/account match -> mask everything
    display = {}
    for field in PII_FIELDS:
        value = row[field]
        if rules[field] == "masked":
            value = mask_name(value) if field == "customer_name" else mask_email(value)
        display[field] = value

    facts = {k: str(v) for k, v in row.items() if k not in PII_FIELDS}
    facts["days_since_start"] = str((date.today() - row["start_date"]).days)
    facts["days_until_renewal"] = str((row["renewal_date"] - date.today()).days)

    return {
        "found": True,
        "role": role,
        "customer_account_match": match,
        "facts": facts,
        "display": display,
        "audit": {
            "viewer_role": role,
            "customer_account_match": match,
            "pii_shown": [f for f in PII_FIELDS if rules[f] == "full"],
            "pii_masked": [f for f in PII_FIELDS if rules[f] == "masked"],
        },
    }


def facts_for_prompt(context):
    """What the LLM is allowed to see: account facts only, never name or email (DOC-006 5.1)."""
    if not context["found"]:
        return f"No account found for {context['account_id']}."
    return "; ".join(f"{k}={v}" for k, v in context["facts"].items())


if __name__ == "__main__":
    with open(GOLDEN, encoding="utf-8") as f:
        cases = [c for c in csv.DictReader(f) if c["account_id"]]

    failures = 0
    for case in cases:
        context = get_customer_context(case["account_id"], case["customer_id"])
        print(f"\n{case['case_id']}  account {case['account_id']}  customer/account match: {context['customer_account_match']}")
        for role in ROLES:
            shown = get_customer_context(case["account_id"], case["customer_id"], role)["display"]
            print(f"  {role:<10} sees: {shown['customer_name']}, {shown['email_address']}")
        for pair in case["expected_structured_context"].split(";"):
            key, _, expected = pair.strip().partition("=")
            actual = context["facts"].get(key)
            failures += actual != expected
            print(f"  {'PASS' if actual == expected else 'FAIL'}  {key}: expected {expected}, got {actual}")

    print("\nALL CHECKS PASSED" if failures == 0 else f"\n{failures} CHECK(S) FAILED")

    mismatch = get_customer_context("A00001", "C0002", "agent")
    print(f"\nWrong customer for A00001 -> match {mismatch['customer_account_match']}, agent sees: {mismatch['display']['customer_name']}")
    print(f"\nWhat the LLM receives for G01:\n  {facts_for_prompt(get_customer_context('A00001', 'C0001'))}")
