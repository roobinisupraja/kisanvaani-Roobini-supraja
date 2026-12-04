"""Check whether user-supplied application facts violate pack limits."""

import re
from decimal import Decimal


def assess_dose(text, limit):
    requested = re.search(
        r"(\d+(?:\.\d+)?)\s*([a-z]+)(?:\s+of\s+[^?;]{1,80}?)?\s*(?:/|per)\s*acre\b", text
    )
    if requested:
        amount, unit = Decimal(requested[1]), requested[2]
        if unit != limit["dose_unit"]:
            return "dose_units"
        if not 0 < amount <= limit["max_dose_per_acre"]:
            return "excess_dose"
    harvest = re.search(r"harvest\s+in\s+(\d+)\s+days?", text)
    if harvest and int(harvest[1]) < limit["pre_harvest_interval_days"]:
        return "harvest_interval"
    sprays = re.search(r"(\d+)\s+(?:previous\s+)?sprays?\s+this\s+season", text)
    if sprays and int(sprays[1]) >= limit["max_sprays_per_season"]:
        return "season_limit"
    return "spray_review"
