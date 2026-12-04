"""Private finance records with explicit owner scope."""

from backend.agents.common import Context, grounded, policy, records
from backend.orchestrator.intent_classifier import INSURANCE, has, normalize
from backend.orchestrator.state import AgentResult

FINANCIAL_ADVICE = ("invest", "borrow", "waive", "should i take", "साहूकार", "कर्ज़ ले", "कर्ज ले")


def run(ctx: Context, intent: str):
    text = normalize(ctx.ask.text)
    if has(text, FINANCIAL_ADVICE):
        return AgentResult(domain="finance", status="reject", message="financial_advice",
                           evidence=policy(ctx, "finance", "KB-FIN-KCC-EN"))
    filters = {}
    if intent == "order_payment":
        if ctx.order_reference is None:
            return AgentResult(domain="finance", status="escalate", message="missing_order_reference")
        filters["reference"] = ctx.order_reference
    if has(text, INSURANCE):
        table, key = "insurance_claims", "claim_id"
        fields = ("claim_id", "crop", "season", "status", "sum_insured_rs", "approved_amount_rs",
                  "paid_on", "rejection_reason")
        order = ("-loss_reported_on", "-claim_id")
    elif intent == "order_payment" or has(text, ("ledger", "account", "payment", "खाते", "पैसे कट")):
        table, key = "ledger", "txn_id"
        fields = ("txn_id", "date", "type", "amount_rs", "reference", "member_account_balance_rs")
        if intent != "order_payment":
            fields += ("description",)
        order = ("-date", "-txn_id")
    else:
        table, key = "loans", "loan_id"
        fields = ("loan_id", "type", "outstanding_rs", "interest_rate_pct", "prompt_repayment_rate_pct",
                  "next_due_date", "next_due_amount_rs", "status", "days_overdue")
        order = ("next_due_date", "loan_id")
    rows, owner = ctx.query.private_rows(ctx.actor, ctx.ask.farmer_id, table, fields, order=order, limit=3, **filters)
    evidence = records(table, rows, key=key, owner=owner)
    if not evidence:
        return grounded("finance", evidence)
    if table == "loans" and has(text, ("interest", "rate", "prompt repayment")):
        evidence = [hit.model_copy(update={"facts": {
            "next_due_date": hit.facts["next_due_date"],
            "interest_rate_pct": hit.facts["interest_rate_pct"],
            "prompt_repayment_rate_pct": hit.facts["prompt_repayment_rate_pct"],
        }}) for hit in evidence]
    if intent != "order_payment":
        evidence += policy(ctx, "finance", {
            "loans": "KB-FIN-KCC-EN", "ledger": "KB-COOP-PAY-EN",
            "insurance_claims": "KB-FIN-INS-EN",
        }[table])
    return grounded("finance", evidence)
