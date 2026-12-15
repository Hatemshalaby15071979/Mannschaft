"""Real sentences from the lessons where a dictionary word occurs.

Derived at read time from `content/lessons/*.lesson.json`: every segment with
text and every glossary example sentence is searched for the entry's head word
(whole word, case-insensitive; multi-word phrases as a phrase). Nothing is
copied into the seed and nothing is invented — the lesson stays the source.
"""

from __future__ import annotations

import json
import re
from pathlib import Path

_TOKEN_RE = re.compile(r"[A-Za-zÄÖÜäöüß]+(?:-[A-Za-zÄÖÜäöüß]+)*")

# (lessons_dir, file signature) -> sentences
_cache: dict[str, tuple[tuple, list[dict]]] = {}


def search_term(entry: dict) -> str | None:
    """The word or phrase to look for in the lessons.

    A noun is looked up by its head noun ("das Standup" → "Standup"), a verb by
    its infinitive ("abhängen von" → "abhängen"), a multi-word phrase as the whole
    phrase, and everything else by its last token.
    """
    de = str(entry.get("de") or "").strip()
    pos = str(entry.get("pos") or "").strip()
    parts = _TOKEN_RE.findall(de)
    if not parts:
        return None
    if pos == "phrase" and len(parts) > 1:
        return " ".join(parts)
    if pos == "noun":
        return parts[-1]
    if pos == "verb":
        return parts[0]
    return parts[-1]


def _pattern(term: str) -> re.Pattern[str]:
    pieces = [re.escape(piece) for piece in term.split()]
    body = r"\s+".join(pieces)
    return re.compile(rf"(?<!\w){body}(?!\w)", re.IGNORECASE)


def _lesson_sentences(lessons_dir: Path) -> list[dict]:
    directory = Path(lessons_dir)
    paths = sorted(directory.glob("*.lesson.json"))
    signature = tuple((path.name, path.stat().st_mtime_ns) for path in paths)
    cached = _cache.get(str(directory))
    if cached is not None and cached[0] == signature:
        return cached[1]

    sentences: list[dict] = []
    for path in paths:
        try:
            lesson = json.loads(path.read_text(encoding="utf-8"))
        except (OSError, json.JSONDecodeError):
            continue
        lesson_id = str(lesson.get("id") or path.stem.replace(".lesson", ""))
        for segment in lesson.get("segments") or []:
            text = str(segment.get("text") or "").strip()
            if not text:
                continue
            sentences.append(
                {
                    "lesson_id": lesson_id,
                    "segment_id": str(segment.get("id") or ""),
                    "text": text,
                    "translation": str(segment.get("translation") or "").strip(),
                }
            )
        for entry in lesson.get("glossary") or []:
            text = str(entry.get("example_de") or "").strip()
            if not text:
                continue
            sentences.append(
                {
                    "lesson_id": lesson_id,
                    "segment_id": "glossary",
                    "text": text,
                    "translation": str(entry.get("example_en") or "").strip(),
                }
            )
    _cache[str(directory)] = (signature, sentences)
    return sentences


def attestations(entry: dict, lessons_dir: Path, *, limit: int = 3) -> list[dict]:
    """Up to ``limit`` lesson sentences containing the entry's search term."""
    term = search_term(entry)
    if not term:
        return []
    pattern = _pattern(term)
    own_example = str(entry.get("example_de") or "").strip()
    found: list[dict] = []
    seen: set[str] = set()
    for sentence in _lesson_sentences(lessons_dir):
        text = sentence["text"]
        if text == own_example or text in seen:
            continue
        if not pattern.search(text):
            continue
        seen.add(text)
        found.append(dict(sentence))
        if len(found) >= limit:
            break
    return found
