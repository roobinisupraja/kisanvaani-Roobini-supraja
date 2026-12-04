"""Depot, orders, cold storage, and storage bookings."""

import re

from backend.agents.common import Context, grounded, policy, records
from backend.orchestrator.intent_classifier import DISTRICTS, entities, has, normalize
from backend.orchestrator.state import AgentResult

ITEMS = {
    "urea": ("urea", "यूरिया"), "dap": ("dap", "डीएपी"), "onion seed": ("onion seed", "कांद्याच्या बियाण्याची"),
    "pheromone trap": ("pheromone trap", "फेरोमोन", "ఫెరోమోన్"),
}
STORAGE_LOCATIONS = {"Niphad": ("niphad", "निफाड"), "Lasalgaon": ("lasalgaon", "लासलगाव", "लासलगांव")}


def item_filter(rows, text):
    items = entities(text, ITEMS)
    if not items:
        return rows
    return [row for row in rows if any(item in row["item_name"].casefold() for item in items)]


def run(ctx: Context, intent: str):
    text = normalize(ctx.ask.text)
    districts = entities(text, DISTRICTS)
    district = districts[0] if districts else ctx.actor.district
    if intent == "sell_or_store" or has(text, ("cold store", "cold storage", "storage", "book", "शीतगृह", "साठवण")):
        if has(text, ("my booking", "my storage booking", "माझी बुकिंग")):
            rows, owner = ctx.query.private_rows(ctx.actor, ctx.ask.farmer_id, "storage_bookings",
                ("booking_id", "facility_id", "commodity", "quantity_quintal", "from_date", "to_date",
                 "status", "amount_due_rs"))
            return grounded("supply_chain", records("storage_bookings", rows, key="booking_id", owner=owner))
        rows = ctx.query.rows("cold_storage",
            ("facility_id", "name", "location", "free_quintal", "rate_rs_per_quintal_per_month",
             "min_booking_quintal", "last_updated"), district=district)
        requested = entities(text, STORAGE_LOCATIONS)
        matches = [row for row in rows if row["location"] in requested or has(text, (row["location"].casefold(),))]
        alternatives = [row for row in rows if row not in matches] if matches and not any(
            row["free_quintal"] > 0 for row in matches
        ) else []
        action = has(text, ("book", "reserve", "बुक"))
        evidence = records("cold_storage", (matches + alternatives) or rows, key="facility_id")
        if evidence:
            evidence += policy(ctx, "supply_chain", "KB-COOP-CS-EN")
            if intent == "sell_or_store" and has(text, ("onion", "onions", "कांदा", "कांद्याचा", "प्याज")):
                evidence += policy(ctx, "supply_chain", "KB-CROP-ONI-MR")
            if intent == "sell_or_store":
                evidence += policy(ctx, "supply_chain", "KB-CROP-ONI-MR")
        return grounded("supply_chain", evidence,
                        "booking_read_only" if action else "facts", "caveat" if action else "answer")
    order_id = re.search(r"\bo\d{5}\b", text)
    if intent == "order_payment" or order_id or has(text, ("order", "orders", "ऑर्डर", "आर्डर", "ఆర్డర్")):
        rows, owner = ctx.query.private_rows(ctx.actor, ctx.ask.farmer_id, "orders",
            ("order_id", "item_name", "qty", "unit", "amount_rs", "payment_mode", "status", "ordered_on", "expected_delivery",
             "delivered_on", "delay_reason"), order=("-ordered_on", "-order_id"),
             **({"order_id": order_id.group().upper()} if order_id else {}))
        evidence = records("orders", item_filter(rows, text)[:1], key="order_id", owner=owner)
        if evidence and intent != "order_payment":
            evidence += policy(ctx, "supply_chain", "KB-COOP-ORD-EN")
        return grounded("supply_chain", evidence)
    depots = ctx.query.rows("depots", ("depot_id",), district=district)
    evidence = []
    for depot in depots:
        rows = ctx.query.rows("depot_inventory",
            ("depot_id", "item_name", "qty_available", "unit", "price_rs_per_unit", "next_restock_date", "last_updated"),
            depot_id=depot["depot_id"])
        matched = item_filter(rows, text)
        if not entities(text, ITEMS):
            matched = [row for row in rows if has(text, (row["item_name"].split()[0].casefold(),))]
        evidence.extend(records("depot_inventory", matched, key="depot_id"))
    if not evidence:
        return AgentResult(domain="supply_chain", status="clarify", message="need_item")
    return grounded("supply_chain", evidence)
