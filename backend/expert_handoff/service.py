"""Persist and resolve handoffs within the same identity and RLS model as the assistant."""

import json
import re
from contextlib import nullcontext
from uuid import UUID, uuid4

from sqlalchemy import text
from sqlalchemy.exc import IntegrityError

from backend.database.assistant_queries import Database, ScopeDenied
from backend.expert_handoff.models import Ticket
from backend.orchestrator.intent_classifier import normalize
from backend.safety.chemical_validator import resolve_chemicals

SAFE_SOURCES = {
    "structured/chemicals.csv", "structured/dose_limits.csv",
    "structured/mandi_prices.csv", "structured/msp_procurement.csv",
    "structured/cold_storage.csv", "structured/depot_inventory.csv",
}

QUEUED = (
    "Expert review is awaiting assignment.",
    "विशेषज्ञ की नियुक्ति का इंतज़ार है।",
    "तज्ज्ञाची नियुक्ती बाकी आहे.",
    "నిపుణుడి కేటాయింపు కోసం వేచి ఉంది.",
    "நிபுணர் நியமனத்திற்காக காத்திருக்கிறது.",
)
ASSIGNED = (
    "Your question is awaiting an expert response.",
    "आपके सवाल पर विशेषज्ञ के जवाब का इंतज़ार है।",
    "तुमच्या प्रश्नावर तज्ज्ञांच्या उत्तराची प्रतीक्षा आहे.",
    "మీ ప్రశ్నకు నిపుణుడి సమాధానం రావాల్సి ఉంది.",
    "உங்கள் கேள்விக்கு நிபுணரின் பதில் எதிர்பார்க்கப்படுகிறது.",
)
RESOLVED = (
    "An expert response is available.",
    "विशेषज्ञ का जवाब उपलब्ध है।",
    "तज्ज्ञांचे उत्तर उपलब्ध आहे.",
    "నిపుణుడి సమాధానం అందుబాటులో ఉంది.",
    "நிபுணரின் பதில் கிடைக்கிறது.",
)
LANG_INDEX = {"en": 0, "hi": 1, "hi-en": 1, "mr": 2, "te": 3, "ta": 4}


class TicketNotFound(Exception):
    pass


class TicketConflict(Exception):
    pass


class Handoff:
    def __init__(self, database: Database):
        self.database = database

    @staticmethod
    def _row(connection, ticket_id, *, lock=False):
        statement = "SELECT * FROM public.escalation_tickets WHERE ticket_id = :ticket_id"
        if lock:
            statement += " FOR UPDATE"
        row = connection.execute(text(statement), {"ticket_id": ticket_id}).mappings().one_or_none()
        if row is None:
            raise TicketNotFound
        return dict(row)

    @staticmethod
    def _display(row, language, history=()):
        return Ticket(**row, message=Handoff.message(row["status"], language, resolved=bool(row["resolved_at"])),
                      history=list(history))

    @staticmethod
    def message(status, language, *, resolved=False):
        messages = RESOLVED if resolved else QUEUED if status == "PENDING" else ASSIGNED
        return messages[LANG_INDEX[language]]

    def create(self, subject, question, escalation, decisions, *, session=None):
        with (nullcontext(session) if session is not None
              else self.database.session(subject, write=True)) as (queries, actor):
            if actor.role != "farmer":
                return None
            # Select the domain whose result requested review, rather than the first route.
            category = escalation.domains[0]
            match_language = "hi" if escalation.language == "hi-en" else escalation.language
            experts = queries.connection.execute(text("""
                SELECT staff_id FROM public.staff
                WHERE role = 'expert' AND :category = ANY(domains)
                    AND (district IS NULL OR district = :district) AND :language = ANY(languages)
                ORDER BY (district IS NOT NULL) DESC, staff_id
                LIMIT 1
            """), {"category": category, "district": actor.district,
                   "language": match_language}).scalars().first()
            references = {}
            for decision in decisions:
                if decision.domain != category:
                    continue
                for source in decision.sources:
                    path = source.path
                    if path in SAFE_SOURCES or path.startswith(("feeds/", "knowledge/")):
                        item = source.model_dump(mode="json")
                        references[(path, source.page, source.section, source.record)] = item
            fields = {
                "ticket_id": uuid4(), "farmer_id": actor.subject, "district": actor.district,
                "question": question.text, "language": escalation.language, "category": category,
                "assigned_expert_id": experts, "evidence": json.dumps(list(references.values())),
                "safety_reason": escalation.reasons[0], "priority": "HIGH" if category == "inputs" else "NORMAL",
                "status": "ASSIGNED" if experts else "PENDING",
            }
            row = queries.connection.execute(text("""
                INSERT INTO public.escalation_tickets (
                    ticket_id, farmer_id, district, question, language, category, assigned_expert_id,
                    evidence, safety_reason, priority, status
                ) VALUES (
                    :ticket_id, :farmer_id, :district, :question, :language, :category, :assigned_expert_id,
                    CAST(:evidence AS jsonb), :safety_reason, :priority, :status
                ) RETURNING *
            """), fields).mappings().one()
            return self._display(dict(row), escalation.language)

    def list(self, subject, limit, offset):
        with self.database.session(subject) as (queries, actor):
            rows = queries.connection.execute(text("""
                SELECT * FROM public.escalation_tickets
                ORDER BY created_at DESC, ticket_id DESC LIMIT :limit OFFSET :offset
            """), {"limit": limit, "offset": offset}).mappings()
            return [self._display(dict(row), actor.language) for row in rows]

    def get(self, subject, ticket_id: UUID):
        with self.database.session(subject) as (queries, actor):
            row = self._row(queries.connection, ticket_id)
            history = queries.connection.execute(text("""
                SELECT old_status, new_status, occurred_at, assigned_expert_id FROM public.escalation_events
                WHERE ticket_id = :ticket_id ORDER BY event_id
            """), {"ticket_id": ticket_id}).mappings()
            return self._display(row, actor.language, history)

    def change(self, subject, ticket_id, *, status=None, expert_id=None, response=None):
        try:
            with self.database.session(subject, write=True) as (queries, actor):
                if (expert_id is not None and actor.role != "admin"
                        or response is not None and actor.role != "expert"
                        or actor.role not in {"admin", "expert"}):
                    raise ScopeDenied
                connection = queries.connection
                current = self._row(connection, ticket_id, lock=True)
                if expert_id is not None:
                    if expert_id == current["assigned_expert_id"]:
                        return self._display(current, actor.language)
                    statement = "SET assigned_expert_id = :expert_id, status = 'ASSIGNED'"
                    values = {"expert_id": expert_id}
                elif response is not None:
                    response = response.strip()
                    if not response:
                        raise TicketConflict
                    if current["category"] in {"inputs", "crop_health"}:
                        chemicals = queries.rows("chemicals", ("chemical", "aliases", "status"))
                        unsafe_alias = resolve_chemicals(normalize(response), chemicals)
                        if any(row["status"] != "approved" for row in unsafe_alias) or re.search(
                            r"\d\s*(?:ml|mg|kg|g|l|litres?|millilitres?|मिली|ग्राम|लीटर)\b",
                            response, re.IGNORECASE,
                        ):
                            raise TicketConflict
                    statement = "SET expert_response = :response, status = 'ANSWERED'"
                    values = {"response": response}
                else:
                    statement = "SET status = :status"
                    values = {"status": status}
                row = connection.execute(text(
                    "UPDATE public.escalation_tickets " + statement
                    + " WHERE ticket_id = :ticket_id RETURNING *"
                ), dict(values, ticket_id=ticket_id)).mappings().one_or_none()
                if row is None:
                    raise TicketNotFound
                return self._display(dict(row), actor.language)
        except IntegrityError:
            raise TicketConflict from None
