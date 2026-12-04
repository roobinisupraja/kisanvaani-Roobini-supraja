"""Authenticated escalation dashboard endpoints."""

from uuid import UUID

from fastapi import APIRouter, Depends, HTTPException, Query, Request
from sqlalchemy.exc import SQLAlchemyError

from backend.database.assistant_queries import ScopeDenied
from backend.expert_handoff.models import Assignment, ExpertResponse, StatusUpdate, Ticket
from backend.expert_handoff.service import TicketConflict, TicketNotFound


def ticket_routes(subject):
    router = APIRouter(prefix="/api/escalations", tags=["Expert handoff"])

    def run(operation, *args, **kwargs):
        try:
            return operation(*args, **kwargs)
        except ScopeDenied:
            raise HTTPException(403, "This identity cannot perform the requested ticket operation") from None
        except TicketNotFound:
            raise HTTPException(404, "Ticket not found") from None
        except TicketConflict:
            raise HTTPException(409, "Ticket transition, assignment or response is invalid") from None
        except SQLAlchemyError:
            raise HTTPException(503, "Ticket service unavailable") from None

    @router.get("", response_model=list[Ticket])
    def list_tickets(request: Request, verified_subject: str = Depends(subject),
                     limit: int = Query(default=50, ge=1, le=100),
                     offset: int = Query(default=0, ge=0, le=10000)):
        return run(request.app.state.handoff.list, verified_subject, limit=limit, offset=offset)

    @router.get("/{ticket_id}", response_model=Ticket)
    def read_ticket(ticket_id: UUID, request: Request, verified_subject: str = Depends(subject)):
        return run(request.app.state.handoff.get, verified_subject, ticket_id)

    @router.post("/{ticket_id}/assign", response_model=Ticket)
    def assign(ticket_id: UUID, assignment: Assignment, request: Request,
               verified_subject: str = Depends(subject)):
        return run(request.app.state.handoff.change, verified_subject, ticket_id, expert_id=assignment.expert_id)

    @router.post("/{ticket_id}/status", response_model=Ticket)
    def status(ticket_id: UUID, update: StatusUpdate, request: Request, verified_subject: str = Depends(subject)):
        return run(request.app.state.handoff.change, verified_subject, ticket_id, status=update.status)

    @router.post("/{ticket_id}/respond", response_model=Ticket)
    def respond(ticket_id: UUID, submission: ExpertResponse, request: Request,
                verified_subject: str = Depends(subject)):
        return run(request.app.state.handoff.change, verified_subject, ticket_id, response=submission.response)

    return router
