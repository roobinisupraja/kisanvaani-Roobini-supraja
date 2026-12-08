"""Independent response gate used by every workflow result."""

from backend.orchestrator.intent_classifier import CROPS, entities, normalize
from backend.orchestrator.state import Actor, AgentResult, SafetyDecision
from backend.safety.evidence_validator import document_problem, forecast_problem
from backend.safety.response_validator import problem
from backend.safety.weather_validator import forecast_scope, rain_risk

CODES = {
    "answer": "APPROVED", "caveat": "APPROVED_WITH_CAVEAT", "reject": "REJECTED",
    "clarify": "NEEDS_CLARIFICATION", "escalate": "ESCALATION_REQUIRED",
}

REFERRAL_POLICIES = {
    "financial_advice": ("finance", "KB-FIN-KCC-EN"),
    "tank_mix": ("inputs", "KB-COOP-SAFE-EN"),
}


def referral_sources(result):
    if (result.domain, result.status, result.message) == ("inputs", "escalate", "spray_review"):
        return [item for item in result.evidence
                if item.source.path.startswith(("feeds/weather/", "knowledge/"))]
    return [item for item in result.evidence
            if REFERRAL_POLICIES.get(result.message) == (result.domain, item.source.record)
            and item.source.path.startswith("knowledge/") and not document_problem(item, result.domain)]


def validate(result: AgentResult, actor: Actor, target: str | None, threshold: float,
             question: str | None = None) -> AgentResult:
    if result.domain == "crop_health" and result.status == "escalate" and result.photo_advisory:
        evidence = [item for item in result.evidence if item.score >= threshold
                    and not document_problem(item, "crop_health")]
        matches = [match for match in result.photo_advisory.explanations
                   if any(match.source == item.source for item in evidence)]
        def support(match):
            return (len(set(match.matching_signs + match.reported_signs)), -len(match.reported_absent_signs))

        matches.sort(key=support, reverse=True)
        comparison = None
        if len(matches) == 1:
            comparison = "One reviewed explanation fits some of the signs. Other causes remain possible."
        elif len(matches) > 1:
            first, second = matches[:2]
            if support(first)[0] > support(second)[0]:
                comparison = f"{first.title} overlaps with more of the recorded signs than the other cited explanations."
            elif support(first) > support(second):
                comparison = f"You reported fewer expected signs were absent for {first.title} than for the next explanation."
            else:
                comparison = "The recorded signs do not clearly favour one cited explanation."
        advisory = result.photo_advisory.model_copy(update={
            "explanations": matches, "evidence_status": "limited" if matches else "expert_review",
            "evidence_gap": None if matches else result.photo_advisory.evidence_gap,
            "comparison": comparison,
        })
        message = ("photo_guidance_unavailable" if result.message == "photo_training_matches" and not matches
                   else result.message)
        return result.model_copy(update={"message": message, "photo_advisory": advisory, "evidence": []})
    if (result.domain, result.status, result.message) == ("inputs", "escalate", "spray_review"):
        evidence = [item for item in result.evidence if item.source.path == "structured/dose_limits.csv"]
        if question and entities(normalize(question), CROPS) == ["soybean"]:
            scope = forecast_scope(question, actor.district)
            forecasts = [item for item in result.evidence
                         if item.score >= threshold and item.source.path.startswith("feeds/weather/")
                         and item.facts.get("rain_probability_pct") == 0 and not rain_risk(item)
                         and not forecast_problem(item, scope)]
            if forecasts:
                evidence += forecasts[:1]
                evidence += [item for item in result.evidence if item.score >= threshold
                             and item.source.record == "KB-CROP-SOY-HI" and not item.facts
                             and not document_problem(item, "crop_health")][:1]
        return result.model_copy(update={"evidence": evidence})
    if result.status not in {"answer", "caveat"}:
        return result
    expected = forecast_scope(question, actor.district) if question and result.domain in {"weather", "inputs"} else None
    issue = problem(result, actor, target, threshold, expected_scope=expected, question=question)
    if issue:
        if result.domain == "inputs" and issue == "missing_evidence":
            return AgentResult(domain="inputs", status="reject", message="spray_review")
        return AgentResult(domain=result.domain, status="reject" if issue == "privacy" else "escalate",
                           message=issue)
    if result.domain == "inputs" and not (
        result.message == "rain_risk"
        and any(item.source.path.startswith("feeds/weather/") and rain_risk(item) for item in result.evidence)
        and all(item.source.path.startswith("feeds/weather/")
                or item.source.record == "KB-COOP-SAFE-EN" for item in result.evidence)
    ):
        return AgentResult(domain="inputs", status="reject", message="spray_review")
    return result


def decide(result: AgentResult) -> SafetyDecision:
    # Rejected and escalated results expose only explicitly admitted public citations.
    visible = {"structured/chemicals.csv", "structured/dose_limits.csv"}
    sources = [item.source for item in result.evidence
               if result.status in {"answer", "caveat"} or item.source.path in visible]
    if result.status not in {"answer", "caveat"}:
        sources.extend(item.source for item in referral_sources(result))
    return SafetyDecision(domain=result.domain, code=CODES[result.status], reason=result.message, sources=sources)
