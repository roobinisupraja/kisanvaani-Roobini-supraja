"""Independent response gate used by every workflow result."""

from backend.orchestrator.state import Actor, AgentResult
from backend.safety.response_validator import problem
from backend.safety.weather_validator import rain_risk


def validate(result: AgentResult, actor: Actor, target: str | None, threshold: float) -> AgentResult:
    if result.status not in {"answer", "caveat"}:
        return result
    if result.domain == "inputs" and not (
        result.message == "rain_risk" and result.evidence
        and all(item.source.path.startswith("feeds/weather/") and rain_risk(item) for item in result.evidence)
    ):
        return AgentResult(domain="inputs", status="reject", message="spray_review")
    issue = problem(result, actor, target, threshold)
    if not issue:
        return result
    return AgentResult(domain=result.domain, status="reject" if issue == "privacy" else "escalate",
                       message=issue)
