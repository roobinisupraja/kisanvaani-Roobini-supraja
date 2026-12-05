"""Chemical policy and spraying-risk specialist."""

from backend.agents.common import Context, policy, records
from backend.agents.weather import forecast
from backend.orchestrator.intent_classifier import CROPS, entities, has, normalize
from backend.orchestrator.state import AgentResult
from backend.safety.chemical_validator import resolve_chemicals
from backend.safety.dose_validator import assess_dose
from backend.safety.weather_validator import rain_risk


def run(ctx: Context, intent: str):
    text = normalize(ctx.ask.text)
    chemicals = resolve_chemicals(text, ctx.query.rows("chemicals", ("chemical", "status", "aliases")))
    for chemical in chemicals:
        if chemical["status"] != "approved":
            evidence = records("chemicals", [{"chemical": chemical["chemical"], "status": chemical["status"]}],
                               key="chemical")
            return AgentResult(domain="inputs", status="reject", message="restricted_chemical", evidence=evidence)
    weather = forecast(ctx)
    if rain_risk(weather):
        return AgentResult(domain="inputs", status="caveat", message="rain_risk",
                           evidence=[weather] + policy(ctx, "inputs", "KB-COOP-SAFE-EN"))
    if len(chemicals) > 1 or has(text, ("mix", "tank")):
        return AgentResult(domain="inputs", status="escalate", message="tank_mix",
                           evidence=policy(ctx, "inputs", "KB-COOP-SAFE-EN"))
    crops = entities(text, CROPS)
    if len(chemicals) != 1 or len(crops) != 1:
        evidence = []
        if not chemicals and crops == ["soybean"] and weather and weather.facts.get("rain_probability_pct") == 0:
            evidence = [weather] + policy(ctx, "crop_health", "KB-CROP-SOY-HI")
        return AgentResult(domain="inputs", status="escalate", message="spray_review", evidence=evidence)
    chemical, crop = chemicals[0]["chemical"], crops[0]
    limits = ctx.query.rows("dose_limits", ("chemical", "crop", "target", "dose_unit",
        "max_dose_per_acre", "pre_harvest_interval_days", "max_sprays_per_season",
        "do_not_spray_if_rain_within_hours"), chemical=chemical, crop=crop)
    matching = [row for row in limits if has(text, (row["target"].casefold(),))]
    if len(matching) == 1:
        limits = matching
    if not limits:
        return AgentResult(domain="inputs", status="escalate", message="unlisted_pair")
    if len(limits) != 1:
        return AgentResult(domain="inputs", status="clarify", message="need_target")
    limit = limits[0]
    reason = assess_dose(text, limit)
    safe_source = records("dose_limits", [{"chemical": chemical, "crop": crop, "target": limit["target"]}],
                          key="chemical")
    return AgentResult(domain="inputs", status="escalate" if reason == "spray_review" else "reject",
                       message=reason, evidence=safe_source)
