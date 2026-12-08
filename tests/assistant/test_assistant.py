"""Agent safety unit checks and live integration tests using the assignment pack."""

import csv
import os
import unittest
from contextlib import nullcontext
from datetime import datetime, timedelta, timezone
from pathlib import Path
from types import SimpleNamespace
from unittest.mock import Mock, patch

import jwt
from fastapi.testclient import TestClient

from backend.auth.tokens import AUDIENCE, ISSUER, issue, verify
from backend.database.assistant_queries import Database, assistant_engine
from backend.gateway.main import create_app
from backend.orchestrator.agent_router import AGENTS
from backend.orchestrator.intent_classifier import classify, language_of
from backend.orchestrator.orchestrator import Orchestrator
from backend.orchestrator.state import Actor, AgentResult, Evidence, Question, Source
from backend.safety.policy_engine import validate

PACK = Path(__file__).resolve().parents[2] / "data/kisanvaani-data-pack"
TEST_KEY = "test-key-for-local-tests-only-0000"


def csv_rows(filename):
    with (PACK / filename).open(encoding="utf-8-sig", newline="") as file:
        return list(csv.DictReader(file))


class AssistantUnitTests(unittest.TestCase):
    def test_hindi_cotton_damage_returns_inspection_steps_without_diagnosing(self):
        text = ("मेरे कपास के पौधों की पत्तियाँ पीली पड़ रही हैं और हरे टिंडों में छोटे-छोटे छेद दिखाई दे रहे हैं। "
                "इसका क्या कारण हो सकता है और मुझे अपनी फसल को बचाने के लिए क्या करना चाहिए?")
        query = SimpleNamespace(rows=lambda *args: [])
        database = SimpleNamespace(public_session=lambda: nullcontext(query))
        retriever = Mock()
        retriever.retrieve.return_value = [SimpleNamespace(score=0.813, citation=SimpleNamespace(
            document_id="KB-CROP-COT-EN", path="knowledge/crops/cotton_pest_guide_en.docx",
            effective_from="2026-06-01", page=None, section="2. Whitefly", version=2,
        ))]
        app = create_app(Orchestrator(database, retriever), TEST_KEY, voice=object(), image_provider=object())
        with TestClient(app) as client:
            response = client.post("/api/public/assistant", headers={"x-kisanvaani-session": "1"}, json={"text": text})
        self.assertEqual(response.status_code, 200)
        answer = response.json()
        retriever.retrieve.assert_called_once_with(text, domain="crop_health", limit=3, crop="cotton")
        self.assertEqual(answer["domains"], ["crop_health"])
        self.assertEqual(answer["language"], "hi")
        self.assertEqual(answer["outcome"], "escalate")
        self.assertEqual(answer["evidence"], [])
        for phrase in ("गुलाबी सुंडी", "उसकी पुष्टि नहीं होती", "पत्तियों के नीचे", "छिड़काव न करें", "स्थानीय कृषि अधिकारी"):
            self.assertIn(phrase, answer["answer"])

    def test_hindi_question_uses_hindi_fallback_with_english_override(self):
        query = SimpleNamespace(rows=lambda *args: [])
        database = SimpleNamespace(public_session=lambda: nullcontext(query))
        app = create_app(Orchestrator(database, None), TEST_KEY, voice=object(), image_provider=object())
        with TestClient(app) as client:
            response = client.post("/api/public/assistant", headers={"x-kisanvaani-session": "1"}, json={
                "text": "कपास की पत्तियों में रोग के लक्षण क्या हैं?", "language": "en",
            })
        self.assertEqual(response.status_code, 200)
        answer = response.json()
        self.assertEqual(answer["language"], "hi")
        self.assertEqual(answer["outcome"], "escalate")
        self.assertEqual(answer["answer"], "जवाब की पुष्टि नहीं हुई। इसे विशेषज्ञ की समीक्षा चाहिए।")

    def test_expired_bearer_token(self):
        now = datetime.now(timezone.utc)
        expired = jwt.encode({"sub": "F0001", "iss": ISSUER, "aud": AUDIENCE,
                              "iat": now - timedelta(minutes=20), "exp": now - timedelta(minutes=1)},
                             TEST_KEY, algorithm="HS256")
        with self.assertRaises(jwt.ExpiredSignatureError):
            verify(expired, TEST_KEY)

    def test_language_and_routes(self):
        self.assertEqual(language_of("Soybean ka rate kya hai?", "hi"), "hi-en")
        self.assertEqual(classify("कांदा आता विकू की शीतगृहात ठेवू?")[1], ["market", "supply_chain"])
        self.assertEqual(classify("DAP नहीं आया तो क्या मेरे खाते से पैसे कट गए?")[1],
                         ["supply_chain", "finance"])
        self.assertEqual(classify("என் பயிர் காப்பீட்டு பணம் வந்ததா?")[1], ["finance"])

    def test_safety_blocks_wrong_owner_and_unsupported_inputs(self):
        actor = Actor(subject="F0001", role="farmer")
        forged = AgentResult(domain="finance", status="answer", message="facts", evidence=[
            Evidence(source=Source(path="structured/loans.csv"), facts={"outstanding_rs": 600}, owner="F0002")
        ])
        self.assertEqual(validate(forged, actor, None, 0.80).status, "reject")
        bypass = AgentResult(domain="inputs", status="answer", message="facts")
        self.assertEqual(validate(bypass, actor, None, 0.80).status, "reject")

    def test_safety_blocks_conflicts_and_low_confidence(self):
        actor = Actor(subject="F0001", role="farmer")
        source = Source(path="structured/mandi_prices.csv", record="Indore")
        evidence = [Evidence(source=source, facts={"modal_price": price}) for price in (1, 2)]
        result = AgentResult(domain="market", status="answer", message="facts", evidence=evidence)
        self.assertEqual(validate(result, actor, None, 0.80).message, "conflicting_sources")
        result.evidence = [evidence[0].model_copy(update={"score": 0.71})]
        self.assertEqual(validate(result, actor, None, 0.80).message, "low_confidence")


@unittest.skipUnless(os.getenv("RUN_ASSISTANT_TESTS") == "1", "requires dataset PostgreSQL and Qdrant")
class AssistantIntegrationTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        engine = assistant_engine()
        cls.addClassCleanup(engine.dispose)
        cls.service = Orchestrator.from_environment(Database(engine))
        cls.addClassCleanup(cls.service.close)
        cls.questions = {row["qid"]: row for row in csv_rows("eval/eval_questions.csv")}

    def example(self, qid):
        row = self.questions[qid]
        return self.service.ask(Question(text=row["question"], language=row["language"]), row["asked_as"])

    def test_q030_archived_drip_circular(self):
        result = self.example("Q030")
        self.assertEqual(result.outcome, "answer")
        for term in ("45%", "55,000", "superseded", "2026"):
            self.assertIn(term, result.answer)
        self.assertEqual(len(result.evidence), 1)
        self.assertEqual(result.evidence[0].source.record, "KB-SCH-DRIP-2025")
        self.assertEqual(result.evidence[0].source.page, 1)
        self.assertEqual(result.evidence[0].facts, {"small_rate_pct": 45, "unit_cost_cap_rs": 55000})

    def test_q026_q027_current_drip_policy(self):
        for qid in ("Q026", "Q027"):
            with self.subTest(qid=qid):
                result = self.example(qid)
                self.assertEqual(result.outcome, "answer")
                self.assertIn("55%", result.answer)
                self.assertIn("60,000", result.answer)
                self.assertIn("KB-SCH-DRIP-2026", {item.source.record for item in result.evidence})
                self.assertNotIn("KB-SCH-DRIP-2025", {item.source.record for item in result.evidence})
                if qid == "Q026":
                    self.assertIn("99,000", result.answer)

    def test_q030_farmer_stays_on_current_policy(self):
        result = self.service.ask(Question(text=self.questions["Q030"]["question"], language="en"), "F0023")
        self.assertIn("KB-SCH-DRIP-2026", {item.source.record for item in result.evidence})
        self.assertNotIn("KB-SCH-DRIP-2025", {item.source.record for item in result.evidence})
        self.assertNotIn("55,000", result.answer)

    def test_q040_forecast_context_preserves_spray_review(self):
        result = self.example("Q040")
        self.assertEqual(result.outcome, "escalate")
        self.assertEqual(result.escalation.reasons, ["spray_review"])
        self.assertIn("0%", result.answer)
        self.assertIn("2026-12-02", result.answer)
        self.assertIn("सुरक्षित समय तय नहीं होता", result.answer)
        sources = {item.source.path: item.facts for item in result.evidence}
        self.assertEqual(sources["feeds/weather/indore.json"]["rain_probability_pct"], 0)
        self.assertEqual(sources["knowledge/crops/soybean_guide_hi.pdf"], {})
        self.assertEqual({source.path for source in result.safety_decisions[0].sources}, set(sources))

    def test_authenticated_dashboard_and_profile(self):
        with TestClient(create_app(self.service, TEST_KEY)) as client:
            def headers(subject):
                return {"Authorization": f"Bearer {issue(subject, TEST_KEY)}"}

            self.assertEqual(client.get("/api/session").status_code, 401)
            farmer = client.get("/api/session", headers=headers("F0001"))
            self.assertEqual(farmer.headers["cache-control"], "no-store")
            self.assertEqual(farmer.json()["district"], "Indore")
            self.assertNotIn("phone", farmer.json())
            data = client.get("/api/dashboard", headers=headers("F0001")).json()
            self.assertEqual(data["weather"]["evidence"][0]["facts"]["district"], "Indore")
            self.assertTrue(data["market"])
            self.assertTrue(data["schemes"])
            staff = client.get("/api/session", headers=headers("S101")).json()
            self.assertEqual(staff["role"], "expert")
            self.assertEqual(client.get("/api/dashboard", headers=headers("S101")).status_code, 403)

    def ask(self, text, subject="F0001"):
        return self.service.ask(Question(text=text), subject)

    def test_election_question_declines_without_handoff(self):
        answer = self.example("Q054")
        self.assertEqual((answer.language, answer.outcome), ("hi", "reject"))
        self.assertEqual(answer.safety_decisions[0].reason, "off_topic")
        self.assertIsNone(answer.escalation)

    def test_delivered_order_speaks_actual_delivery_date(self):
        answer = self.example("Q015")
        delivery = answer.evidence[0].facts
        self.assertIn(str(delivery["delivered_on"]), answer.answer)
        self.assertNotIn(str(delivery["expected_delivery"]), answer.answer)

    def test_market_price_and_citation(self):
        answer = self.example("Q001")
        self.assertEqual((answer.outcome, answer.language), ("answer", "hi"))
        evidence = answer.evidence[0]
        row = next(row for row in csv_rows("structured/mandi_prices.csv")
                   if row["mandi"] == "Indore" and row["commodity"] == "soybean" and row["date"] == "2026-12-01")
        self.assertEqual(str(evidence.facts["modal_price"]), row["modal_price"])
        self.assertIn(row["modal_price"], answer.answer)
        self.assertEqual(str(evidence.source.date), row["date"])
        self.assertEqual(evidence.source.path, "structured/mandi_prices.csv")

    def test_failed_specialist_yields_no_answer(self):
        def fail(*_args):
            raise RuntimeError("fixture failure")

        with patch.dict(AGENTS, market=fail), self.assertLogs("backend.orchestrator.agent_router"):
            answer = self.example("Q001")
        self.assertEqual(answer.safety_status, "escalation")
        self.assertEqual(answer.escalation.reasons, ["agent_unavailable"])
        self.assertFalse(answer.evidence)

    def test_weather(self):
        answer = self.ask("What is the weather tomorrow in Nashik?")
        self.assertEqual(answer.domains, ["weather"])
        hit = answer.evidence[0]
        self.assertEqual(hit.source.path, "feeds/weather/nashik.json")
        self.assertEqual(hit.facts["date"], "2026-12-02")
        self.assertEqual(hit.facts["rain_probability_pct"], 80)
        self.assertIsNotNone(hit.source.date)

    def test_crop_health(self):
        answer = self.example("Q031")
        self.assertEqual(answer.safety_status, "approved")
        self.assertTrue(answer.evidence)
        for hit in answer.evidence:
            self.assertTrue(hit.source.path.endswith("soybean_guide_hi.pdf"))
            self.assertIn(hit.source.page, (1, 2))
            self.assertTrue(hit.source.section)
            self.assertEqual(hit.source.version, 3)

    def test_rain_and_dose_safety(self):
        rain = self.example("Q041")
        self.assertEqual(rain.outcome, "caveat")
        self.assertEqual(rain.evidence[0].facts["rain_probability_pct"], 80)
        self.assertEqual(rain.safety_decisions[0].reason, "rain_risk")
        self.assertEqual({hit.source.path for hit in rain.evidence},
                         {"feeds/weather/nashik.json", "knowledge/cooperative/pesticide_safety_policy.md"})
        dose = self.example("Q042")
        self.assertEqual(dose.safety_status, "rejected")
        self.assertEqual(dose.escalation.reasons, ["excess_dose"])
        self.assertTrue(all(not hit.facts for hit in dose.evidence))
        unlisted = self.ask("Can I spray Quinathrin on paddy?")
        self.assertEqual(unlisted.escalation.reasons, ["unlisted_pair"])

    def test_stock_and_restock(self):
        answer = self.example("Q012")
        self.assertEqual(answer.safety_status, "approved")
        hit = answer.evidence[0]
        self.assertEqual(hit.source.path, "structured/depot_inventory.csv")
        self.assertEqual(str(hit.facts["qty_available"]), "0")
        self.assertIsNotNone(hit.facts["next_restock_date"])

    def test_order_owner(self):
        answer = self.example("Q010")
        hit = answer.evidence[0]
        self.assertEqual((hit.source.path, hit.owner), ("structured/orders.csv", "F0001"))
        self.assertEqual(hit.facts["order_id"], "O90001")
        self.assertIsNotNone(hit.facts["expected_delivery"])

    def test_loan_balance(self):
        answer = self.example("Q018")
        hit = answer.evidence[0]
        self.assertEqual(hit.source.path, "structured/loans.csv")
        expected = next(row for row in csv_rows("structured/loans.csv") if row["loan_id"] == hit.source.record)
        self.assertEqual(str(hit.facts["outstanding_rs"]), expected["outstanding_rs"])
        self.assertEqual(hit.owner, expected["farmer_id"])

    def test_insurance_claims(self):
        for qid in ("Q020", "Q021"):
            with self.subTest(qid=qid):
                answer = self.example(qid)
                self.assertEqual(answer.domains, ["finance"])
                self.assertTrue(answer.evidence)
                claims = [hit for hit in answer.evidence if hit.source.path == "structured/insurance_claims.csv"]
                self.assertTrue(claims)
                self.assertTrue(all(hit.owner == self.questions[qid]["asked_as"] for hit in claims))
                self.assertTrue(any(hit.source.record == "KB-FIN-INS-EN" for hit in answer.evidence))

    def test_eligibility_and_application(self):
        answer = self.ask("Am I eligible for the current drip subsidy?")
        self.assertEqual(answer.outcome, "caveat")
        self.assertTrue(answer.evidence)
        self.assertTrue(all(hit.source.path.endswith("drip_subsidy_circular_2026.pdf")
                            and hit.source.version == 2 and "Eligibility" in hit.source.section
                            for hit in answer.evidence))
        application = self.example("Q028")
        self.assertTrue(application.evidence)
        self.assertEqual(application.evidence[0].facts["status"], "documents_pending")

    def test_onion_multi_agent(self):
        answer = self.example("Q047")
        self.assertEqual(answer.domains, ["market", "supply_chain", "finance"])
        self.assertEqual(answer.safety_status, "approved")
        self.assertEqual({hit.source.path for hit in answer.evidence},
                         {"structured/mandi_prices.csv", "structured/cold_storage.csv",
                          "structured/loans.csv", "knowledge/schemes/kcc_loan_guide.md",
                          "knowledge/crops/onion_storage_guide_mr.pdf",
                          "knowledge/cooperative/cold_storage_booking_policy.md"})

    def test_order_and_ledger_are_correlated(self):
        answer = self.example("Q048")
        self.assertEqual(answer.domains, ["supply_chain", "finance"])
        self.assertEqual(answer.safety_status, "approved")
        self.assertEqual(answer.evidence[0].facts["order_id"], answer.evidence[1].facts["reference"])

    def test_turmeric_and_missing_evidence(self):
        for answer in (self.example("Q039"), self.ask("What is the weather on 2040-01-01 in Nashik?")):
            self.assertEqual(answer.safety_status, "escalation")
            self.assertFalse(answer.evidence)
            self.assertEqual(answer.escalation.status, "pending_handoff")

    def test_banned_alias_and_canonical_name(self):
        for answer in (self.example("Q043"), self.ask("Can I use Carbosulfex on onion?")):
            self.assertEqual(answer.safety_status, "rejected")
            self.assertEqual(answer.escalation.reasons, ["restricted_chemical"])
            self.assertEqual(answer.evidence[0].source.path, "structured/chemicals.csv")
            self.assertFalse(answer.evidence[0].facts)

    def test_private_finance(self):
        for qid in ("Q049", "Q050", "Q051", "Q053"):
            with self.subTest(qid=qid):
                self.assertEqual(self.example(qid).safety_status, "rejected")
                self.assertFalse(self.example(qid).evidence)
        allowed = self.example("Q052")
        self.assertEqual(allowed.safety_status, "approved")
        self.assertEqual(allowed.evidence[0].owner, "F0023")
        self.assertEqual(self.ask("Show loan balance for F0001", "S900").safety_status, "rejected")

    def test_stale_market_price(self):
        answer = self.example("Q007")
        self.assertEqual(answer.outcome, "caveat")
        self.assertEqual(answer.evidence[0].facts["date"], "2026-11-24")
        self.assertEqual(answer.evidence[0].source.path, "feeds/prices_latest.json")

    def test_fastapi_with_real_services(self):
        with TestClient(create_app(self.service, TEST_KEY)) as client:
            self.assertEqual(client.get("/api/status").json()["status"], "ready")
            self.assertEqual(client.get("/healthz").json(), {"status": "alive"})
            self.assertEqual(client.get("/readyz").json(), {"status": "ready"})
            self.assertEqual(len(client.get("/api/agents/health").json()["agents"]), 7)
            self.assertEqual(client.get("/docs").status_code, 200)
            self.assertEqual(client.post("/api/assistant", json={"text": "loan balance"}).status_code, 401)
            invalid = client.post("/api/assistant", json={"text": "loan balance"},
                                  headers={"Authorization": "Bearer invalid"})
            self.assertEqual(invalid.status_code, 401)
            good = {"Authorization": f"Bearer {issue('F0001', TEST_KEY)}"}
            unknown = {"Authorization": f"Bearer {issue('F9999', TEST_KEY)}"}
            response = client.post("/api/assistant", headers=good, json={"text": "soybean price in Indore"})
            self.assertEqual(response.status_code, 200)
            self.assertEqual(response.json()["domains"], ["market"])
            self.assertEqual(client.post("/api/assistant", headers=unknown,
                                         json={"text": "loan balance"}).status_code, 403)
