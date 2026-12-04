"""Live PostgreSQL ticket and independent safety checks using the supplied pack."""

import os
import unittest
from datetime import date, datetime
from uuid import UUID, uuid4

from fastapi.testclient import TestClient
from sqlalchemy import text

from backend.auth.tokens import issue
from backend.database.assistant_queries import Database, assistant_engine
from backend.database.connection import database_engine
from backend.gateway.main import create_app
from backend.orchestrator.orchestrator import Orchestrator
from backend.orchestrator.state import Actor, AgentResult, Evidence, Source
from backend.safety.policy_engine import decide, validate


class EvidenceSafetyTests(unittest.TestCase):
    def test_superseded_document_is_rejected_as_evidence(self):
        archived = Evidence(source=Source(path="knowledge/schemes/drip_subsidy_circular_2025_scanned.pdf",
                            record="KB-SCH-DRIP-2025", page=1, section="Circular", version=1,
                            date=date(2025, 4, 1)), score=0.98)
        actor = Actor(subject="F0001", role="farmer")
        result = AgentResult(domain="schemes", status="answer", message="facts", evidence=[archived])
        decision = decide(validate(result, actor, None, 0.80))
        self.assertEqual((decision.code, decision.reason), ("ESCALATION_REQUIRED", "outdated_document"))
        self.assertFalse(decision.sources)

    def test_document_numeric_claim_and_missing_evidence(self):
        source = Source(path="knowledge/schemes/drip_subsidy_circular_2026.pdf",
                        record="KB-SCH-DRIP-2026", page=1, section="Subsidy", version=2,
                        date=date(2026, 10, 1))
        actor = Actor(subject="F0001", role="farmer")
        evidence = Evidence(source=source, facts={"subsidy": 99999})
        result = AgentResult(domain="schemes", status="answer", message="facts", evidence=[evidence])
        self.assertEqual(validate(result, actor, None, 0.80).message, "invalid_source")
        empty = result.model_copy(update={"evidence": []})
        self.assertEqual(validate(empty, actor, None, 0.80).message, "missing_evidence")

    def test_forged_rain_forecast_cannot_approve_safety_caveat(self):
        actor = Actor(subject="F0012", role="farmer", district="Nashik")
        evidence = Evidence(
            source=Source(path="feeds/weather/nashik.json", record="Nashik/2026-12-02",
                          date=datetime.fromisoformat("2026-12-01T21:00:00+05:30")),
            facts={"district": "Nashik", "date": "2026-12-02", "rain_probability_pct": 99, "rain_mm": 99},
        )
        drafted = AgentResult(domain="inputs", status="caveat", message="rain_risk", evidence=[evidence])
        result = validate(drafted, actor, None, 0.80, "Can I spray tomorrow?")
        self.assertEqual(result.message, "invalid_forecast")
        self.assertFalse(result.evidence)


@unittest.skipUnless(os.getenv("RUN_HANDOFF_TESTS") == "1", "requires PostgreSQL and handoff migration")
class HandoffIntegrationTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.owner = database_engine()
        cls.addClassCleanup(cls.owner.dispose)
        engine = assistant_engine()
        cls.addClassCleanup(engine.dispose)
        cls.service = Orchestrator(Database(engine), None)
        cls.key = "local-handoff-test-key-00000000000"
        cls.client = cls.enterClassContext(TestClient(create_app(cls.service, cls.key)))

    @classmethod
    def headers(cls, subject):
        return {"Authorization": f"Bearer {issue(subject, cls.key)}"}

    def request(self, method, path, subject=None, **kwargs):
        return self.client.request(method, path, headers=self.headers(subject) if subject else None, **kwargs)

    def remove(self, ticket_id):
        with self.owner.begin() as connection:
            connection.execute(text("DELETE FROM public.escalation_tickets WHERE ticket_id = :ticket_id"),
                               {"ticket_id": UUID(ticket_id)})

    def make(self, subject="F0001", question="Can I use lal dawa on soybean?", language=None):
        response = self.request("POST", "/api/assistant", subject, json={"text": question, "language": language})
        self.assertEqual(response.status_code, 200, response.text)
        answer = response.json()
        ticket = answer["escalation"]
        self.assertEqual(ticket["status"], "ticket_created")
        ticket_id = ticket["ticket_id"]
        self.addCleanup(self.remove, ticket_id)
        return answer, f"/api/escalations/{ticket_id}"

    def test_assigned_lifecycle_and_immutable_answer(self):
        answer, url = self.make()
        self.assertEqual(answer["safety_status"], "rejected")
        self.assertEqual(answer["safety_decisions"][0]["code"], "REJECTED")
        self.assertEqual(answer["escalation"]["ticket_status"], "ASSIGNED")
        self.assertTrue(all(not item["facts"] for item in answer["evidence"]))
        ticket = self.request("GET", url, "F0001").json()
        self.assertEqual(ticket["assigned_expert_id"], "S101")
        self.assertEqual(ticket["evidence"][0]["path"], "structured/chemicals.csv")
        self.assertNotIn("safety_reason", ticket)
        self.assertEqual(self.request("POST", url + "/status", "S101",
                                      json={"status": "CLOSED"}).status_code, 409)
        self.assertEqual(self.request("POST", url + "/status", "S101",
                                      json={"status": "IN_REVIEW"}).json()["status"], "IN_REVIEW")
        self.assertEqual(self.request("POST", url + "/respond", "S101",
                                      json={"response": "Use 1 ml of lal dawa."}).status_code, 409)
        reply = "Please bring the product label to the cooperative for review."
        resolved = self.request("POST", url + "/respond", "S101", json={"response": reply})
        self.assertEqual(resolved.status_code, 200, resolved.text)
        self.assertEqual(resolved.json()["status"], "ANSWERED")
        self.assertEqual(self.request("POST", url + "/respond", "S101",
                                      json={"response": "Replacement."}).status_code, 409)
        self.assertEqual(self.request("POST", url + "/status", "S900",
                                      json={"status": "CLOSED"}).json()["status"], "CLOSED")
        own = self.request("GET", url, "F0001").json()
        self.assertEqual(own["expert_response"], reply)
        self.assertIsNotNone(own["resolved_at"])
        self.assertEqual([event["new_status"] for event in own["history"]],
                         ["ASSIGNED", "IN_REVIEW", "ANSWERED", "CLOSED"])
        self.assertNotEqual(own["message"], ticket["message"])

    def test_pending_and_admin_assignment(self):
        _, url = self.make("F0012", "कांद्यावर Carbosulfex मारू का?", "mr")
        self.assertEqual(self.request("GET", url, "F0012").json()["status"], "PENDING")
        self.assertEqual(self.request("POST", url + "/assign", "S900",
                         json={"expert_id": "S101"}).status_code, 409)
        _, url = self.make("F0001", "Can I use lal dawa on soybean?", "en")
        self.assertEqual(self.request("POST", url + "/assign", "S900",
                         json={"expert_id": "S103"}).status_code, 409)
        reassigned = self.request("POST", url + "/assign", "S900", json={"expert_id": "S102"})
        self.assertEqual(reassigned.status_code, 200, reassigned.text)
        self.assertEqual(reassigned.json()["assigned_expert_id"], "S102")
        self.assertEqual(self.request("GET", url, "S101").status_code, 404)
        self.assertEqual(self.request("GET", url, "S102").status_code, 200)

    def test_scope_and_unauthenticated_access(self):
        answer, url = self.make()
        ticket_id = answer["escalation"]["ticket_id"]
        self.assertEqual(self.request("GET", "/api/escalations").status_code, 401)
        for subject in ("F0002", "S102", "S003"):
            self.assertEqual(self.request("GET", url, subject).status_code, 404)
            tickets = self.request("GET", "/api/escalations", subject).json()
            self.assertNotIn(ticket_id, {ticket["ticket_id"] for ticket in tickets})
        own = self.request("GET", "/api/escalations", "F0001").json()
        self.assertIn(ticket_id, {ticket["ticket_id"] for ticket in own})
        self.assertEqual(self.request("GET", url, "S001").status_code, 200)
        self.assertEqual(self.request("GET", f"/api/escalations/{uuid4()}", "F0001").status_code, 404)
        self.assertEqual(self.request("POST", url + "/respond",
                                      json={"response": "test"}).status_code, 401)
        for subject in ("F0001", "S001", "S900"):
            self.assertEqual(self.request("POST", url + "/respond", subject,
                                          json={"response": "test"}).status_code, 403)
        self.assertEqual(self.request("POST", url + "/respond", "S102",
                                      json={"response": "test"}).status_code, 404)
        self.assertEqual(self.request("POST", url + "/assign", "F0001",
                                      json={"expert_id": "S102"}).status_code, 403)
        self.assertEqual(self.request("POST", "/api/assistant", "F0001",
                                      json={"text": "  "}).status_code, 422)
        # Verify RLS also applies when callers bypass the API repository.
        with self.service.database.session("F0002") as (queries, _):
            count = queries.connection.scalar(text("SELECT count(*) FROM escalation_events WHERE ticket_id = :key"),
                                              {"key": UUID(ticket_id)})
            self.assertEqual(count, 0)

    def test_missing_turmeric_and_weather_warning(self):
        answer, url = self.make("F0036", "My turmeric leaves have strange spots, what should I spray?", "en")
        self.assertEqual(answer["safety_decisions"][0]["code"], "ESCALATION_REQUIRED")
        self.assertEqual(self.request("GET", url, "F0036").json()["category"], "crop_health")
        weather = self.request("POST", "/api/assistant", "F0012",
                               json={"text": "उद्या कांद्यावर फवारणी करू का?", "language": "mr"}).json()
        self.assertEqual(weather["safety_decisions"][0]["code"], "APPROVED_WITH_CAVEAT")
        self.assertEqual(weather["evidence"][0]["facts"]["rain_probability_pct"], 80)
        self.assertIsNone(weather["escalation"])

    def test_dose_and_unlisted_combination_do_not_release_dosage(self):
        excessive, _ = self.make("F0007", "Can I use 500 ml of Quinathrin per acre on soybean for girdle beetle?")
        self.assertEqual(excessive["safety_decisions"][0]["reason"], "excess_dose")
        unlisted, _ = self.make("F0001", "Can I spray Quinathrin on paddy?")
        self.assertEqual(unlisted["safety_decisions"][0]["reason"], "unlisted_pair")
        self.assertTrue(all(not item["facts"] for item in excessive["evidence"]))
        self.assertFalse(unlisted["evidence"])
