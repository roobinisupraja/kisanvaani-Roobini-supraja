"""Extract subsidy terms from the cited sections of the drip circulars."""

import re
from functools import lru_cache

from backend.rag.document_loader import PACK_ROOT, load_document
from backend.safety.evidence_validator import knowledge_manifest
from backend.orchestrator.intent_classifier import has, normalize

ARCHIVED_DRIP_ID = "KB-SCH-DRIP-2025"


def historical_drip_request(role, question):
    if role != "admin" or not question:
        return False
    text = normalize(question)
    return has(text, ("drip",)) and has(text, ("circular", "subsidy")) and bool(
        re.search(r"\b(?:april\s+2025|2025-04(?:-01)?)\b", text)
    )


@lru_cache(maxsize=4)
def archived_subsidy_rates(page, section):
    document = knowledge_manifest()[ARCHIVED_DRIP_ID]
    for item in load_document(PACK_ROOT, document):
        if (item.page, item.title, item.method) != (page, section, "tesseract"):
            continue
        rate = re.search(r"Small and margina[l1i]\s*\(up to \d+ acres\)\s*(\d+)%", item.text, re.IGNORECASE)
        cap = re.search(r"capped at Rs\s*([\d,]+) per acre", item.text)
        if rate and cap:
            return {"small_rate_pct": int(rate[1]), "unit_cost_cap_rs": int(cap[1].replace(",", ""))}
    return {}


@lru_cache(maxsize=4)
def subsidy_rates(doc_id, page, section):
    document = knowledge_manifest().get(doc_id)
    if document is None or document.format != "pdf" or not document.supersedes:
        return {}
    for item in load_document(PACK_ROOT, document):
        if item.page != page or item.title != section:
            continue
        match = re.search(
            r"Small and marginal \(up to (\d+) acres\)\s*(\d+)%\s*Other farmers\s*(\d+)%"
            r".*?capped at Rs\s*([\d,]+) per acre", item.text, flags=re.DOTALL,
        )
        if match:
            limit, small, other, cap = match.groups()
            return {
                "small_holding_limit_acres": int(limit), "small_rate_pct": int(small),
                "other_rate_pct": int(other), "unit_cost_cap_rs": int(cap.replace(",", "")),
            }
    return {}
