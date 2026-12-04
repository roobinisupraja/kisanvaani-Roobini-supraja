"""Extract DOCX headings, paragraphs and tables in document order."""

from pathlib import Path

from docx import Document
from docx.text.paragraph import Paragraph


def extract_docx(path: Path, title: str):
    """Yield sections without assigning page numbers to reflowable content."""
    section = title
    body = []
    for item in Document(path).iter_inner_content():
        if isinstance(item, Paragraph):
            text = item.text.strip()
            if not text:
                continue
            if item.style.name.startswith("Heading") or item.style.name == "Title":
                if body:
                    yield section, None, "\n\n".join(body), "docx"
                    body.clear()
                section = text
            else:
                body.append(text)
        else:
            body.extend(" | ".join(cell.text.strip() for cell in row.cells) for row in item.rows)
    if body:
        yield section, None, "\n\n".join(body), "docx"
