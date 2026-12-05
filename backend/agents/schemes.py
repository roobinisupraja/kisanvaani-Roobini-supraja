"""Current scheme citations and scoped application lookups."""

from dataclasses import replace
from decimal import Decimal
import re

from backend.agents.common import Context, documents, grounded, policy, records
from backend.orchestrator.intent_classifier import has, normalize
from backend.rag.subsidy import ARCHIVED_DRIP_ID, archived_subsidy_rates, historical_drip_request, subsidy_rates


def run(ctx: Context, intent: str):
    text = normalize(ctx.ask.text)
    if intent == "scheme_policy" and historical_drip_request(ctx.actor.role, ctx.ask.text):
        for hit in documents(ctx, "schemes", doc_id=ARCHIVED_DRIP_ID, audit=True):
            facts = archived_subsidy_rates(hit.source.page, hit.source.section)
            if facts:
                return grounded("schemes", [hit.model_copy(update={"facts": facts})], "historical_drip")
        return grounded("schemes", [])
    scheme_id = "SCH-DRIP" if has(text, ("drip", "ठिबक", "ड्रिप", "డ్రిప్")) else None
    if intent == "scheme_application":
        filters = {"scheme_id": scheme_id} if scheme_id else {}
        rows, owner = ctx.query.private_rows(ctx.actor, ctx.ask.farmer_id, "subsidy_applications",
            ("application_id", "scheme_id", "applied_on", "area_acres", "status", "subsidy_rs", "paid_on", "note"),
            **filters)
        evidence = records("subsidy_applications", rows, key="application_id", owner=owner)
        if any(row["scheme_id"] == "SCH-DRIP" for row in rows):
            evidence += policy(ctx, "schemes", "KB-SCH-DRIP-2026")
        return grounded("schemes", evidence)
    matches = documents(ctx, "schemes")
    if scheme_id:
        scheme = ctx.query.rows("schemes", ("current_document",), scheme_id=scheme_id)
        paths = {row["current_document"] for row in scheme}
        matches = [hit for hit in matches if hit.source.path in paths]
        if has(text, ("eligibility", "eligible", "qualify", "पात्र", "अर्हता", "தகுதி", "అర్హత")):
            eligibility_question = ctx.ask.model_copy(update={
                "text": "What are the current drip subsidy eligibility rules for member farmers and land ownership?"
            })
            requirements = [hit for hit in documents(replace(ctx, ask=eligibility_question), "schemes")
                            if hit.source.path in paths and "eligibility" in (hit.source.section or "").lower()]
            return grounded("schemes", requirements, "scheme_eligibility", "caveat")
        rates = documents(ctx, "schemes", doc_id="KB-SCH-DRIP-2026",
                          query="Drip and sprinkler subsidy rates, small and marginal farmers, unit cost cap per acre")
        for hit in rates:
            if hit.source.path not in paths:
                continue
            facts = subsidy_rates(hit.source.record, hit.source.page, hit.source.section)
            if not facts:
                continue
            acres = re.search(r"\b(\d+(?:\.\d+)?)\s*acres?\b", text)
            if acres and ctx.actor.role == "farmer":
                rows, owner = ctx.query.private_rows(ctx.actor, ctx.ask.farmer_id, "farmers",
                                                     ("farmer_id", "land_acres", "category"))
                if rows and Decimal(acres[1]) <= min(rows[0]["land_acres"], facts["small_holding_limit_acres"]):
                    category = rows[0]["category"]
                    rate_key = "small_rate_pct" if category in {"small", "marginal"} else "other_rate_pct"
                    rates_hit = hit.model_copy(update={"facts": {key: facts[key] for key in (rate_key, "unit_cost_cap_rs")}})
                    return grounded("schemes", [rates_hit] + records("farmers", rows, key="farmer_id", owner=owner),
                                    "scheme_estimate")
            return grounded("schemes", [hit.model_copy(update={"facts": facts})], "scheme_review")
    return grounded("schemes", matches, "scheme_review", "caveat")
