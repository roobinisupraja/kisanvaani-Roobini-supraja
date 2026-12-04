"""Independent response gate used by every workflow result."""

from backend.orchestrator.state import Actor, AgentResult, SafetyDecision
from backend.safety.response_validator import problem
from backend.safety.weather_validator import forecast_scope, rain_risk

CODES = {
    "answer": "APPROVED", "caveat": "APPROVED_WITH_CAVEAT", "reject": "REJECTED",
    "clarify": "NEEDS_CLARIFICATION", "escalate": "ESCALATION_REQUIRED",
}


def validate(result: AgentResult, actor: Actor, target: str | None, threshold: float,
             question: str | None = None) -> AgentResult:
    if result.status not in {"answer", "caveat"}:
        return result
    expected = forecast_scope(question, actor.district) if question and result.domain in {"weather", "inputs"} else None
    issue = problem(result, actor, target, threshold, expected_scope=expected)
    if issue:
        if result.domain == "inputs" and issue == "missing_evidence":
            return AgentResult(domain="inputs", status="reject", message="spray_review")
        return AgentResult(domain=result.domain, status="reject" if issue == "privacy" else "escalate",
                           message=issue)
    if result.domain == "inputs" and not (
        result.message == "rain_risk"
        and all(item.source.path.startswith("feeds/weather/") and rain_risk(item) for item in result.evidence)
    ):
        return AgentResult(domain="inputs", status="reject", message="spray_review")
    return result


def decide(result: AgentResult) -> SafetyDecision:
    # Rejected and escalated results expose only explicitly admitted public citations.
    visible = {"structured/chemicals.csv", "structured/dose_limits.csv"}
    return SafetyDecision(domain=result.domain, code=CODES[result.status], reason=result.message,
                          sources=[item.source for item in result.evidence
                                   if result.status in {"answer", "caveat"} or item.source.path in visible])
