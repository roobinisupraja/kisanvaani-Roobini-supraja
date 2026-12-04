"""Run the supplied evaluation cases against FastAPI and local PostgreSQL/Qdrant.

Use a synthetic evaluation database with owner access for fixture cleanup.
The report contains synthetic private answers. Write it to an ignored path.
"""

import csv
import json
from pathlib import Path
from time import perf_counter
from uuid import UUID

from fastapi.testclient import TestClient
from sqlalchemy import text

from backend.auth.tokens import issue
from backend.database.connection import database_engine
from backend.gateway.main import create_app
from backend.voice.language import PROVIDER_LANGUAGES
from backend.voice.providers import Transcription
from backend.voice.service import VoiceService, VoiceSettings
from tests.voice.test_voice import wav_fixture

PACK = Path("data/kisanvaani-data-pack")
PHOTOS = {
    "Q036": "leaf_clear_synthetic.jpg",
    "Q037": "leaf_too_dark.jpg",
    "Q038": "leaf_blurry.jpg",
}


def evaluate():
    class FixtureSpeech:
        transcription = None

        def transcribe(self, audio):
            return self.transcription

        def synthesize(self, answer, language_code):
            return wav_fixture()

    speech = FixtureSpeech()
    voice = VoiceService(speech, speech, VoiceSettings())
    app = create_app(voice=voice)
    cleanup = {"crop_images": set(), "escalation_tickets": set()}
    engine = database_engine()
    try:
        with (PACK / "eval/eval_questions.csv").open(encoding="utf-8", newline="") as source, TestClient(app) as client:
            for row in csv.DictReader(source):
                qid = row["qid"]
                headers = {"Authorization": "Bearer " + issue(row["asked_as"], app.state.key)}
                question = row["question"]
                language = row["language"]
                start = perf_counter()
                upload = None
                if row["input_mode"] == "voice":
                    speech.transcription = Transcription(question, PROVIDER_LANGUAGES[language], 0.99)
                    response = client.post("/api/voice/ask", headers={**headers, "Content-Type": "audio/wav"},
                                           params={"language": language}, content=wav_fixture())
                elif row["input_mode"] == "photo":
                    path = PACK / "images/quality_tests" / PHOTOS[qid]
                    response = client.post("/api/images", headers={**headers, "Content-Type": "image/jpeg"},
                                           content=path.read_bytes())
                    if response.is_success:
                        upload = response.json()
                        image_id = UUID(upload["image_id"])
                        cleanup["crop_images"].add(image_id)
                        response = client.post(f"/api/images/{image_id}/analyze", headers=headers, json={
                            "question": question.split("]", 1)[1].strip(), "language": language,
                            "crop": "soybean" if qid == "Q036" else None,
                        })
                else:
                    response = client.post("/api/assistant", headers=headers,
                                           json={"text": question, "language": language})
                result = response.json()
                answer = result.get("assistant") or (result if "outcome" in result else {})
                if ticket_id := (answer.get("escalation") or {}).get("ticket_id"):
                    cleanup["escalation_tickets"].add(UUID(ticket_id))
                result.pop("audio", None)
                yield dict(row, http=response.status_code, elapsed_ms=round((perf_counter() - start) * 1000, 1),
                           audio_status=result.get("audio_status"), upload_quality=upload and upload["quality"],
                           result=answer or result)
    finally:
        try:
            with engine.begin() as connection:
                for table, field in (("crop_images", "image_id"), ("escalation_tickets", "ticket_id")):
                    for identifier in cleanup[table]:
                        connection.execute(text(f"DELETE FROM public.{table} WHERE {field} = :id"),
                                           {"id": identifier})
        finally:
            engine.dispose()


if __name__ == "__main__":
    import argparse

    cli = argparse.ArgumentParser(description=__doc__)
    cli.add_argument("output", type=Path, help="Path for the local JSON report")
    args = cli.parse_args()
    results = list(evaluate())
    args.output.write_text(json.dumps(results, indent=2, ensure_ascii=False), encoding="utf-8")
    print(f"Executed {len(results)} cases")
