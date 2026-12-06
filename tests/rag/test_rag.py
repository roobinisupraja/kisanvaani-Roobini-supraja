"""Live Qdrant, OCR, and multilingual E5 checks using the supplied documents."""

import math
import os
import unittest
from unittest.mock import patch
from uuid import uuid4

import httpx

from backend.rag.chunker import chunk_sections
from backend.rag.document_loader import PACK_ROOT, load_document, read_manifest
from backend.rag.embeddings import HTTPEmbedder, embedding_from_environment
from backend.rag.rag_pipeline import ingest_knowledge, retrieve_context
from backend.rag.retriever import Retriever
from backend.rag.vector_store import VectorStore


class EmbeddingProviderTests(unittest.TestCase):
    def test_http_contract_and_response_validation(self):
        embedder = HTTPEmbedder("http://localhost:8080/v1/embeddings", "example", 2, None)
        request = httpx.Request("POST", embedder.endpoint)
        response = httpx.Response(200, request=request, json={
            "data": [{"index": 1, "embedding": [0, 3]}, {"index": 0, "embedding": [2, 0]}],
        })
        with patch("backend.rag.embeddings.httpx.post", return_value=response) as post:
            self.assertEqual(embedder.encode(["first", "second"]), [[1, 0], [0, 1]])
            self.assertEqual(post.call_args.kwargs["json"], {"model": "example", "input": ["first", "second"]})
            with self.assertRaises(RuntimeError):
                embedder.encode(["only one"])


@unittest.skipUnless(os.getenv("RUN_RAG_TESTS") == "1", "requires configured Qdrant, OCR and E5")
class KnowledgeIntegrationTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.store = VectorStore.from_environment()
        cls.store.collection = f"kt_{uuid4().hex[:10]}"
        cls.addClassCleanup(cls.store.close)

        def delete_collection():
            if cls.store.client.collection_exists(cls.store.collection):
                cls.store.client.delete_collection(cls.store.collection)

        cls.addClassCleanup(delete_collection)
        cls.docs = {doc.doc_id: doc for doc in read_manifest()}
        cls.embedder = embedding_from_environment()
        cls.report = ingest_knowledge(cls.store, cls.embedder)
        cls.retriever = Retriever(cls.store, cls.embedder)

    def sections(self, doc_id):
        return load_document(PACK_ROOT, self.docs[doc_id])

    def test_manifest_and_vector_insertion(self):
        self.assertEqual(len(self.docs), 12)
        self.assertEqual(len(self.report["documents"]), 12)
        self.assertEqual(self.report["inserted"], self.report["stored"])
        self.assertEqual(self.report["stored"], self.store.client.count(self.store.collection, exact=True).count)
        indexed = {point.payload["doc_id"] for point in self.store.payloads()}
        self.assertEqual(indexed, set(self.docs))
        self.assertEqual(sum(doc["active"] for doc in self.report["documents"]), 11)

    def test_pdf_and_citation_pages(self):
        pdf = self.sections("KB-CROP-SOY-HI")
        self.assertEqual({section.page for section in pdf}, {1, 2})
        self.assertTrue(all(section.method == "pdf_text" for section in pdf))
        self.assertTrue(any("Yellow Mosaic" in section.title for section in pdf))
        self.assertTrue(any("100 मिमी" in section.text for section in pdf))

    def test_scanned_pdf_ocr(self):
        scanned = self.sections("KB-SCH-DRIP-2025")
        self.assertEqual({section.page for section in scanned}, {1})
        self.assertEqual({section.method for section in scanned}, {"tesseract"})
        body = " ".join(section.text for section in scanned)
        self.assertIn("2025/DRIP/07", body)
        self.assertIn("cooperative office", body.lower())

    def test_denoised_scan_preserves_process_text_and_citation(self):
        document = self.docs["KB-SCH-DRIP-2025"]
        sections = self.sections(document.doc_id)
        paragraph = (
            "Apply through the cooperative office. The field officer inspects the field. "
            "Subsidy is paid to the bank account after the system is installed and checked."
        )
        self.assertIn(paragraph, " ".join(" ".join(section.text.split()) for section in sections))
        matches = [point.payload for point in self.store.payloads()
                   if point.payload["doc_id"] == document.doc_id
                   and "Apply through the cooperative office." in " ".join(point.payload["text"].split())]
        self.assertTrue(matches, "The recovered sentence must be indexed with its citation")
        for payload in matches:
            self.assertEqual((payload["path"], payload["page"], payload["method"]),
                             (document.path, 1, "tesseract"))
            self.assertEqual(payload["section"], document.title)

    def test_docx_and_markdown(self):
        docx = self.sections("KB-FIN-INS-EN")
        self.assertTrue(any("Report a loss" in section.title for section in docx))
        self.assertTrue(all(section.page is None and section.method == "docx" for section in docx))
        markdown = self.sections("KB-FIN-KCC-EN")
        self.assertTrue(any("Due dates" in section.title for section in markdown))
        self.assertTrue(all(section.page is None and section.method == "markdown" for section in markdown))

    def test_chunk_boundaries_and_duplicate_detection(self):
        sections = self.sections("KB-CROP-COT-EN")
        chunks = chunk_sections(sections, size=320, overlap=70)
        self.assertEqual(chunks, chunk_sections(sections + sections, size=320, overlap=70))
        self.assertTrue(all(0 < len(chunk.text) <= 320 for chunk in chunks))
        self.assertTrue(all(chunk.text in chunk.section.text for chunk in chunks))
        self.assertTrue(any("bollworm" in chunk.section.title.lower() for chunk in chunks))
        for left, right in zip(chunks, chunks[1:]):
            if left.section == right.section:
                self.assertTrue(any(left.text.endswith(right.text[:size])
                                    for size in range(5, min(len(right.text), 70) + 1)))

    def test_e5_vectors(self):
        sentences = ["crop insurance claim", "फसल बीमा दावा", "பயிர் காப்பீடு", "పంట బీమా", "पीक विमा"]
        vectors = self.embedder.encode(sentences, query=True)
        self.assertEqual(len(vectors), len(sentences))
        for vector in vectors:
            self.assertEqual(len(vector), 384)
            self.assertTrue(all(math.isfinite(value) for value in vector))
            self.assertAlmostEqual(math.sqrt(sum(x * x for x in vector)), 1, places=5)
        self.assertNotEqual(vectors[0], self.embedder.encode(sentences[:1])[0])

    def test_cross_language_retrieval(self):
        questions = (
            "फसल बीमा में नुकसान की सूचना कैसे दें?",
            "पीक विम्यासाठी नुकसानीची माहिती कशी द्यावी?",
            "பயிர் காப்பீட்டில் பயிர் சேதத்தை எவ்வாறு தெரிவிப்பது?",
            "పంట బీమా కోసం పంట నష్టాన్ని ఎలా నివేదించాలి?",
        )
        for question in questions:
            with self.subTest(question=question):
                result = retrieve_context(self.retriever, question, domain="finance", limit=1)
                self.assertTrue(result.sufficient_evidence)
                self.assertEqual(result.evidence[0].citation.document_id, "KB-FIN-INS-EN")
                self.assertEqual(result.evidence[0].citation.language, "en")
        for question, crop, language in (
            ("How do I store onions after harvest in Nashik?", "onion", "mr"),
            ("What are the symptoms of yellow mosaic in soybean?", "soybean", "hi"),
        ):
            with self.subTest(language=language):
                result = retrieve_context(self.retriever, question, crop=crop, limit=1)
                self.assertTrue(result.sufficient_evidence)
                self.assertEqual(result.evidence[0].citation.language, language)
                self.assertEqual(result.evidence[0].citation.page, 1)

    def test_version_filter_and_traceability(self):
        question = "What is the current drip and sprinkler subsidy policy?"
        evidence = self.retriever.retrieve(question, domain="schemes")
        self.assertTrue(evidence)
        self.assertEqual({item.citation.document_id for item in evidence}, {"KB-SCH-DRIP-2026"})
        for item in evidence:
            cite = item.citation
            self.assertEqual((cite.page, cite.version, cite.effective_from), (1, 2, "2026-10-01"))
            self.assertTrue(cite.active)
            source = self.docs[cite.document_id]
            self.assertEqual(cite.path, source.path)
            self.assertEqual(cite.filename, source.filename)
            self.assertTrue(any(section.title == cite.section and item.text in section.text
                                for section in self.sections(cite.document_id)))
        filters = {"domain": "schemes", "doc_id": "KB-SCH-DRIP-2025"}
        self.assertFalse(self.retriever.retrieve(question, **filters))
        archived = self.retriever.retrieve(question, audit=True, **filters)
        self.assertTrue(archived)
        self.assertTrue(all(item.citation.method == "tesseract" and item.citation.version == 1
                            and item.citation.page == 1 and not item.citation.active for item in archived))

    def test_missing_evidence(self):
        for question, filters in (
            ("What causes leaf spot in turmeric?", {"domain": "crop_health", "crop": "turmeric"}),
            ("Who won the FIFA World Cup?", {}),
            ("...?", {}),
        ):
            with self.subTest(question=question):
                result = retrieve_context(self.retriever, question, **filters)
                self.assertFalse(result.sufficient_evidence)
                self.assertEqual(result.evidence, [])

    def test_reingestion_and_replacement(self):
        original_ids = {point.id for point in self.store.payloads()}
        repeat = ingest_knowledge(self.store, self.embedder)
        self.assertEqual(repeat["inserted"], 0)
        self.assertEqual(repeat["removed"], 0)
        self.assertEqual(repeat["unchanged"], len(original_ids))
        updated = ingest_knowledge(self.store, self.embedder, chunk_size=460, overlap=70)
        updated_ids = {point.id for point in self.store.payloads()}
        self.assertEqual(updated["inserted"], len(updated_ids - original_ids))
        self.assertEqual(updated["removed"], len(original_ids - updated_ids))
        self.assertGreater(updated["removed"], 0)
        restored = ingest_knowledge(self.store, self.embedder)
        self.assertEqual({point.id for point in self.store.payloads()}, original_ids)
        self.assertEqual(restored["stored"], len(original_ids))
