"""Audit cross-source dataset properties without modifying source files."""

import csv
import json
import re
from datetime import date, datetime
from pathlib import Path

from backend.shared.clock import EVALUATION_NOW

PACK = Path(__file__).resolve().parents[1] / "data/kisanvaani-data-pack"
IDS = {
    "farmers": ("farmer_id", r"F\d{4}"),
    "staff": ("staff_id", r"S\d{3}"),
    "orders": ("order_id", r"O\d{5}"),
    "depots": ("depot_id", r"D\d{2}"),
}


def load_csv(path: Path) -> list[dict]:
    with path.open(encoding="utf-8-sig", newline="") as stream:
        return list(csv.DictReader(stream))


def audit(pack: Path) -> list[dict]:
    issues = []

    def record(file, field, detail, severity="warning"):
        issues.append(dict(file=file, field=field, detail=detail, severity=severity))

    weather = {}
    for path in sorted((pack / "feeds/weather").glob("*.json")):
        feed = json.loads(path.read_text(encoding="utf-8"))
        weather[feed["district"]] = feed["state"]
        age_minutes = (EVALUATION_NOW - datetime.fromisoformat(feed["fetched_at"])).total_seconds() / 60
        if not 0 <= age_minutes < feed["cache_ttl_minutes"]:
            record(path.name, "fetched_at", "Weather feed outside freshness window.")

    prices = json.loads((pack / "feeds/prices_latest.json").read_text(encoding="utf-8"))
    for price in prices["records"]:
        if price.get("stale_test") or date.fromisoformat(price["date"]) < EVALUATION_NOW.date():
            record("prices_latest.json", "date", f"{price['mandi']} / {price['commodity']}: {price['date']}")

    tables = {p.stem: load_csv(p) for p in (pack / "structured").glob("*.csv")}
    for table, (field, pattern) in IDS.items():
        for line, row in enumerate(tables[table], 2):
            if not re.fullmatch(pattern, row[field]):
                record(f"{table}.csv", field, f"Invalid identifier on line {line}.", "error")

    staff = {row["staff_id"]: row for row in tables["staff"]}
    for row in tables["farmers"]:
        officer = staff.get(row["field_officer_id"], {})
        if officer.get("role") != "field_officer" or officer.get("district") != row["district"]:
            record("farmers.csv", "field_officer_id", f"{row['farmer_id']}: invalid district assignment.", "error")

    for table in ("farmers", "staff", "mandi_prices", "depots", "cold_storage"):
        for line, row in enumerate(tables[table], 2):
            if row["district"] and weather.get(row["district"]) != row["state"]:
                record(f"{table}.csv", "district", f"Unknown state or district on line {line}.", "error")

    for row in tables["depot_inventory"]:
        if float(row["qty_available"]) == 0 and not row["next_restock_date"]:
            record("depot_inventory.csv", "next_restock_date", f"{row['depot_id']} / {row['item_id']}: restock unknown.")

    for row in tables["loans"]:
        due = date.fromisoformat(row["next_due_date"])
        if row["status"] == "overdue" and int(row["days_overdue"]) != (EVALUATION_NOW.date() - due).days:
            record("loans.csv", "days_overdue", f"{row['loan_id']}: differs from fixed-clock calculation.")

    for doc in load_csv(pack / "knowledge/manifest.csv"):
        if not (pack / doc["path"]).is_file():
            record("knowledge/manifest.csv", "path", f"Missing {doc['doc_id']}.", "error")
        if doc["superseded_by"]:
            record("knowledge/manifest.csv", "superseded_by", f"{doc['doc_id']} is archived.")

    return issues


def main() -> int:
    issues = audit(PACK)
    print(json.dumps(issues, ensure_ascii=True, indent=2))
    return int(any(issue["severity"] == "error" for issue in issues))


if __name__ == "__main__":
    raise SystemExit(main())
