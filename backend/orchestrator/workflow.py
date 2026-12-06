"""LangGraph workflow from scope checking through the mandatory safety gate."""

import re
from dataclasses import replace

from langgraph.graph import END, START, StateGraph
from langgraph.runtime import Runtime

from backend.agents.common import Context, policy
from backend.orchestrator.agent_router import dispatch
from backend.orchestrator.intent_classifier import classify, has, language_of, normalize, requested_farmer
from backend.orchestrator.response_builder import build_response
from backend.orchestrator.state import AgentResult, State
from backend.safety.chemical_validator import resolve_chemicals
from backend.safety.policy_engine import validate


def route(state: State, runtime: Runtime[Context]):
    question = state["question"]
    actor = state["actor"]
    text = normalize(question.text)
    language = question.language or language_of(text, actor.language)
    intent, domains = classify(text)
    mentioned = requested_farmer(text)
    target = question.farmer_id or mentioned
    named_third_party = (
        re.search(r"\b[a-z]+(?:\s+[a-z]+)?['\u2019]s\s+(?:loan|ledger|account|claim)\b", text)
        or (re.search(r"(?:का|की)\s*(?:लोन|ऋण|खाता)", text)
            and not has(text, ("मेरा", "मेरी", "मेरे", "अपना", "अपनी")))
    )
    if (intent == "privacy" or mentioned == "ambiguous"
            or (question.farmer_id and mentioned and question.farmer_id != mentioned)
            or (target and actor.role == "farmer" and target != actor.subject)
            or (actor.role == "farmer" and named_third_party)):
        intent, domains = "privacy", []
    elif actor.role == "guest" and (target or intent == "scheme_application"
                                    or set(domains) - {"market", "weather", "schemes", "crop_health", "inputs"}):
        intent, domains = "privacy", []
    elif runtime.context.photo is not None and domains != ["inputs"]:
        chemicals = runtime.context.query.rows("chemicals", ("chemical", "aliases"))
        if resolve_chemicals(text, chemicals):
            intent, domains = "spray_safety", ["inputs"]
        else:
            intent, domains = "crop_photo", ["crop_health"]
    return {"language": language, "intent": intent, "domains": domains,
            "question": question.model_copy(update={"farmer_id": target})}


def execute(state: State, runtime: Runtime[Context]):
    intent = state["intent"]
    if intent == "privacy":
        return {"results": [AgentResult(domain="privacy", status="reject", message="privacy")]}
    if intent == "off_topic":
        return {"results": [AgentResult(domain="general", status="reject", message="off_topic")]}
    context = replace(runtime.context, ask=state["question"])
    if not state["domains"]:
        chemical_rows = context.query.rows("chemicals", ("chemical", "aliases"))
        if resolve_chemicals(normalize(context.ask.text), chemical_rows):
            return {"domains": ["inputs"], "results": [dispatch("inputs", context, "spray_safety")]}
        return {"results": [AgentResult(domain="general", status="escalate", message="unsupported")]}
    if intent == "order_payment":
        order = dispatch("supply_chain", context, intent)
        reference = order.evidence[0].source.record if order.evidence else None
        finance = dispatch("finance", replace(context, order_reference=reference), intent)
        if reference:
            order.evidence += policy(context, "supply_chain", "KB-COOP-ORD-EN")
        return {"results": [order, finance]}
    if intent == "sell_or_store" and context.actor.role == "farmer":
        market = dispatch("market", context, intent)
        storage = dispatch("supply_chain", context, intent)
        finance = dispatch("finance", context, "financial_records")
        if finance.status in {"answer", "caveat"}:
            return {"domains": ["market", "supply_chain", "finance"], "results": [market, storage, finance]}
        return {"results": [market, storage]}
    return {"results": [dispatch(domain, context, intent) for domain in state["domains"]]}


def build_workflow(threshold: float):
    graph = StateGraph(State, context_schema=Context)

    def evidence_gate(state: State):
        return {"validated": [validate(item, state["actor"], state["question"].farmer_id, threshold,
                                       question=state["question"].text)
                              for item in state["results"]]}

    graph.add_node("route", route)
    graph.add_node("specialists", execute)
    graph.add_node("safety", evidence_gate)
    graph.add_node("response", lambda state: {"answer": build_response(state)})
    graph.add_edge(START, "route")
    graph.add_edge("route", "specialists")
    graph.add_edge("specialists", "safety")
    graph.add_edge("safety", "response")
    graph.add_edge("response", END)
    return graph.compile()
