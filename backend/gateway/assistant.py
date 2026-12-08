"""Shared authenticated assistant, photo analysis and handoff entry point."""

from backend.orchestrator.intent_classifier import language_of, normalize
from backend.orchestrator.state import Answer, Question


def _persist_ticket(handoff, question, answer, subject, session=None):
    if handoff is not None and answer.escalation:
        ticket = handoff.create(subject, question, answer.escalation, answer.safety_decisions, session=session)
        if ticket:
            answer.escalation = answer.escalation.model_copy(update={
                "status": "ticket_created", "ticket_id": ticket.ticket_id,
                "ticket_status": ticket.status, "message": ticket.message,
            })


def ask_service(service, handoff, question, subject, *, photo=None):
    if handoff is None:
        return service.ask_public(question, photo=photo)
    return service.ask(question, subject, photo=photo)


def analyze_question(service, handoff, images, question, subject, crop=None, follow_up=None):
    return images.analyze(
        subject, question, crop=crop,
        run=lambda scoped_question, photo: ask_service(service, handoff, scoped_question, subject, photo=photo),
        persist_ticket=lambda scoped_question, answer, session: _persist_ticket(
            handoff, scoped_question, answer, subject, session
        ),
        follow_up=follow_up,
    )


def answer_question(service, handoff, question: Question, subject: str, *, images=None) -> Answer:
    if question.language == "en" and language_of(normalize(question.text), "en") == "hi":
        question = question.model_copy(update={"language": "hi"})
    if question.image_id is not None:
        return analyze_question(service, handoff, images, question, subject).assistant
    answer = ask_service(service, handoff, question, subject)
    _persist_ticket(handoff, question, answer, subject)
    return answer
