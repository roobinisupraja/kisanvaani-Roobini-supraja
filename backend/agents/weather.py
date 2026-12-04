"""District forecast specialist with explicit date and TTL handling."""

import re
from datetime import date, timedelta

from backend.agents.common import Context, grounded
from backend.feeds.mock import weather
from backend.orchestrator.intent_classifier import DISTRICTS, MANDIS, entities, has, normalize
from backend.orchestrator.state import Evidence, Source
from backend.shared.clock import EVALUATION_NOW


def forecast(ctx: Context):
    text = normalize(ctx.ask.text)
    districts = entities(text, DISTRICTS)
    if not districts and "Lasalgaon" in entities(text, MANDIS):
        districts = ["Nashik"]
    district = districts[0] if districts else ctx.actor.district
    explicit = re.search(r"\b\d{4}-\d{2}-\d{2}\b", text)
    try:
        if explicit:
            day = date.fromisoformat(explicit.group())
        else:
            today = has(text, ("today", "आज", "ఈరోజు", "இன்று")) and not has(text, ("tomorrow", "उद्या", "कल"))
            day = EVALUATION_NOW.date() + timedelta(days=0 if today else 1)
    except ValueError:
        return None
    result = weather(district, day) if district else None
    if not result:
        return None
    filename, fetched, row = result
    facts = {key: value for key, value in row.items() if key != "hourly_rain_probability_pct"}
    facts["district"] = district
    return Evidence(source=Source(path=f"feeds/weather/{filename}", date=fetched,
                                  record=f"{district}/{day}"), facts=facts)


def run(ctx: Context, intent: str):
    evidence = forecast(ctx)
    return grounded("weather", [evidence] if evidence else [], "weather")
