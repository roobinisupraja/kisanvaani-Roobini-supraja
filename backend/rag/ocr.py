"""Tesseract OCR for image-only PDF pages."""

import os
import subprocess
from pathlib import Path

TESSERACT_LANGUAGES = {"en": "eng", "hi": "hin", "mr": "mar", "ta": "tam", "te": "tel"}
OCR_DPI = 300


def recognize(png: bytes, language: str) -> str:
    """Read a PNG using the configured Tesseract language pack."""
    code = TESSERACT_LANGUAGES[language]
    wasm_module = os.getenv("TESSERACT_JS_MODULE")
    if wasm_module:
        command = ["node", str(Path(__file__).with_name("tesseract_worker.cjs")), code, str(OCR_DPI)]
    else:
        command = [os.getenv("TESSERACT_CMD", "tesseract"), "stdin", "stdout",
                   "-l", code, "--dpi", str(OCR_DPI), "--psm", "3"]
    try:
        result = subprocess.run(command, input=png, capture_output=True, timeout=120, check=True)
    except FileNotFoundError as exc:
        raise RuntimeError("OCR executable unavailable. Install Tesseract or configure its path.") from exc
    except (subprocess.CalledProcessError, subprocess.TimeoutExpired) as exc:
        raise RuntimeError(f"Tesseract OCR failed. Check the runtime and '{code}' language pack.") from exc
    return result.stdout.decode("utf-8")
