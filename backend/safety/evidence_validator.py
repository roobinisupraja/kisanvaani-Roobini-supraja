"""Verify document references and forecast data against their source metadata."""

from datetime import date
from functools import lru_cache

from backend.feeds.mock import weather
from backend.rag.document_loader import read_manifest
from backend.shared.clock import EVALUATION_NOW


@lru_cache(maxsize=1)
def knowledge_manifest():
    return {document.doc_id: document for document in read_manifest()}


def document_problem(item, domain, *, historical_drip=False):
    source = item.source
    documents = knowledge_manifest()
    document = documents.get(source.record)
    if (document is None or document.path != source.path or document.version != source.version
            or source.date != document.effective_from or domain not in document.domains
            or not source.section):
        return "invalid_source"
    today = EVALUATION_NOW.date()
    superseded = document.superseded_by and documents[document.superseded_by].effective_from <= today
    if historical_drip:
        from backend.rag.subsidy import ARCHIVED_DRIP_ID, archived_subsidy_rates

        if (domain != "schemes" or document.doc_id != ARCHIVED_DRIP_ID or not superseded
                or document.superseded_by != "KB-SCH-DRIP-2026" or document.format != "scanned_pdf"):
            return "invalid_source"
        if not item.facts or item.facts != archived_subsidy_rates(source.page, source.section):
            return "invalid_source"
        return None
    if document.effective_from > today or superseded:
        return "outdated_document"
    if document.format.endswith("pdf") and (source.page is None or source.page < 1):
        return "invalid_source"
    if item.facts:
        if domain != "schemes":
            return "invalid_source"
        from backend.rag.subsidy import subsidy_rates

        allowed = subsidy_rates(source.record, source.page, source.section)
        if not allowed or any(key not in allowed or value != allowed[key] for key, value in item.facts.items()):
            return "invalid_source"
    return None


def forecast_problem(item, expected_scope=None):
    try:
        district = item.facts["district"]
        day = date.fromisoformat(str(item.facts["date"]))
    except (KeyError, ValueError):
        return "invalid_forecast"
    if not isinstance(district, str) or expected_scope and (district, day) != expected_scope:
        return "invalid_forecast"
    result = weather(district, day)
    if result is None:
        return "invalid_forecast"
    filename, fetched, record = result
    if (item.source.path != f"feeds/weather/{filename}" or item.source.date != fetched
            or item.source.record != f"{district}/{day}"):
        return "invalid_forecast"
    expected = {key: value for key, value in record.items() if key != "hourly_rain_probability_pct"}
    expected["district"] = district
    return None if item.facts == expected else "invalid_forecast"
