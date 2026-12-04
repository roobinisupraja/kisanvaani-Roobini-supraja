"""Reflect the authoritative SQL schema for SQLAlchemy queries and ingestion."""

from sqlalchemy import MetaData
from sqlalchemy.engine import Connection
from sqlalchemy.ext.automap import automap_base

TABLE_KEYS = {
    "staff": ("staff_id",),
    "farmers": ("farmer_id",),
    "mandi_prices": ("date", "mandi", "commodity", "variety",),
    "msp_procurement": ("commodity", "season",),
    "depots": ("depot_id",),
    "depot_inventory": ("depot_id", "item_id",),
    "orders": ("order_id",),
    "cold_storage": ("facility_id",),
    "storage_bookings": ("booking_id",),
    "loans": ("loan_id",),
    "ledger": ("txn_id",),
    "insurance_claims": ("claim_id",),
    "schemes": ("scheme_id",),
    "subsidy_applications": ("application_id",),
    "chemicals": ("chemical",),
    "dose_limits": ("chemical", "crop", "target",),
    "glossary": ("term", "language", "romanised", "english", "category",),
}


def reflect_tables(connection: Connection) -> MetaData:
    metadata = MetaData()
    metadata.reflect(bind=connection, only=list(TABLE_KEYS))
    return metadata


def orm_base(connection: Connection):
    base = automap_base(metadata=reflect_tables(connection))
    base.prepare()
    return base
