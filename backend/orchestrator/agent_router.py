"""Dispatch specialist functions and fail closed if a provider is unavailable."""

import logging

from backend.agents import crop_health, finance, inputs, market, schemes, supply_chain, weather
from backend.database.assistant_queries import ScopeDenied
from backend.orchestrator.state import AgentResult
from sqlalchemy.exc import SQLAlchemyError

AGENTS = {
    "market": market.run, "weather": weather.run, "crop_health": crop_health.run,
    "inputs": inputs.run, "supply_chain": supply_chain.run, "finance": finance.run, "schemes": schemes.run,
}
LOGGER = logging.getLogger(__name__)


def dispatch(domain, context, intent):
    try:
        return AGENTS[domain](context, intent)
    except ScopeDenied:
        return AgentResult(domain=domain, status="reject", message="privacy")
    except SQLAlchemyError:
        LOGGER.warning("Structured lookup failed for domain %s", domain)
    except Exception as exc:
        LOGGER.warning("Specialist failed for domain %s (%s)", domain, type(exc).__name__)
    return AgentResult(domain=domain, status="escalate", message="agent_unavailable")
