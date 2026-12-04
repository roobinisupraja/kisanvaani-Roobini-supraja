"""District forecast specialist with explicit date and TTL handling."""

from backend.agents.common import Context, grounded
from backend.feeds.mock import weather
from backend.orchestrator.state import Evidence, Source
from backend.safety.weather_validator import forecast_scope


def forecast(ctx: Context):
    district, day = forecast_scope(ctx.ask.text, ctx.actor.district)
    result = weather(district, day) if district and day else None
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
