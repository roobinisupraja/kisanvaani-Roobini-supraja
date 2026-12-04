"""Reject risky forecast conditions without inferring a safe spray window."""


def rain_risk(evidence):
    return bool(evidence and (
        evidence.facts.get("rain_probability_pct", 0) >= 50 or evidence.facts.get("rain_mm", 0) > 0
    ))
