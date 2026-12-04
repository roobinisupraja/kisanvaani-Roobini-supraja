"""Read the supplied feeds using the fixed evaluation clock."""

import json
from datetime import date, datetime, timedelta
from pathlib import Path

from backend.shared.clock import EVALUATION_NOW

FEEDS = Path(__file__).resolve().parents[2] / "data/kisanvaani-data-pack/feeds"


def price_snapshot(mandi: str, commodity: str):
    data = json.loads((FEEDS / "prices_latest.json").read_text(encoding="utf-8"))
    timestamp = datetime.fromisoformat(data["fetched_at"])
    rows = [row for row in data["records"] if row["mandi"] == mandi and row["commodity"] == commodity]
    if timestamp > EVALUATION_NOW or len(rows) != 1:
        return None, timestamp
    return rows[0], timestamp


def weather(district: str, day: date):
    files = {path.stem: path for path in (FEEDS / "weather").glob("*.json")}
    path = files.get(district.casefold())
    if not path:
        return None
    data = json.loads(path.read_text(encoding="utf-8"))
    fetched = datetime.fromisoformat(data["fetched_at"])
    if data["district"] != district or not fetched <= EVALUATION_NOW < fetched + timedelta(
        minutes=data["cache_ttl_minutes"]
    ):
        return None
    rows = [row for row in data["forecast"] if date.fromisoformat(row["date"]) == day]
    if len(rows) != 1 or day < EVALUATION_NOW.date():
        return None
    return path.name, fetched, rows[0]
