"""Retrieve crop-specific guidance without prescribing treatment."""

from dataclasses import replace

from backend.agents.common import Context, documents, grounded
from backend.orchestrator.intent_classifier import CROPS, entities, has, normalize
from backend.orchestrator.state import AgentResult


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
    return grounded("crop_health", evidence, "crop_guidance", "caveat")


def from_photo(ctx: Context, crops: list[str]):
    photo = ctx.photo
    if photo.status != "ready":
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
    labels = " ".join(f"{item.part} {item.symptom.replace('_', ' ')}" for item in photo.vision.observations)
    retrieval_ask = ctx.ask.model_copy(update={"text": f"{crops[0]} {labels} {ctx.ask.text}"})
    state = farmer[0]["state"] if farmer else None
    evidence = documents(replace(ctx, ask=retrieval_ask), "crop_health", crop=crops[0], state=state)
    if not evidence:
        return AgentResult(domain="crop_health", status="escalate", message="photo_guidance_unavailable")
    return grounded("crop_health", evidence, "crop_guidance", "caveat")
