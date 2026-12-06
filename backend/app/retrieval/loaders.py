import csv
import io
import re
from pathlib import Path
from pypdf import PdfReader


def pages(name: str, raw: bytes) -> list[tuple[int, str]]:
    ext = Path(name).suffix.lower()
    if ext == ".pdf":
        try:
            return [(i, p.extract_text() or "") for i, p in enumerate(PdfReader(io.BytesIO(raw)).pages, 1)]
        except Exception as exc:
            raise ValueError("Unreadable PDF") from exc
    body = raw.decode("utf-8-sig")
    if ext == ".txt":
        return [(1, body)]
    if ext == ".csv":
        return [
            (i, r.get("review_comment_message", ""))
            for i, r in enumerate(csv.DictReader(io.StringIO(body)), 1)
        ]
    raise ValueError("Choose a PDF, UTF-8 text, or review CSV")


def chunks(body: str, strategy: str, size: int = 100, overlap: int = 15) -> list[str]:
    if not 0 <= overlap < size or strategy not in {"semantic", "fixed"}:
        raise ValueError("Invalid chunk configuration")
    parts = re.split(r"\n\s*\n", body) if strategy == "semantic" else [body]
    result = []
    for part in parts:
        words = part.split()
        for start in range(0, len(words), size - overlap):
            result.append(" ".join(words[start : start + size]))
            if start + size >= len(words):
                break
    return result
