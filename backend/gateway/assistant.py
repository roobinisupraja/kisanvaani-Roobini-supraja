"""Shared authenticated assistant, photo analysis and handoff entry point."""

from backend.orchestrator.state import Answer, Question


def _persist_ticket(handoff, question, answer, subject, session=None):
    if answer.escalation:
        ticket = handoff.create(subject, question, answer.escalation, answer.safety_decisions, session=session)
        if ticket:
            answer.escalation = answer.escalation.model_copy(update={
                "status": "ticket_created", "ticket_id": ticket.ticket_id,
                "ticket_status": ticket.status, "message": ticket.message,
            })


def analyze_question(service, handoff, images, question, subject, crop=None):
    return images.analyze(
        subject, question, crop=crop,
        run=lambda scoped_question, photo: service.ask(scoped_question, subject, photo=photo),
        persist_ticket=lambda scoped_question, answer, session: _persist_ticket(
            handoff, scoped_question, answer, subject, session
        ),
    )


def answer_question(service, handoff, question: Question, subject: str, *, images=None) -> Answer:
    if question.image_id is not None:
        return analyze_question(service, handoff, images, question, subject).assistant
    answer = service.ask(question, subject)
    _persist_ticket(handoff, question, answer, subject)
    return answer
