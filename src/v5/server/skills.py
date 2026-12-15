"""The skill matrix: practice and accuracy per skill and CEFR level.

Derived from what the learner actually did, never stored a second time:

* deck reviews (`study_review` joined with the item's kind and level) — a
  dictation is heard and written, a corpus cloze is read and written, recall
  cards test reading a German word;
* shadowing attempts (`skill_event`) — scored by speech recognition and stored
  when the learner repeats a lesson line.

A cell with no attempts stays `None`; the screen shows a dash, never a fake 0 %.
"""

from __future__ import annotations

LEVELS = ("A1", "A2", "B1", "B2", "C1", "C2")

# Each exercise trains the skills it makes the learner use.
KIND_SKILLS: dict[str, tuple[str, ...]] = {
    "dictation": ("listening", "writing"),
    "corpus": ("reading", "writing"),
    "recall": ("reading",),
    "word": ("reading",),
}

SKILLS = (
    {"id": "listening", "label": "Hören", "from": "Diktat"},
    {"id": "reading", "label": "Lesen", "from": "Lückentext und Wortkarten"},
    {"id": "writing", "label": "Schreiben", "from": "Diktat und Lückentext"},
    {"id": "speaking", "label": "Sprechen", "from": "Shadowing"},
)

_SKILL_IDS = {skill["id"] for skill in SKILLS}


def _cell(attempts: int, correct: int) -> dict:
    return {
        "attempts": attempts,
        "correct": correct,
        "rate": round(correct / attempts, 3) if attempts else None,
    }


def build_matrix(review_events: list[dict], skill_events: list[dict]) -> dict:
    """Fold recorded attempts into a skill × level matrix.

    Unknown kinds, skills and levels are ignored rather than invented into a
    bucket, so an old or malformed row can never inflate the table.
    """
    counts = {
        skill["id"]: {level: [0, 0] for level in LEVELS}
        for skill in SKILLS
    }

    def add(skill: str, level: str, correct: bool) -> None:
        cell = counts[skill][level]
        cell[0] += 1
        if correct:
            cell[1] += 1

    for event in review_events:
        level = str(event.get("level") or "")
        if level not in LEVELS:
            continue
        correct = bool(event.get("correct"))
        for skill in KIND_SKILLS.get(str(event.get("kind") or ""), ()):
            add(skill, level, correct)

    for event in skill_events:
        skill = str(event.get("skill") or "")
        level = str(event.get("level") or "")
        if skill not in _SKILL_IDS or level not in LEVELS:
            continue
        add(skill, level, bool(event.get("correct")))

    matrix: dict[str, dict[str, dict]] = {}
    totals: dict[str, dict] = {}
    total_attempts = 0
    for skill in SKILLS:
        skill_id = skill["id"]
        matrix[skill_id] = {}
        attempts = 0
        correct = 0
        for level in LEVELS:
            level_attempts, level_correct = counts[skill_id][level]
            matrix[skill_id][level] = _cell(level_attempts, level_correct)
            attempts += level_attempts
            correct += level_correct
        totals[skill_id] = _cell(attempts, correct)
        total_attempts += attempts

    return {
        "levels": list(LEVELS),
        "skills": [dict(skill) for skill in SKILLS],
        "matrix": matrix,
        "totals": totals,
        "attempts": total_attempts,
    }
