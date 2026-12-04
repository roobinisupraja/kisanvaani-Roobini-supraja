"""Resolve aliases before looking up crop-specific spray limits."""

from backend.orchestrator.intent_classifier import has, normalize


def resolve_chemicals(text, rows):
    return [row for row in rows if has(text, tuple(
        normalize(alias) for alias in (row["chemical"], *row["aliases"])
    ))]
