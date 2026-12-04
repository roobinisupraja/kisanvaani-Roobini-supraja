"""Resolve requested forecast scope and flag risky application conditions."""

import re
from datetime import date, timedelta

from backend.orchestrator.intent_classifier import DISTRICTS, MANDIS, entities, has, normalize
from backend.shared.clock import EVALUATION_NOW


def forecast_scope(question, default_district):
    text = normalize(question)
    districts = entities(text, DISTRICTS)
    if not districts and "Lasalgaon" in entities(text, MANDIS):
        districts = ["Nashik"]
    district = districts[0] if districts else default_district
    explicit = re.search(r"\b\d{4}-\d{2}-\d{2}\b", text)
    if explicit:
        try:
            return district, date.fromisoformat(explicit.group())
        except ValueError:
            return district, None
    today = has(text, ("today", "आज", "ఈరోజు", "இன்று")) and not has(text, ("tomorrow", "उद्या", "कल"))
    return district, EVALUATION_NOW.date() + timedelta(days=0 if today else 1)


def rain_risk(evidence):
    return bool(evidence and (
        evidence.facts.get("rain_probability_pct", 0) >= 50 or evidence.facts.get("rain_mm", 0) > 0
    ))
