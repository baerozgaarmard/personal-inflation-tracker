"""OCR wrapper. Prefers the tesseract binary; falls back to RapidOCR
(ONNX, pip-installed) when tesseract is absent. Reports which engine is
in use; never fakes text."""
from __future__ import annotations

import shutil
import subprocess

_rapid_engine = None


def ocr_engine() -> str | None:
    if shutil.which("tesseract"):
        return "tesseract"
    try:
        import rapidocr_onnxruntime  # noqa: F401

        return "rapidocr"
    except ImportError:
        return None


def ocr_available() -> bool:
    return ocr_engine() is not None


def _ocr_tesseract(path: str) -> str:
    proc = subprocess.run(
        ["tesseract", path, "stdout", "--psm", "6"],
        capture_output=True,
        text=True,
        timeout=120,
    )
    if proc.returncode != 0:
        raise RuntimeError(f"tesseract failed: {proc.stderr.strip()[:300]}")
    return proc.stdout


def _ocr_rapid(path: str) -> str:
    global _rapid_engine
    if _rapid_engine is None:
        from rapidocr_onnxruntime import RapidOCR

        _rapid_engine = RapidOCR()  # downloads ONNX models on first use
    result, _ = _rapid_engine(path)
    if not result:
        return ""
    return "\n".join(str(line[1]) for line in result)


def ocr_image(path: str) -> str:
    """Run OCR on an image file, return raw text. Raises RuntimeError if no
    OCR engine is available or the engine fails."""
    engine = ocr_engine()
    if engine == "tesseract":
        return _ocr_tesseract(path)
    if engine == "rapidocr":
        return _ocr_rapid(path)
    raise RuntimeError(
        "no OCR engine available — install tesseract-ocr or "
        "rapidocr-onnxruntime, or use manual item entry instead"
    )
