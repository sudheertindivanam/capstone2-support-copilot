"""The support copilot screen.  Run:  streamlit run src/app.py"""
import csv
import json

import streamlit as st

from answer import answer_question
from customer_context import GOLDEN, ROLES
from db import get_connection
from interaction_log import LOG_FILE

NO_ACCOUNT = "(no account)"
DECISION_STYLE = {
    "RESPOND": (st.success, "Safe to answer"),
    "CLARIFY": (st.info, "Ask the customer for more information"),
    "HUMAN_REVIEW": (st.warning, "A person must approve before any action"),
    "ESCALATE": (st.error, "Send to a specialist"),
    "NO_EVIDENCE": (st.info, "No approved policy covers this"),
}


@st.cache_data
def load_accounts():
    """account_id -> customer_id that owns it."""
    with get_connection() as conn:
        return dict(conn.execute("SELECT account_id, customer_id FROM accounts ORDER BY account_id").fetchall())


@st.cache_data
def load_examples():
    with open(GOLDEN, encoding="utf-8") as f:
        return {f"{c['case_id']}: {c['user_question']}": c for c in csv.DictReader(f)}


def plain(text):
    """Stop '$250 ... $1,000' being drawn as a maths formula."""
    return text.replace("$", "\\$")


def use_example():
    """Copy the chosen test question (and its account) into the input boxes."""
    case = load_examples().get(st.session_state.example)
    if case:
        st.session_state.question = case["user_question"]
        st.session_state.account = case["account_id"] or NO_ACCOUNT
        st.session_state.customer = case["customer_id"]


def use_owner():
    """When the account changes, fill in the customer who owns it."""
    st.session_state.customer = load_accounts().get(st.session_state.account, "")


def show_result(result):
    box, meaning = DECISION_STYLE[result["decision"]]
    box(f"**{result['decision']}** - {meaning}")
    for override in result["overrides"]:
        st.markdown(plain(f"**Policy rule applied:** the LLM said {result['llm_decision']}; code raised it to {override}"))
    if result["injection_in_question"]:
        st.warning("The question contains instruction-like text. It was treated as data only.")
    if result["removed_chunks"]:
        st.warning(f"Suspicious policy text was removed: {', '.join(result['removed_chunks'])}")

    if result["withheld"]:
        st.error("This customer ID does not match the account. Account details are withheld until identity is verified.")
    if result["historical"]:
        st.info("You asked about an old policy. Archived text is shown for history only and is not used for current decisions.")

    st.subheader("Suggested answer")
    st.markdown(plain(result["answer"]))
    with st.expander("Why this decision (model's reason)"):
        st.markdown(plain(result["reason"]))

    st.subheader("Policy evidence")
    if result["invalid_citations"]:
        st.error(f"The model cited sources it was not given: {result['invalid_citations']}")
    for chunk in result["evidence"]:
        cited = any(c.startswith(chunk["chunk_id"] + " ") for c in result["citations"])
        label = f"{'CITED - ' if cited else ''}{chunk['document_id']} section {chunk['section']} - {chunk['title']} v{chunk['version']} ({chunk['status']})"
        with st.expander(label):
            st.text(chunk["text"])

    if result["display"]:
        st.subheader("Customer (masked for your role)")
        left, right = st.columns(2)
        left.markdown(f"**Name:** {plain(result['display']['customer_name']).replace('*', chr(92) + '*')}")
        right.markdown(f"**Email:** {result['display']['email_address'].replace('*', chr(92) + '*')}")
        with st.expander("Account facts sent to the model (no name or email)"):
            st.table(result["facts"])

    st.subheader("Cost and trace")
    usage = result["usage"]
    one, two, three, four = st.columns(4)
    one.metric("Prompt tokens", usage["prompt_tokens"])
    two.metric("Output tokens", usage["output_tokens"])
    three.metric("LLM seconds", usage["seconds"])
    four.metric("Tokens saved by cache", usage.get("tokens_saved", 0))
    st.caption(f"Request ID: {result['request_id']}")


def show_log():
    if not LOG_FILE.exists():
        st.info("No questions logged yet.")
        return
    entries = [json.loads(line) for line in LOG_FILE.read_text(encoding="utf-8").splitlines()]
    used = sum(e["usage"]["prompt_tokens"] + e["usage"]["output_tokens"] for e in entries)
    saved = sum(e["usage"].get("tokens_saved", 0) for e in entries)
    one, two, three = st.columns(3)
    one.metric("Questions", len(entries))
    two.metric("Tokens used", used)
    three.metric("Tokens saved by cache", saved)
    st.dataframe([{"time": e["time"], "account": e["account_id"], "question": e["question"],
                   "decision": e["decision"], "cache": e["cache_hit"], "request_id": e["request_id"]}
                  for e in reversed(entries[-50:])], hide_index=True)


st.set_page_config(page_title="Support Copilot", layout="wide")
st.title("Northstar Support Copilot")

accounts = load_accounts()
st.session_state.setdefault("account", NO_ACCOUNT)

with st.sidebar:
    st.header("Who is asking")
    role = st.selectbox("Your role", list(ROLES))
    account = st.selectbox("Account", [NO_ACCOUNT, *accounts], key="account", on_change=use_owner)
    customer = st.text_input("Customer ID", key="customer")
    use_cache = st.toggle("Use answer cache", value=True)

copilot_tab, log_tab = st.tabs(["Copilot", "Activity log"])

with copilot_tab:
    st.selectbox("Try a test question", ["", *load_examples()], key="example", on_change=use_example)
    question = st.text_area("Customer question", key="question")
    account_id = None if account == NO_ACCOUNT else account
    inputs = (question.strip(), account_id, customer.strip() if account_id else None, role)

    if st.button("Get answer", type="primary", disabled=not inputs[0]):
        with st.spinner("Searching policies and asking the model..."):
            try:
                st.session_state.result = answer_question(*inputs, use_cache=use_cache)
                st.session_state.inputs = inputs
            except Exception as error:
                st.session_state.pop("result", None)
                st.error(f"Could not get an answer. Check that Docker and Ollama are running. Details: {error}")

    # Only show an answer that belongs to what is on screen now (e.g. not after switching role).
    if "result" in st.session_state and st.session_state.inputs == inputs:
        show_result(st.session_state.result)

with log_tab:
    show_log()
