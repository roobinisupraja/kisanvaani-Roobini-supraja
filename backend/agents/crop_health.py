"""Retrieve crop-specific guidance without prescribing treatment."""

import logging
from time import monotonic

from backend.agents.common import Context, documents, grounded
from backend.agents.photo_evidence import follow_up_questions, inspection_steps, match_photo
from backend.database.assistant_queries import ScopeDenied
from backend.orchestrator.intent_classifier import CROPS, entities, has, hindi_cotton_boll_damage, normalize
from backend.orchestrator.state import AgentResult, PhotoAdvisory

LOGGER = logging.getLogger("uvicorn.error").getChild("crop_health")


def run(ctx: Context, intent: str):
    crops = entities(normalize(ctx.ask.text), CROPS)
    if ctx.photo:
        return from_photo(ctx, crops)
    if len(crops) != 1:
        return AgentResult(domain="crop_health", status="escalate", message="need_crop")
    query = normalize(ctx.ask.text)
    glossary = ctx.query.rows("glossary", ("term", "romanised", "english", "category"))
    keywords = dict.fromkeys(row["english"] for row in glossary if row["category"] in {"pest", "disease"}
                             and has(query, (row["term"], row["romanised"])))
    expanded = " ".join((ctx.ask.text, *keywords))
    evidence = documents(ctx, "crop_health", crop=crops[0], query=expanded)
    if crops[0] == "cotton" and hindi_cotton_boll_damage(query):
        # Crop-level similarity alone cannot link these two signs or verify a treatment.
        return AgentResult(domain="crop_health", status="escalate", message="cotton_boll_damage_review")
    return grounded("crop_health", evidence, "crop_guidance", "caveat")


def from_photo(ctx: Context, crops: list[str]):
    photo = ctx.photo
    if photo.status != "ready" and not (photo.status == "uncertain" and photo.vision and photo.vision.observations):
        return AgentResult(domain="crop_health", status="clarify" if photo.status == "retake" else "escalate",
                           message="retake_photo" if photo.status == "retake" else photo.status)
    farmer = (ctx.query.rows("farmers", ("crops", "state"), farmer_id=ctx.actor.subject)
              if ctx.actor.role != "guest" else [])
    if photo.crop:
        specified = entities(normalize(photo.crop), CROPS)
        selected = specified[0] if len(specified) == 1 else normalize(photo.crop)
        if crops and crops != [selected]:
            return AgentResult(domain="crop_health", status="clarify", message="need_crop")
        crops = [selected]
    if not crops and farmer and len(farmer[0]["crops"]) == 1:
        crops = farmer[0]["crops"]
    if len(crops) != 1:
        return AgentResult(domain="crop_health", status="clarify", message="need_crop")
    state = farmer[0]["state"] if farmer else None
    advisory = PhotoAdvisory(crop=crops[0], evidence_status="expert_review",
                            follow_up_questions=follow_up_questions(ctx, crops[0]),
                            inspection_steps=inspection_steps(ctx, crops[0]))
    if photo.status == "uncertain" and not photo.follow_up_answers:
        advisory.evidence_gap = "uncertain_photo"
        return AgentResult(domain="crop_health", status="escalate", message="uncertain",
                           photo_advisory=advisory)
    started = monotonic()
    try:
        explanations, evidence, gap = match_photo(ctx, crops[0], state)
    except ScopeDenied:
        raise
    except Exception as exc:
        LOGGER.warning("stage=retrieval domain=crop_health category=retrieval_failed duration_ms=%.0f exception=%s",
                       (monotonic() - started) * 1000, type(exc).__name__)
        advisory.evidence_gap = "retrieval_unavailable"
        return AgentResult(domain="crop_health", status="escalate", message="photo_retrieval_failed",
                           photo_advisory=advisory)
    advisory.explanations = explanations
    advisory.evidence_gap = gap
    return AgentResult(domain="crop_health", status="escalate",
                       message="photo_training_matches" if explanations else "photo_guidance_unavailable",
                       evidence=evidence, photo_advisory=advisory)
