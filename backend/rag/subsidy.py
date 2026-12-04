"""Extract the rate table from the current drip circular's cited section."""

import re
from functools import lru_cache

from backend.rag.document_loader import PACK_ROOT, load_document
from backend.safety.evidence_validator import knowledge_manifest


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
