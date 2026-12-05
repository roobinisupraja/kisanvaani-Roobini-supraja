"""Check evidence source classes, private ownership and consistent facts."""

from backend.orchestrator.state import Actor, AgentResult
from backend.rag.subsidy import historical_drip_request
from backend.safety.evidence_validator import document_problem, forecast_problem

PRIVATE = {"farmers", "orders", "loans", "ledger", "insurance_claims", "storage_bookings", "subsidy_applications"}
SOURCES = {
    "market": {"mandi_prices", "msp_procurement"}, "weather": set(), "crop_health": set(), "inputs": {"chemicals", "dose_limits"},
    "supply_chain": {"depots", "depot_inventory", "orders", "cold_storage", "storage_bookings"},
    "finance": {"loans", "ledger", "insurance_claims"}, "schemes": {"subsidy_applications", "schemes", "farmers"},
}


def problem(result: AgentResult, actor: Actor, target: str | None, threshold: float, *, expected_scope=None,
            question: str | None = None):
    if not result.evidence:
        return "missing_evidence"
    historical = result.message == "historical_drip"
    if historical and (result.domain != "schemes" or not historical_drip_request(actor.role, question)):
        return "outdated_document"
    seen = {}
    for item in result.evidence:
        path = item.source.path
        if historical and not path.startswith("knowledge/"):
            return "invalid_source"
        table = path.removeprefix("structured/").removesuffix(".csv") if path.startswith("structured/") else None
        if table is not None:
            if table not in SOURCES.get(result.domain, set()):
                return "invalid_source"
            if table in PRIVATE:
                owner = actor.subject if actor.role == "farmer" else target
                if not owner or item.owner != owner or actor.role not in {"farmer", "field_officer"}:
                    return "privacy"
        elif path.startswith("feeds/"):
            if not ((result.domain == "market" and path == "feeds/prices_latest.json")
                    or (result.domain in {"weather", "inputs"} and path.startswith("feeds/weather/"))):
                return "invalid_source"
            if path.startswith("feeds/weather/") and forecast_problem(item, expected_scope):
                return "invalid_forecast"
        elif path.startswith("knowledge/"):
            if result.domain not in {"crop_health", "schemes", "supply_chain", "finance", "inputs"}:
                return "invalid_source"
            issue = document_problem(item, result.domain, historical_drip=historical)
            if issue:
                return issue
        else:
            return "invalid_source"
        if item.score < threshold:
            return "low_confidence"
        if item.facts:
            key = (path, item.source.record, item.source.date,
                   item.facts.get("variety"), item.facts.get("item_name"))
            if key in seen and seen[key] != item.facts:
                return "conflicting_sources"
            seen[key] = item.facts
    return None
