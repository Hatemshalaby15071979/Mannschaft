"""The placement test: an honest level estimate from the lesson glossaries.

The test asks 18 multiple-choice vocabulary questions — three per CEFR level A1–C2 —
drawn from the glossary entries the eighteen lessons already carry. Every question is
existing content, never invented: the German term is the prompt, the authored English
meaning is the answer, and the three distractors are other glossary meanings of the
same part of speech when possible.

It is a placement estimate, not a certificate: the screen says so. A learner passes a
level when at least two of its three questions are right; the recommended level is the
first level that is not passed (or C2 when all six are passed).
"""

from __future__ import annotations

import hashlib
import json
from pathlib import Path

LEVELS = ("A1", "A2", "B1", "B2", "C1", "C2")
LEVEL_ORDER = {level: index for index, level in enumerate(LEVELS)}
QUESTIONS_PER_LEVEL = 3
PASS_PER_LEVEL = 2
OPTION_COUNT = 4

# A name is not vocabulary; a missing meaning cannot be a question.
_SKIP_POS = {"name"}


def _load_lessons(lessons_dir: Path) -> list[dict]:
    lessons: list[dict] = []
    for path in sorted(Path(lessons_dir).glob("*.lesson.json")):
        try:
            lesson = json.loads(path.read_text(encoding="utf-8"))
        except (OSError, json.JSONDecodeError):
            continue
        if isinstance(lesson, dict):
            lessons.append(lesson)
    return lessons


def _usable(entry: dict) -> bool:
    de = str(entry.get("de") or "").strip()
    en = str(entry.get("en") or "").strip()
    pos = str(entry.get("pos") or "").strip()
    return bool(de and en) and pos not in _SKIP_POS


def _pick_entries(lessons: list[dict], per_level: int) -> dict[str, list[dict]]:
    """Round-robin through the lessons of each level, so questions spread out."""
    picked: dict[str, list[dict]] = {}
    for level in LEVELS:
        level_lessons = sorted(
            (lesson for lesson in lessons if lesson.get("level") == level),
            key=lambda lesson: str(lesson.get("id") or ""),
        )
        pools = [
            [
                {
                    "id": entry.get("id"),
                    "de": str(entry.get("de")).strip(),
                    "en": str(entry.get("en")).strip(),
                    "pos": str(entry.get("pos") or "").strip(),
                    "lesson_id": lesson.get("id"),
                }
                for entry in (lesson.get("glossary") or [])
                if isinstance(entry, dict) and _usable(entry)
            ]
            for lesson in level_lessons
        ]
        chosen: list[dict] = []
        seen_de: set[str] = set()
        seen_en: set[str] = set()
        index = 0
        while len(chosen) < per_level and any(index < len(pool) for pool in pools):
            for pool in pools:
                if index >= len(pool) or len(chosen) >= per_level:
                    continue
                entry = pool[index]
                de_key = entry["de"].casefold()
                en_key = entry["en"].casefold()
                if de_key in seen_de or en_key in seen_en:
                    continue
                seen_de.add(de_key)
                seen_en.add(en_key)
                chosen.append(entry)
            index += 1
        picked[level] = chosen
    return picked


def _distractors(question_id: str, entry: dict, all_entries: list[dict]) -> list[str]:
    """Three wrong meanings, same part of speech first, deterministically ordered."""
    correct = entry["en"].casefold()
    seen = {correct}
    ranked: list[tuple[str, str]] = []
    for other in all_entries:
        meaning = other["en"]
        key = meaning.casefold()
        if key in seen or other["de"].casefold() == entry["de"].casefold():
            continue
        digest = hashlib.sha1(f"{question_id}:{meaning}".encode()).hexdigest()
        same_pos = other["pos"] == entry["pos"]
        # Sort key: same POS first, then a stable hash so the choice is deterministic.
        ranked.append((("0" if same_pos else "1") + digest, meaning))
    ranked.sort(key=lambda item: item[0])
    picked: list[str] = []
    for _, meaning in ranked:
        key = meaning.casefold()
        if key in seen:
            continue
        seen.add(key)
        picked.append(meaning)
        if len(picked) >= OPTION_COUNT - 1:
            break
    return picked


def _order_options(question_id: str, options: list[str]) -> list[str]:
    return sorted(
        options,
        key=lambda option: hashlib.sha1(f"{question_id}:opt:{option}".encode()).hexdigest(),
    )


def build_questions(
    lessons_dir: Path, *, per_level: int = QUESTIONS_PER_LEVEL
) -> list[dict]:
    """Build the deterministic question list (with answers, server-side only)."""
    lessons = _load_lessons(lessons_dir)
    all_entries = [
        {
            "id": entry.get("id"),
            "de": str(entry.get("de")).strip(),
            "en": str(entry.get("en")).strip(),
            "pos": str(entry.get("pos") or "").strip(),
        }
        for lesson in lessons
        for entry in (lesson.get("glossary") or [])
        if isinstance(entry, dict) and _usable(entry)
    ]
    picked = _pick_entries(lessons, per_level)
    questions: list[dict] = []
    for level in LEVELS:
        for entry in picked.get(level, []):
            question_id = f"placement:{level}:{entry['lesson_id']}:{entry['id']}"
            options = _order_options(
                question_id, [entry["en"], *_distractors(question_id, entry, all_entries)]
            )
            if len(options) < 2:
                continue
            questions.append(
                {
                    "id": question_id,
                    "level": level,
                    "prompt": entry["de"],
                    "options": options,
                    "answer": entry["en"],
                }
            )
    return questions


def public_question(question: dict) -> dict:
    """What the client may see: no answer, no correct index."""
    return {
        "id": question["id"],
        "level": question["level"],
        "prompt": question["prompt"],
        "options": list(question["options"]),
    }


def recommended_level(per_level: dict[str, int]) -> str:
    """First level not passed; C2 when every level is passed."""
    for level in LEVELS:
        if per_level.get(level, 0) < PASS_PER_LEVEL:
            return level
    return LEVELS[-1]


def grade_placement(questions: list[dict], answers: dict[str, str]) -> dict:
    """Score a submission and recommend a level."""
    answers = answers or {}
    per_level = {level: 0 for level in LEVELS}
    totals = {level: 0 for level in LEVELS}
    details: list[dict] = []
    for question in questions:
        level = question["level"]
        totals[level] += 1
        given = str(answers.get(question["id"]) or "").strip()
        expected = question["answer"]
        correct = given == expected
        if correct:
            per_level[level] += 1
        details.append(
            {
                "id": question["id"],
                "level": level,
                "prompt": question["prompt"],
                "given": given,
                "expected": expected,
                "correct": correct,
            }
        )
    score = sum(per_level.values())
    return {
        "score": score,
        "total": len(questions),
        "level": recommended_level(per_level),
        "per_level": [
            {"level": level, "correct": per_level[level], "total": totals[level]}
            for level in LEVELS
        ],
        "details": details,
    }
