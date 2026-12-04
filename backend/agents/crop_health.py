"""Retrieve crop-specific guidance without prescribing treatment."""

from backend.agents.common import Context, documents, grounded
from backend.orchestrator.intent_classifier import CROPS, entities, normalize
from backend.orchestrator.state import AgentResult


def run(ctx: Context, intent: str):
    crops = entities(normalize(ctx.ask.text), CROPS)
    if len(crops) != 1:
        return AgentResult(domain="crop_health", status="escalate", message="need_crop")
    evidence = documents(ctx, "crop_health", crop=crops[0])
    return grounded("crop_health", evidence, "crop_guidance", "caveat")
