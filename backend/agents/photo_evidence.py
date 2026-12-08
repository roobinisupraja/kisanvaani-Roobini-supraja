"""Reviewed sign mappings for the synthetic crop guides in the bundled manifest.

Only these inspection clues can leave the retrieval boundary. Treatment text
and arbitrary upstream excerpts never enter the photo advisory.
"""

from dataclasses import dataclass
from typing import Literal

from backend.agents.common import PUBLIC_DOCUMENTS, Context
from backend.images.observations import FollowUpOption, FollowUpQuestion, Observation
from backend.orchestrator.state import Evidence, PhotoExplanation, Source
from backend.safety.evidence_validator import document_problem, knowledge_manifest


@dataclass(frozen=True)
class Sign:
    part: str
    symptom: str
    description: str
    check: str


@dataclass(frozen=True)
class GuideSection:
    document: str
    heading: str
    page: int | None
    title: str
    signs: tuple[Sign, ...]
    category: Literal["pest", "disease"]
    rationale: str


GUIDES = {
    "cotton": (
        GuideSection("KB-CROP-COT-EN", "1. Pink bollworm", None, "Pink bollworm", (
            Sign("fruit", "holes", "Holes on the fruit or boll.",
                 "Check whether the holes are small and on green bolls."),
            Sign("flower", "twisting", "Twisted flowers.",
                 "Look for flowers twisted into a rosette shape."),
            Sign("fruit", "larvae", "Larvae visible on fruit or bolls.",
                 "Show any already-open damaged bolls to a field officer to check for pink larvae."),
        ), "pest", "The training guide links small holes in green bolls with twisted flowers and larvae inside bolls. Holes alone cannot distinguish the cause."),
        GuideSection("KB-CROP-COT-EN", "2. Whitefly", None, "Whitefly", (
            Sign("leaf", "visible_insects", "Insects visible on leaves.",
                 "Look for tiny white insects on the underside of leaves."),
            Sign("leaf", "dark_coating", "A dark coating on leaves.",
                 "Check whether the dark coating appears on sticky leaves."),
            Sign("leaf", "curling", "Curled leaves.", "Check nearby leaves for curling."),
        ), "pest", "The training guide looks for insects underneath leaves, a sticky dark coating or leaf curl. Holes on their own do not match those signs."),
    ),
    "paddy": (
        GuideSection("KB-CROP-PAD-EN", "1. Blast", 1, "Blast", (
            Sign("leaf", "spindle_shaped_spots", "Spindle-shaped leaf spots.",
                 "Check whether the spots have grey centres and brown edges."),
        ), "disease", "The training guide describes leaf spots with a tapered shape, grey centres and brown edges. Spots without those details are too general."),
    ),
    "soybean": (
        GuideSection("KB-CROP-SOY-HI", "2. पीलामोज़ेकरोगग (Yellow Mosaic)", 1, "Yellow mosaic", (
            Sign("leaf", "yellow_green_mottling", "Yellow and green patches on leaves.",
                 "Compare affected plants with nearby plants to see if they are smaller."),
        ), "disease", "The training guide pairs yellow-and-green patches on the same leaf with smaller affected plants."),
        GuideSection("KB-CROP-SOY-HI", "3. गेरुआरोगग (Rust)", 1, "Rust", (
            Sign("leaf", "raised_reddish_brown_spots", "Raised reddish-brown spots on leaves.",
                 "Look at the underside of the leaf for small raised spots."),
            Sign("leaf", "powdery_surface", "Powder visible on a leaf.",
                 "Check whether the powder is associated with small reddish-brown spots underneath the leaf."),
        ), "disease", "The training guide describes small raised reddish-brown spots on the underside of leaves that leave a powder. General browning is too broad."),
    ),
}


UNKNOWN = FollowUpOption(id="not_sure", label="Not sure")


def check(question_id: str, prompt: str, part: str, symptom: str) -> FollowUpQuestion:
    return FollowUpQuestion(id=question_id, prompt=prompt, kind="single", options=[
        FollowUpOption(id="yes", label="Yes", sign=Observation(part=part, symptom=symptom)),
        FollowUpOption(id="no", label="No"), UNKNOWN,
    ])


def follow_up_questions(ctx: Context, crop: str) -> list[FollowUpQuestion]:
    if crop not in GUIDES or ctx.photo.follow_up_answers:
        return []
    observed = {(item.part, item.symptom) for item in ctx.photo.vision.observations}
    leaf = {symptom for part, symptom in observed if part == "leaf"}
    questions = []
    if crop == "cotton":
        if any(symptom == "holes" for _, symptom in observed) or observed & {("flower", "twisting"), ("fruit", "larvae")}:
            questions.extend([
                FollowUpQuestion(id="cotton_holes", prompt="Where can you see holes on the cotton plant?",
                                 kind="multiple", options=[
                    FollowUpOption(id="bolls", label="Green bolls", sign=Observation(part="fruit", symptom="holes")),
                    FollowUpOption(id="flowers", label="Flowers"),
                    FollowUpOption(id="leaves", label="Leaves"),
                    FollowUpOption(id="none", label="I don’t see holes"), UNKNOWN,
                ]),
                check("cotton_flowers", "Are any cotton flowers twisted into a rosette shape?", "flower", "twisting"),
                check("cotton_larvae", "Can you see pink larvae in any damaged boll that is already open?", "fruit", "larvae"),
            ])
        if leaf & {"browning", "yellowing", "visible_insects", "curling", "dark_coating"}:
            questions.extend([
                check("cotton_insects", "Can you see tiny white insects on the underside of cotton leaves?", "leaf", "visible_insects"),
                check("cotton_curl", "Are the affected cotton leaves curling?", "leaf", "curling"),
            ])
    elif crop == "paddy" and leaf & {"spots", "browning", "spindle_shaped_spots"}:
        questions.append(check("paddy_spots", "Do the paddy leaf spots taper at both ends and have grey centres and brown edges?",
                               "leaf", "spindle_shaped_spots"))
    elif crop == "soybean":
        if leaf & {"spots", "browning", "powdery_surface", "raised_reddish_brown_spots"}:
            questions.append(check("soybean_rust", "Are there small raised reddish-brown spots underneath the soybean leaves?",
                                   "leaf", "raised_reddish_brown_spots"))
        if leaf & {"spots", "yellowing", "discoloration", "yellow_green_mottling"}:
            questions.append(check("soybean_mottling", "Are there patches of yellow and green on the same soybean leaf?",
                                   "leaf", "yellow_green_mottling"))
    if not questions:
        return []
    questions = questions[:3]
    return [*questions, FollowUpQuestion(id="distribution", kind="text",
            prompt=f"Optional. Is the damage on a few {crop} plants or several? Add a short note about what you see.")]


def match_photo(ctx: Context, crop: str, state: str | None):
    if crop not in GUIDES:
        return [], [], "unsupported_crop"
    if ctx.rag is None:
        return [], [], "retrieval_unavailable"
    observed = ({(item.part, item.symptom) for item in ctx.photo.vision.observations}
                if ctx.photo.status == "ready" else set())
    reported = {(item.part, item.symptom) for item in ctx.photo.farmer_signs}
    absent = {(item.part, item.symptom) for item in ctx.photo.farmer_absent_signs}
    candidates = {}
    for profile in GUIDES[crop]:
        matches = tuple(sign for sign in profile.signs if (sign.part, sign.symptom) in (observed | reported) - absent)
        if matches:
            candidates[(profile.document, profile.heading, profile.page)] = (profile, matches)

    manifest = knowledge_manifest()
    if state and candidates:
        scoped = {key: item for key, item in candidates.items()
                  if key[0] in manifest and {state, "ALL"}.intersection(manifest[key[0]].states)}
        if not scoped:
            return [], [], "outside_guide_region"
        candidates = scoped
    best = {}
    for key, (profile, matches) in candidates.items():
        # Use the reviewed indicators for one possible section at a time.
        query = f"{crop} {profile.title} signs " + " ".join(sign.description for sign in matches)
        for hit in ctx.rag.retrieve(query, domain="crop_health", crop=crop, state=state,
                                    doc_id=profile.document, limit=4):
            ref = hit.citation
            if (ref.document_id, ref.section, ref.page) != key or not ref.active or (
                ctx.actor.role == "guest" and ref.document_id not in PUBLIC_DOCUMENTS
            ):
                continue
            source = Source(path=ref.path, date=ref.effective_from, record=ref.document_id,
                            page=ref.page, section=ref.section, version=ref.version)
            item = Evidence(source=source, score=hit.score)
            document = manifest.get(ref.document_id)
            if (document is None or document.crop != crop or "synthetic" not in document.publisher.lower()
                    or document_problem(item, "crop_health")
                    or key in best and best[key].score >= item.score):
                continue
            best[key] = item

    explanations, evidence = [], []
    for key, item in best.items():
        profile, matches = candidates[key]
        document = manifest[profile.document]
        explanations.append(PhotoExplanation(title=profile.title, source=item.source,
                            category=profile.category, rationale=profile.rationale,
                            publisher=document.publisher, regions=list(document.states),
                            matching_signs=[sign.description for sign in matches if (sign.part, sign.symptom) in observed],
                            reported_signs=[sign.description for sign in matches if (sign.part, sign.symptom) in reported],
                            reported_absent_signs=[sign.description for sign in profile.signs
                                                   if (sign.part, sign.symptom) in absent],
                            unverified_signs=[sign.description for sign in profile.signs if sign not in matches
                                              and (sign.part, sign.symptom) not in absent],
                            checks=[sign.check for sign in profile.signs]))
        evidence.append(item)
    return explanations, evidence, "no_applicable_source" if candidates else "no_matching_signs"


def inspection_steps(ctx: Context, crop: str) -> list[str]:
    observed = {(item.part, item.symptom) for item in ctx.photo.vision.observations}
    steps = []
    if crop == "cotton" and any(symptom == "holes" for _, symptom in observed):
        steps.extend([
            "Check whether the holes are on green bolls, flowers or leaves. Photograph each affected part separately.",
            "Photograph any twisted flowers and any larvae visible inside bolls that are already open.",
        ])
        if ("fruit", "spots") in observed:
            steps.append("Take a separate close-up of the boll spots and note whether they are growing or changing colour.")
    elif any(part == "leaf" for part, _ in observed):
        steps.append("Photograph both sides of a damaged leaf in good light, along with a nearby undamaged leaf.")
    else:
        steps.append("Take a close-up of the damaged part and a wider photo showing where it sits on the plant.")
    steps.append("Check nearby plants and note whether the damage is isolated or spreading.")
    return steps
