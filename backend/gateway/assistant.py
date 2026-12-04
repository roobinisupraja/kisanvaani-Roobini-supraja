"""Shared authenticated assistant and handoff entry point."""

from backend.orchestrator.state import Answer, Question


def answer_question(service, handoff, question: Question, subject: str) -> Answer:
    answer = service.ask(question, subject)
    if answer.escalation:
        ticket = handoff.create(subject, question, answer.escalation, answer.safety_decisions)
        if ticket:
            answer.escalation = answer.escalation.model_copy(update={
                "status": "ticket_created", "ticket_id": ticket.ticket_id,
                "ticket_status": ticket.status, "message": ticket.message,
            })
    return answer
