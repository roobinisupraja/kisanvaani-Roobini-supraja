"""Extract page text and heading boundaries from PDFs."""

from io import BytesIO
from pathlib import Path

import pymupdf
from PIL import Image, ImageFilter

from backend.rag.ocr import OCR_DPI, recognize


def _ocr_image(page: pymupdf.Page) -> bytes:
    raster = page.get_pixmap(dpi=OCR_DPI, colorspace=pymupdf.csGRAY)
    image = Image.frombytes("L", (raster.width, raster.height), raster.samples)
    # Suppress isolated scan speckles before Tesseract segments lines and words.
    # Keep grayscale so the engine can adapt its own threshold to the page.
    image = image.filter(ImageFilter.MedianFilter(5))
    buffer = BytesIO()
    image.save(buffer, format="PNG", dpi=(OCR_DPI, OCR_DPI))
    return buffer.getvalue()


def extract_pdf(path: Path, title: str, language: str, scanned: bool):
    """Yield section, one-based page, text and extraction method."""
    section = title
    with pymupdf.open(path) as document:
        for page in document:
            number = page.number + 1
            content = page.get_text(sort=True).strip()
            if scanned or not content or content.count("\ufffd") > 5:
                text = recognize(_ocr_image(page), language).strip()
                if not text:
                    raise ValueError(f"{path.name} page {number}: OCR returned no text")
                yield section, number, text, "tesseract"
                continue

            paragraphs = []
            headings = []
            for block in page.get_text("dict", sort=True)["blocks"]:
                if block["type"] != 0:
                    continue
                lines = []
                for line in block["lines"]:
                    spans = [span for span in line["spans"] if span["text"].strip()]
                    text = "".join(span["text"] for span in spans).strip()
                    if not text:
                        continue
                    heading = (len(text) <= 100 and not text.endswith(":")
                               and all(span["flags"] & 16 for span in spans))
                    if heading:
                        if lines:
                            paragraphs.append(" ".join(lines))
                            lines.clear()
                        if paragraphs:
                            yield section, number, "\n\n".join(paragraphs), "pdf_text"
                            paragraphs.clear()
                        headings.append(text)
                    else:
                        if headings:
                            section = " ".join(headings)
                            headings.clear()
                        lines.append(text)
                if lines:
                    paragraphs.append(" ".join(lines))
            if paragraphs:
                yield section, number, "\n\n".join(paragraphs), "pdf_text"
            if headings:
                section = " ".join(headings)
