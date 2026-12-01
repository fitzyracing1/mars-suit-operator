"""Offline retrieval over the cited knowledge notes."""

from __future__ import annotations

import re
from dataclasses import dataclass
from pathlib import Path
from typing import List, Optional

NOTES_DIR = Path(__file__).resolve().parent / "notes"
_FRONT_RE = re.compile(r"^---\n(.*?)\n---\n(.*)$", re.S)
_TOKEN_RE = re.compile(r"[a-z0-9]+")


@dataclass(frozen=True)
class NoteHit:
    id: str
    title: str
    source_name: str
    source_url: str
    passage: str
    score: float


def _parse_note(path: Path) -> dict:
    text = path.read_text(encoding="utf-8")
    match = _FRONT_RE.match(text)
    meta: dict = {"id": path.stem, "title": path.stem, "source_name": "", "source_url": ""}
    body = text
    if match:
        for line in match.group(1).splitlines():
            if ":" in line:
                key, value = line.split(":", 1)
                meta[key.strip()] = value.strip().strip('"')
        body = match.group(2).strip()
    meta["body"] = body
    meta["path"] = str(path)
    return meta


def load_notes() -> List[dict]:
    if not NOTES_DIR.is_dir():
        return []
    return [_parse_note(p) for p in sorted(NOTES_DIR.glob("*.md"))]


def _tokens(text: str) -> List[str]:
    return _TOKEN_RE.findall(text.lower())


def retrieve(question: str, limit: int = 5, notes: Optional[List[dict]] = None) -> List[NoteHit]:
    """Return the best-matching passages, each with its source citation."""
    if not question or not question.strip():
        return []
    q = set(_tokens(question))
    if not q:
        return []
    hits: List[NoteHit] = []
    for note in notes if notes is not None else load_notes():
        words = _tokens(note["title"] + " " + note["body"])
        if not words:
            continue
        overlap = q.intersection(words)
        # Prefer rarer hits slightly by using overlap / question size.
        score = len(overlap) / len(q)
        if "co2" in q and "co2" in words:
            score += 0.2
        if score <= 0:
            continue
        # Passage: first two paragraphs, or the whole short note.
        parts = [p.strip() for p in re.split(r"\n\s*\n", note["body"]) if p.strip()]
        passage = " ".join(parts[:4]) if parts else note["body"]
        hits.append(
            NoteHit(
                id=note.get("id", ""),
                title=note.get("title", ""),
                source_name=note.get("source_name", ""),
                source_url=note.get("source_url", ""),
                passage=passage,
                score=score,
            )
        )
    hits.sort(key=lambda h: h.score, reverse=True)
    return hits[:limit]


def format_hits(hits: List[NoteHit]) -> str:
    if not hits:
        return "No matching notes. Try words like pressure, CO2, dust, or radiation."
    blocks = []
    for hit in hits:
        blocks.append(
            f"# {hit.title}\nSource: {hit.source_name}\n{hit.source_url}\n\n{hit.passage}"
        )
    return "\n\n---\n\n".join(blocks)
