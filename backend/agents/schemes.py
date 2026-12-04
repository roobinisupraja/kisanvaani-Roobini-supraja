"""Current scheme citations and scoped application lookups."""

from dataclasses import replace

from backend.agents.common import Context, documents, grounded, records
from backend.orchestrator.intent_classifier import has, normalize


def run(ctx: Context, intent: str):
    text = normalize(ctx.ask.text)
    scheme_id = "SCH-DRIP" if has(text, ("drip", "ठिबक", "ड्रिप", "డ్రిప్")) else None
    if intent == "scheme_application":
        filters = {"scheme_id": scheme_id} if scheme_id else {}
        rows, owner = ctx.query.private_rows(ctx.actor, ctx.ask.farmer_id, "subsidy_applications",
            ("application_id", "scheme_id", "applied_on", "area_acres", "status", "subsidy_rs", "paid_on", "note"),
            **filters)
        return grounded("schemes", records("subsidy_applications", rows, key="application_id", owner=owner))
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
    return grounded("schemes", matches, "scheme_review", "caveat")
