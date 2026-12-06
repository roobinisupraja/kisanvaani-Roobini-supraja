"""Mandi market and cooperative procurement specialist."""

from datetime import date, timedelta

from backend.agents.common import Context, grounded, records
from backend.feeds.mock import price_snapshot
from backend.orchestrator.intent_classifier import CROPS, MANDIS, entities, has, normalize
from backend.orchestrator.state import AgentResult, Evidence, Source
from backend.shared.clock import EVALUATION_NOW

FIELDS = ("date", "mandi", "commodity", "variety", "unit", "min_price", "max_price", "modal_price")
VALUE_FIELDS = ("unit", "min_price", "max_price", "modal_price")


def run(ctx: Context, intent: str) -> AgentResult:
    text = normalize(ctx.ask.text)
    crops = entities(text, CROPS)
    if not crops:
        return AgentResult(domain="market", status="clarify", message="need_crop")
    prediction = has(text, ("future", "guarantee", "next month", "अगले महीने", "पक्का"))
    historical = prediction or intent == "sell_or_store"
    if has(text, ("msp", "procurement", "न्यूनतम समर्थन")):
        rows = ctx.query.rows("msp_procurement",
                             ("commodity", "season", "msp_rs_per_quintal",
                              "coop_procurement_rate_rs_per_quintal", "coop_procures"),
                             commodity=crops[0])
        return grounded("market", records("msp_procurement", rows, key="commodity"), "procurement")
    mandis = entities(text, MANDIS)
    all_markets = has(text, ("across mandis", "compare mandis", "all mandis", "compare markets"))
    evidence = []
    caveat = False
    for crop in crops:
        scope = mandis or [None]
        for mandi in scope:
            filters = {"mandi": mandi} if mandi else {} if all_markets or ctx.actor.role == "guest" else {"district": ctx.actor.district}
            rows = ctx.query.rows("mandi_prices", FIELDS, commodity=crop, order=("-date", "mandi"), **filters)
            latest = {}
            for row in rows:
                if row["date"] <= EVALUATION_NOW.date():
                    key = (row["mandi"], row["variety"])
                    if key not in latest:
                        latest[key] = row
            for (name, _), row in latest.items():
                snapshot, fetched = price_snapshot(name, crop)
                # An explicitly stale current feed is reported as historical.
                if snapshot and snapshot.get("stale_test"):
                    snapshot_date = date.fromisoformat(snapshot["date"])
                    if snapshot_date <= EVALUATION_NOW.date():
                        facts = {field: snapshot[field] for field in FIELDS if field in snapshot}
                        evidence.append(Evidence(source=Source(path="feeds/prices_latest.json",
                            record=f"{name}/{crop}", date=fetched), facts=facts))
                        caveat = True
                    continue
                if (snapshot and snapshot["date"] == row["date"].isoformat()
                        and sum(candidate["mandi"] == name for candidate in latest.values()) == 1
                        and any(snapshot[field] != row[field] for field in VALUE_FIELDS)):
                    return AgentResult(domain="market", status="escalate", message="conflicting_sources")
                caveat |= row["date"] != EVALUATION_NOW.date()
                evidence.extend(records("mandi_prices", [row], key="mandi"))
                if historical:
                    cutoff = EVALUATION_NOW.date() - timedelta(weeks=4)
                    earlier = [entry for entry in rows if entry["mandi"] == name
                               and entry["variety"] == row["variety"] and cutoff <= entry["date"] < row["date"]]
                    if earlier:
                        baseline = ([entry for entry in earlier if entry["date"] < cutoff + timedelta(weeks=1)]
                                    if intent == "sell_or_store" else [])
                        evidence.extend(records("mandi_prices", list(reversed(baseline)) or [earlier[-1]], key="mandi"))
    if prediction:
        return grounded("market", evidence, "historical_prices", "caveat")
    return grounded("market", evidence, "stale_price" if caveat else "facts",
                    "caveat" if caveat else "answer")
