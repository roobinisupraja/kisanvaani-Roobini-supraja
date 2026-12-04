"""Discover knowledge documents and extract citation-ready sections."""

import csv
import re
import unicodedata
from dataclasses import dataclass
from datetime import date
from pathlib import Path

import yaml

from backend.rag.docx_extractor import extract_docx
from backend.rag.pdf_extractor import extract_pdf

PACK_ROOT = Path(__file__).resolve().parents[2] / "data/kisanvaani-data-pack"
LANGUAGES = {"en", "hi", "mr", "te", "ta"}
FORMATS = {"pdf": ".pdf", "scanned_pdf": ".pdf", "docx": ".docx", "md": ".md"}


@dataclass(frozen=True)
class Document:
    path: str
    doc_id: str
    title: str
    format: str
    language: str
    domains: tuple[str, ...]
    states: tuple[str, ...]
    crop: str
    version: int
    effective_from: date
    supersedes: str
    superseded_by: str
    publisher: str

    @property
    def filename(self) -> str:
        return Path(self.path).name


@dataclass(frozen=True)
class Section:
    document: Document
    title: str
    page: int | None
    text: str
    method: str


def clean_text(text: str) -> str:
    normalized = unicodedata.normalize("NFC", text).replace("\r\n", "\n").replace("\r", "\n")
    lines = [" ".join(line.split()) for line in normalized.split("\n")]
    return re.sub(r"\n{3,}", "\n\n", "\n".join(lines)).strip()


def identify_language(text: str, declared: str) -> str:
    """Identify the dominant script, using manifest metadata for Hindi vs Marathi."""
    ranges = {
        "devanagari": r"[\u0900-\u097f]",
        "ta": r"[\u0b80-\u0bff]",
        "te": r"[\u0c00-\u0c7f]",
        "en": r"[A-Za-z]",
    }
    counts = {key: len(re.findall(pattern, text)) for key, pattern in ranges.items()}
    script = max(counts, key=counts.get)
    if script == "devanagari":
        return declared if declared in {"hi", "mr"} else "und"
    return script if counts[script] else "und"


def read_manifest(root: Path = PACK_ROOT) -> list[Document]:
    """Validate manifest coverage, paths and reciprocal version references."""
    root = root.resolve()
    with (root / "knowledge/manifest.csv").open(encoding="utf-8-sig", newline="") as stream:
        documents = [
            Document(row["path"], row["doc_id"], row["title"], row["format"], row["language"],
                     tuple(row["domain"].split("|")), tuple(row["state"].split("|")), row["crop"],
                     int(row["version"]), date.fromisoformat(row["effective_from"]),
                     row["supersedes"], row["superseded_by"], row["publisher"])
            for row in csv.DictReader(stream)
        ]
    discovered = {file.relative_to(root).as_posix() for file in (root / "knowledge").rglob("*")
                  if file.is_file() and file.suffix.lower() in FORMATS.values()}
    by_id = {doc.doc_id: doc for doc in documents}
    if len(by_id) != len(documents) or len(discovered) != len(documents):
        raise ValueError("Manifest counts or unique document IDs do not match discovered files")
    if discovered != {doc.path for doc in documents}:
        raise ValueError("Manifest paths do not match discovered knowledge files")
    for doc in documents:
        source = (root / doc.path).resolve()
        if not source.is_relative_to(root / "knowledge"):
            raise ValueError(f"{doc.doc_id}: knowledge path escapes the pack")
        if FORMATS.get(doc.format) != source.suffix.lower() or doc.language not in LANGUAGES:
            raise ValueError(f"{doc.doc_id}: invalid format or language")
        if doc.supersedes:
            previous = by_id.get(doc.supersedes)
            if (previous is None or previous.superseded_by != doc.doc_id
                    or previous.version >= doc.version or previous.effective_from >= doc.effective_from):
                raise ValueError(f"{doc.doc_id}: invalid supersedes relationship")
        if doc.superseded_by and (doc.superseded_by not in by_id
                                   or by_id[doc.superseded_by].supersedes != doc.doc_id):
            raise ValueError(f"{doc.doc_id}: invalid successor")
    return documents


def extract_markdown(path: Path, document: Document):
    raw = path.read_text(encoding="utf-8-sig")
    if raw.startswith("---\n"):
        front, separator, raw = raw[4:].partition("\n---\n")
        if not separator:
            raise ValueError(f"{path.name}: unclosed Markdown front matter")
        fields = yaml.safe_load(front)
        if not isinstance(fields, dict):
            raise ValueError(f"{path.name}: Markdown front matter must be a mapping")
        for name in ("doc_id", "language", "version", "effective_from"):
            if str(fields.get(name)) != str(getattr(document, name)):
                raise ValueError(f"{path.name}: front matter disagrees with manifest on {name}")
    title = document.title
    paragraphs = []
    for line in raw.splitlines():
        heading = re.match(r"^#{1,6}\s+(.+)$", line)
        if heading:
            if paragraphs:
                yield title, None, "\n".join(paragraphs), "markdown"
                paragraphs.clear()
            title = heading[1].strip()
        else:
            paragraphs.append(line)
    if paragraphs:
        yield title, None, "\n".join(paragraphs), "markdown"


def load_document(root: Path, document: Document) -> list[Section]:
    path = root / document.path
    if document.format == "md":
        extracted = extract_markdown(path, document)
    elif document.format == "docx":
        extracted = extract_docx(path, document.title)
    else:
        extracted = extract_pdf(path, document.title, document.language, document.format == "scanned_pdf")
    sections = []
    for title, page, text, method in extracted:
        cleaned = clean_text(text)
        if cleaned:
            sections.append(Section(document, clean_text(title), page, cleaned, method))
    if not sections:
        raise ValueError(f"{document.path}: no content extracted")
    actual = identify_language(" ".join(section.text for section in sections), document.language)
    if actual != document.language:
        raise ValueError(f"{document.path}: extraction script indicates {actual}, expected {document.language}")
    return sections
