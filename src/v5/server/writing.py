"""Writing practice with offline rule checks.

Deterministic rules only — no model, no network, no invented content. The checks
look at the learner's own text and at content already on disk: the dictionary
seed (known nouns) and the lesson glossary (words to use).
"""

from __future__ import annotations

import re

from ..dictionary.attest import search_term

MIN_WORDS = 12
MIN_SENTENCES = 2
MIN_GLOSSARY_HITS = 2

_TERMINATOR = re.compile(r"[.!?]+")
_WORD_RE = re.compile(r"[^\W\d_]+(?:[-’'][^\W\d_]+)*", re.UNICODE)
_SPACE_BEFORE_PUNCT = re.compile(r"[^\S\n]+[,.!?;:]")
_DOUBLE_SPACE = re.compile(r"[^\S\n]{2,}")
_END_PUNCT = (".", "!", "?")


def split_sentences(text: str) -> list[str]:
    """Split a text into sentences; single-letter abbreviations stay together."""
    cleaned = re.sub(r"\s+", " ", str(text or "")).strip()
    if not cleaned:
        return []
    sentences: list[str] = []
    start = 0
    for match in _TERMINATOR.finditer(cleaned):
        before = cleaned[start : match.start()].rstrip()
        tokens = before.split()
        last_token = tokens[-1] if tokens else ""
        if len(last_token) == 1 and last_token.isalpha():
            continue
        end = match.end()
        if end < len(cleaned) and not cleaned[end].isspace():
            continue
        sentence = cleaned[start:end].strip()
        if sentence:
            sentences.append(sentence)
        start = end
        while start < len(cleaned) and cleaned[start].isspace():
            start += 1
    tail = cleaned[start:].strip()
    if tail:
        sentences.append(tail)
    return sentences


def words(text: str) -> list[str]:
    return _WORD_RE.findall(str(text or ""))


def noun_heads(entries: list[dict]) -> set[str]:
    """Lower-case head words of dictionary nouns that are never another POS.

    A word that is both noun and verb/adjective in the seed (e.g. ``perfekt``)
    is left out so the capitalisation check does not accuse a correct verb form.
    """
    nouns: set[str] = set()
    others: set[str] = set()
    for entry in entries:
        term = search_term(entry)
        if not term:
            continue
        key = term.lower()
        pos = str(entry.get("pos") or "").strip()
        if pos == "noun" and str(entry.get("article") or "").strip().lower() in (
            "der",
            "die",
            "das",
        ):
            nouns.add(key)
        elif pos != "noun":
            others.add(key)
    return nouns - others


def _pattern(term: str) -> re.Pattern[str]:
    body = r"\s+".join(re.escape(piece) for piece in term.split())
    return re.compile(rf"(?<!\w){body}(?!\w)", re.IGNORECASE)


def _glossary_terms(lesson: dict) -> list[dict]:
    terms: list[dict] = []
    seen: set[str] = set()
    for entry in lesson.get("glossary") or []:
        term = search_term(entry)
        if not term:
            continue
        key = term.lower()
        if key in seen:
            continue
        seen.add(key)
        terms.append(
            {
                "de": str(entry.get("de") or "").strip(),
                "en": str(entry.get("en") or "").strip(),
                "term": term,
            }
        )
    return terms


def _clip(text: str, limit: int) -> str:
    return text if len(text) <= limit else text[: limit - 1] + "…"


def check_text(
    text: str,
    *,
    lesson: dict,
    noun_heads: set[str] | None = None,
    min_words: int = MIN_WORDS,
    min_sentences: int = MIN_SENTENCES,
    min_glossary: int = MIN_GLOSSARY_HITS,
) -> dict:
    """Run the six deterministic writing rules and return every check."""
    raw = str(text or "")
    sentences = split_sentences(raw)
    tokens = words(raw)
    word_count = len(tokens)
    sentence_count = len(sentences)
    heads = noun_heads or set()
    checks: list[dict] = []

    length_ok = word_count >= min_words and sentence_count >= min_sentences
    checks.append(
        {
            "id": "length",
            "label": "Länge",
            "ok": length_ok,
            "detail": (
                f"{word_count} Wörter in {sentence_count} Sätzen "
                f"(mindestens {min_words} Wörter, {min_sentences} Sätze)."
            ),
        }
    )

    bad_starts = []
    for sentence in sentences:
        first = next((char for char in sentence if char.isalpha()), None)
        if first is not None and not first.isupper():
            bad_starts.append(sentence)
    if not sentences:
        start_ok = False
        start_detail = "Noch kein Satz."
    elif bad_starts:
        start_ok = False
        start_detail = "Klein am Satzanfang: " + " · ".join(
            _clip(sentence, 32) for sentence in bad_starts[:3]
        )
    else:
        start_ok = True
        start_detail = "Jeder Satz beginnt groß."
    checks.append(
        {"id": "sentence_start", "label": "Satzanfang", "ok": start_ok, "detail": start_detail}
    )

    unterminated = [
        sentence for sentence in sentences if not sentence.rstrip().endswith(_END_PUNCT)
    ]
    if not sentences:
        end_ok = False
        end_detail = "Noch kein Satz."
    elif unterminated:
        end_ok = False
        end_detail = f"{len(unterminated)} Satz/Sätze ohne Satzzeichen am Ende."
    else:
        end_ok = True
        end_detail = "Jeder Satz endet mit . ! oder ?."
    checks.append(
        {"id": "sentence_end", "label": "Satzende", "ok": end_ok, "detail": end_detail}
    )

    bad_nouns: list[str] = []
    for token in tokens:
        lowered = token.lower()
        if token[0].islower() and lowered in heads and lowered not in bad_nouns:
            bad_nouns.append(lowered)
    if bad_nouns:
        noun_ok = False
        noun_detail = "Klein geschrieben: " + ", ".join(bad_nouns[:6]) + "."
    else:
        noun_ok = True
        noun_detail = "Keine bekannten Nomen klein geschrieben."
    checks.append(
        {"id": "noun_caps", "label": "Nomen groß", "ok": noun_ok, "detail": noun_detail}
    )

    double = len(_DOUBLE_SPACE.findall(raw))
    before = len(_SPACE_BEFORE_PUNCT.findall(raw))
    spacing_ok = double == 0 and before == 0
    if spacing_ok:
        spacing_detail = "Keine doppelten Leerzeichen, kein Leerzeichen vor Satzzeichen."
    else:
        parts = []
        if double:
            parts.append(f"{double} doppelte Leerzeichen")
        if before:
            parts.append(f"{before} Leerzeichen vor Satzzeichen")
        spacing_detail = ", ".join(parts) + "."
    checks.append(
        {"id": "spacing", "label": "Leerzeichen", "ok": spacing_ok, "detail": spacing_detail}
    )

    terms = _glossary_terms(lesson)
    matched = [item for item in terms if _pattern(item["term"]).search(raw)]
    need = min(min_glossary, len(terms)) if terms else min_glossary
    if not terms:
        glossary_ok = False
        glossary_detail = "Diese Lektion hat kein Glossar."
    elif len(matched) >= need:
        glossary_ok = True
        glossary_detail = f"{len(matched)}/{len(terms)} Lektionswörter getroffen (mindestens {need})."
    else:
        glossary_ok = False
        glossary_detail = (
            f"Nur {len(matched)}/{len(terms)} Lektionswörter getroffen — "
            f"mindestens {need} werden gebraucht."
        )
    checks.append(
        {
            "id": "glossary",
            "label": "Lektionswörter",
            "ok": glossary_ok,
            "detail": glossary_detail,
        }
    )

    return {
        "lesson_id": str(lesson.get("id") or ""),
        "word_count": word_count,
        "sentence_count": sentence_count,
        "passed": all(check["ok"] for check in checks),
        "checks": checks,
        "glossary_hits": [item["de"] for item in matched],
        "glossary_total": len(terms),
    }
