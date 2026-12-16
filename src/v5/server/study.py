"""The learner's own study state: a spaced-repetition deck, the error log, and the
plan for what to do today.

`user/study.sqlite` holds the one thing content cannot produce: how well the learner
knows each item and when they should see it again. The deck itself is *derived* from
the lessons, so a new lesson or a reworded line turns up here on its own — the file is
never a second copy of the content.

Scheduling is SM-2, the classic algorithm: boring, well understood, easy to test.
"""

from __future__ import annotations

import json
import re
import sqlite3
import time
from dataclasses import dataclass
from datetime import UTC, datetime
from pathlib import Path

from ..config import ROOT

DEFAULT_DB = ROOT / "user" / "study.sqlite"

DAY_SECONDS = 86400.0
MIN_EASE = 1.3
MAX_EASE = 2.8
FIRST_INTERVAL_DAYS = 1.0
SECOND_INTERVAL_DAYS = 6.0
# A failed item comes back the same day, so a lapse costs one short sitting and
# not a whole day.
LAPSE_DELAY_SECONDS = 10 * 60
# A session introduces a limited number of new items, so the deck never floods.
NEW_ITEMS_PER_SESSION = 12
# Item states.
STATE_NEW = 0
STATE_LEARNING = 1
STATE_REVIEW = 2

_SCHEMA = """
CREATE TABLE IF NOT EXISTS study_item (
    item_id       TEXT PRIMARY KEY,
    kind          TEXT NOT NULL,
    lesson_id     TEXT,
    segment_id    TEXT,
    level         TEXT,
    front         TEXT NOT NULL,
    back          TEXT NOT NULL,
    has_audio     INTEGER NOT NULL DEFAULT 0,
    ease          REAL NOT NULL DEFAULT 2.5,
    interval_days REAL NOT NULL DEFAULT 0,
    reps          INTEGER NOT NULL DEFAULT 0,
    lapses        INTEGER NOT NULL DEFAULT 0,
    state         INTEGER NOT NULL DEFAULT 0,
    due_at        REAL NOT NULL DEFAULT 0,
    last_grade    INTEGER,
    created_at    TEXT NOT NULL
);
CREATE TABLE IF NOT EXISTS study_review (
    id          INTEGER PRIMARY KEY AUTOINCREMENT,
    item_id     TEXT NOT NULL,
    grade       INTEGER NOT NULL,
    correct     INTEGER NOT NULL,
    reviewed_at TEXT NOT NULL
);
CREATE TABLE IF NOT EXISTS study_error (
    id          INTEGER PRIMARY KEY AUTOINCREMENT,
    item_id     TEXT,
    kind        TEXT NOT NULL,
    lesson_id   TEXT,
    segment_id  TEXT,
    prompt      TEXT NOT NULL,
    expected    TEXT NOT NULL,
    given       TEXT NOT NULL DEFAULT '',
    created_at  TEXT NOT NULL,
    resolved_at TEXT
);
CREATE TABLE IF NOT EXISTS placement_result (
    id         INTEGER PRIMARY KEY AUTOINCREMENT,
    taken_at   TEXT NOT NULL,
    score      INTEGER NOT NULL,
    total      INTEGER NOT NULL,
    level      TEXT NOT NULL,
    detail     TEXT NOT NULL DEFAULT '{}'
);
CREATE TABLE IF NOT EXISTS skill_event (
    id         INTEGER PRIMARY KEY AUTOINCREMENT,
    skill      TEXT NOT NULL,
    level      TEXT NOT NULL,
    correct    INTEGER NOT NULL,
    close      INTEGER NOT NULL DEFAULT 0,
    lesson_id  TEXT,
    segment_id TEXT,
    created_at TEXT NOT NULL
);
"""


@dataclass(frozen=True)
class Schedule:
    """Where one item goes after one grade."""

    ease: float
    interval_days: float
    reps: int
    lapses: int
    state: int
    due_at: float


def schedule(
    *,
    ease: float,
    interval_days: float,
    reps: int,
    lapses: int,
    state: int,
    grade: int,
    now: float,
) -> Schedule:
    """SM-2 in its pure form: one grade in, the next schedule out.

    Grades run 0 (wrong) to 5 (easy). Anything below 3 sends the item back to the
    start; anything from 3 up moves it further out.
    """
    if grade < 3:
        return Schedule(
            ease=round(max(MIN_EASE, ease - 0.2), 4),
            interval_days=0.0,
            reps=0,
            lapses=lapses + 1,
            state=STATE_LEARNING,
            due_at=now + LAPSE_DELAY_SECONDS,
        )
    if reps == 0:
        interval = FIRST_INTERVAL_DAYS
    elif reps == 1:
        interval = SECOND_INTERVAL_DAYS
    else:
        interval = max(1.0, round(interval_days * ease, 2))
    # SM-2's ease formula: a hard "okay" makes the item come back sooner, an
    # easy one lets it drift further out.
    updated = ease + (0.1 - (5 - grade) * (0.08 + (5 - grade) * 0.02))
    updated = min(MAX_EASE, max(MIN_EASE, updated))
    reps += 1
    return Schedule(
        ease=round(updated, 4),
        interval_days=interval,
        reps=reps,
        lapses=lapses,
        state=STATE_REVIEW if reps >= 3 else STATE_LEARNING,
        due_at=now + interval * DAY_SECONDS,
    )


def normalise(text: str) -> str:
    """Fold a written answer down to the words, so spelling noise does not count
    as a wrong answer: lower case, no punctuation, single spaces."""
    lowered = str(text or "").strip().lower()
    without_punctuation = re.sub(r"[^\w\s]", " ", lowered, flags=re.UNICODE)
    return re.sub(r"\s+", " ", without_punctuation).strip()


def _spellings(text: str) -> set[str]:
    """The ways one German sentence can reasonably be typed.

    A learner who heard "München" may write "Muenchen", and "Grüße" may be
    written "Gruesse". Both mean the word was understood.
    """
    folded = normalise(text)
    plain = folded.translate(str.maketrans({"ä": "ae", "ö": "oe", "ü": "ue", "ß": "ss"}))
    return {folded, plain}


def score_dictation(given: str, expected: str) -> dict:
    """Compare a typed sentence with the original.

    `correct` is an honest match, not a guess: the words must be the same. `close`
    says how near it was, so the screen can say "fast richtig" instead of only
    "richtig" or "falsch".
    """
    import difflib

    left = normalise(given)
    spellings = _spellings(expected)
    if not normalise(expected):
        return {"correct": False, "close": False, "similarity": 0.0}
    correct = left in spellings
    similarity = max(
        difflib.SequenceMatcher(None, left, spelling).ratio() for spelling in spellings
    )
    return {
        "correct": correct,
        "close": correct or similarity >= 0.85,
        "similarity": round(similarity, 3),
    }


def build_deck_items(lessons_dir: Path, rendered: set[str] | None = None) -> list[dict]:
    """Read every lesson and list the items a learner can practise on it.

    Two kinds: a recall card for every glossary word, and a dictation card for
    every spoken line. The content is read, never copied — a reworded line shows
    up here with the scheduling it already earned.
    """
    items: list[dict] = []
    seen_words: set[str] = set()
    for path in sorted(Path(lessons_dir).glob("*.lesson.json")):
        try:
            lesson = json.loads(path.read_text(encoding="utf-8"))
        except (OSError, json.JSONDecodeError):
            continue
        lesson_id = lesson.get("id") or path.stem.replace(".lesson", "")
        level = str(lesson.get("level") or lesson_id.split("-")[0] or "") or None
        # Dictation needs a voice. A lesson without rendered audio has no way to
        # play the sentence, so it contributes words only.
        has_audio = rendered is None or lesson_id in rendered

        for entry in lesson.get("glossary") or []:
            term = str(entry.get("de") or "").strip()
            if not term:
                continue
            key = normalise(term)
            if key in seen_words:
                continue
            seen_words.add(key)
            meaning = str(entry.get("en") or "").strip()
            example = str(entry.get("example_de") or "").strip()
            back = f"{meaning} — {example}" if example else meaning
            items.append(
                {
                    "item_id": f"recall:{lesson_id}:{entry.get('id')}",
                    "kind": "recall",
                    "lesson_id": lesson_id,
                    "segment_id": None,
                    "level": level,
                    "front": term,
                    "back": back,
                    "has_audio": 0,
                }
            )

        for segment in lesson.get("segments") or []:
            if not has_audio or segment.get("type") != "line":
                continue
            text = str(segment.get("text") or "").strip()
            if not (15 <= len(text) <= 220):
                continue
            speaker = segment.get("speaker") or ""
            words = len(text.split())
            items.append(
                {
                    "item_id": f"dictation:{lesson_id}:{segment.get('id')}",
                    "kind": "dictation",
                    "lesson_id": lesson_id,
                    "segment_id": segment.get("id"),
                    "level": level,
                    "front": f"{lesson_id} · {speaker} · {words} Wörter",
                    "back": text,
                    "has_audio": 1 if rendered is None or lesson_id in rendered else 0,
                }
            )
    return items


class StudyStore:
    """The learner's deck, their review history and their error log."""

    def __init__(self, path: Path | None = None) -> None:
        self.path = Path(path or DEFAULT_DB)
        if self.path.parent != Path("."):
            self.path.parent.mkdir(parents=True, exist_ok=True)
        self._conn = sqlite3.connect(str(self.path), check_same_thread=False)
        self._conn.row_factory = sqlite3.Row
        self._conn.executescript(_SCHEMA)
        # Scratch space for `seed`: the produced deck is thousands of item ids,
        # beyond the classic 999-parameter SQLite limit for one `NOT IN` list.
        self._conn.execute(
            "CREATE TEMP TABLE IF NOT EXISTS seed_ids (item_id TEXT PRIMARY KEY)"
        )
        columns = {row["name"] for row in self._conn.execute("PRAGMA table_info(study_item)")}
        if "level" not in columns:
            # Databases created before the skill matrix have no level column; the
            # next seed fills it from the lesson/corpus content.
            self._conn.execute("ALTER TABLE study_item ADD COLUMN level TEXT")
            self._conn.commit()

    # ---- deck ---------------------------------------------------------

    def seed(self, items: list[dict], lesson_ids: list[str]) -> int:
        """Fold the derived deck into the store.

        Existing items keep their scheduling; only the wording is refreshed, so a
        corrected line keeps the history it earned. Items the content no longer
        produces are removed — a lesson that is gone, and equally an item that went
        away while its lesson remained (a renumbered glossary id, a reworded line)
        — they would sit in the deck for ever.
        """
        stamp = _now()
        rows = [
            {
                "item_id": item["item_id"],
                "kind": item["kind"],
                "lesson_id": item.get("lesson_id"),
                "segment_id": item.get("segment_id"),
                "level": item.get("level"),
                "front": item["front"],
                "back": item["back"],
                "has_audio": 1 if item.get("has_audio") else 0,
                "created_at": stamp,
            }
            for item in items
        ]
        with self._conn:
            self._conn.executemany(
                """
                INSERT INTO study_item
                    (item_id, kind, lesson_id, segment_id, level, front, back, has_audio, created_at)
                VALUES
                    (:item_id, :kind, :lesson_id, :segment_id, :level, :front, :back, :has_audio, :created_at)
                ON CONFLICT(item_id) DO UPDATE SET
                    front = excluded.front,
                    back = excluded.back,
                    lesson_id = excluded.lesson_id,
                    segment_id = excluded.segment_id,
                    level = excluded.level,
                    has_audio = excluded.has_audio
                """,
                rows,
            )
            if lesson_ids:
                placeholders = ", ".join("?" for _ in lesson_ids)
                self._conn.execute(
                    "DELETE FROM study_item "
                    "WHERE kind IN ('recall', 'dictation') "
                    f"AND lesson_id NOT IN ({placeholders})",
                    tuple(lesson_ids),
                )
            # And an item the content stopped producing goes too, even when its
            # lesson remains — a renumbered glossary id or a reworded line that
            # left the dictation length window would otherwise sit in the deck
            # for ever. The deck is derived; the database converges to it.
            self._conn.execute("DELETE FROM seed_ids")
            self._conn.executemany(
                "INSERT OR IGNORE INTO seed_ids (item_id) VALUES (?)",
                (
                    (item["item_id"],)
                    for item in items
                    if item["kind"] in ("recall", "dictation")
                ),
            )
            self._conn.execute(
                "DELETE FROM study_item "
                "WHERE kind IN ('recall', 'dictation') "
                "AND item_id NOT IN (SELECT item_id FROM seed_ids)"
            )
            corpus_ids = [item["item_id"] for item in items if item["kind"] == "corpus"]
            if corpus_ids:
                placeholders = ", ".join("?" for _ in corpus_ids)
                self._conn.execute(
                    "DELETE FROM study_item "
                    f"WHERE kind = 'corpus' AND item_id NOT IN ({placeholders})",
                    tuple(corpus_ids),
                )
            else:
                self._conn.execute("DELETE FROM study_item WHERE kind = 'corpus'")
        return len(rows)

    def due_items(self, limit: int = 15, now: float | None = None) -> list[dict]:
        """What to practise now: items that are due, then a limited number of new ones."""
        moment = time.time() if now is None else now
        rows = self._conn.execute(
            """
            SELECT * FROM study_item
            WHERE (state != ? AND due_at <= ?) OR state = ?
            ORDER BY CASE WHEN state != ? THEN 0 ELSE 1 END, due_at ASC, item_id ASC
            """,
            (STATE_NEW, moment, STATE_NEW, STATE_NEW),
        ).fetchall()
        due = [dict(row) for row in rows if row["state"] != STATE_NEW]
        fresh = [dict(row) for row in rows if row["state"] == STATE_NEW]
        return (due + _interleave(fresh, NEW_ITEMS_PER_SESSION))[:limit]

    def item(self, item_id: str) -> dict | None:
        row = self._conn.execute(
            "SELECT * FROM study_item WHERE item_id = ?", (item_id,)
        ).fetchone()
        return dict(row) if row else None

    def grade(self, item_id: str, grade: int, now: float | None = None) -> dict:
        """Record one answer and move the item to its next slot."""
        moment = time.time() if now is None else now
        row = self.item(item_id)
        if row is None:
            raise KeyError(item_id)
        planned = schedule(
            ease=row["ease"],
            interval_days=row["interval_days"],
            reps=row["reps"],
            lapses=row["lapses"],
            state=row["state"],
            grade=grade,
            now=moment,
        )
        with self._conn:
            self._conn.execute(
                """
                UPDATE study_item SET
                    ease = ?, interval_days = ?, reps = ?, lapses = ?, state = ?,
                    due_at = ?, last_grade = ?
                WHERE item_id = ?
                """,
                (
                    planned.ease,
                    planned.interval_days,
                    planned.reps,
                    planned.lapses,
                    planned.state,
                    planned.due_at,
                    grade,
                    item_id,
                ),
            )
            self._conn.execute(
                "INSERT INTO study_review (item_id, grade, correct, reviewed_at) VALUES (?, ?, ?, ?)",
                (item_id, grade, 1 if grade >= 3 else 0, _now()),
            )
            if grade < 3:
                self._log_error(
                    item_id=item_id,
                    kind=row["kind"],
                    lesson_id=row["lesson_id"],
                    segment_id=row["segment_id"],
                    prompt=row["front"],
                    expected=row["back"],
                    given="",
                )
        return self.item(item_id) or {}

    def add_word(self, word: str, meaning: str = "", lesson_id: str | None = None) -> dict:
        """Put a word the learner picked into the deck."""
        term = str(word or "").strip()
        if not term:
            raise ValueError("a word is required")
        item_id = f"word:{normalise(term).replace(' ', '_')}"
        stamp = _now()
        with self._conn:
            self._conn.execute(
                """
                INSERT INTO study_item
                    (item_id, kind, lesson_id, segment_id, front, back, has_audio, created_at)
                VALUES (?, 'word', ?, NULL, ?, ?, 0, ?)
                ON CONFLICT(item_id) DO UPDATE SET back = excluded.back
                """,
                (item_id, lesson_id, term, str(meaning or "").strip(), stamp),
            )
        return self.item(item_id) or {}

    # ---- error log ----------------------------------------------------

    def _log_error(
        self,
        *,
        item_id: str | None,
        kind: str,
        lesson_id: str | None,
        segment_id: str | None,
        prompt: str,
        expected: str,
        given: str,
    ) -> None:
        self._conn.execute(
            """
            INSERT INTO study_error
                (item_id, kind, lesson_id, segment_id, prompt, expected, given, created_at)
            VALUES (?, ?, ?, ?, ?, ?, ?, ?)
            """,
            (item_id, kind, lesson_id, segment_id, prompt, expected, given, _now()),
        )

    def record_error(
        self,
        *,
        kind: str,
        prompt: str,
        expected: str,
        given: str = "",
        lesson_id: str | None = None,
        segment_id: str | None = None,
        item_id: str | None = None,
    ) -> dict:
        """Note a wrong answer that did not come from the deck."""
        with self._conn:
            self._log_error(
                item_id=item_id,
                kind=kind,
                lesson_id=lesson_id,
                segment_id=segment_id,
                prompt=prompt,
                expected=expected,
                given=given,
            )
        row = self._conn.execute("SELECT * FROM study_error ORDER BY id DESC LIMIT 1").fetchone()
        return dict(row) if row else {}

    def errors(self, limit: int = 50, unresolved_only: bool = True) -> list[dict]:
        where = "WHERE resolved_at IS NULL" if unresolved_only else ""
        rows = self._conn.execute(
            f"SELECT * FROM study_error {where} ORDER BY id DESC LIMIT ?", (limit,)
        ).fetchall()
        return [dict(row) for row in rows]

    def resolve_error(self, error_id: int) -> bool:
        with self._conn:
            cur = self._conn.execute(
                "UPDATE study_error SET resolved_at = ? WHERE id = ? AND resolved_at IS NULL",
                (_now(), error_id),
            )
        return cur.rowcount > 0

    def save_placement(self, result: dict) -> dict:
        """Store one placement-test result and return it with its id."""
        detail = json.dumps(
            {
                "per_level": result.get("per_level", []),
                "details": result.get("details", []),
            },
            ensure_ascii=False,
        )
        with self._conn:
            cur = self._conn.execute(
                """
                INSERT INTO placement_result (taken_at, score, total, level, detail)
                VALUES (?, ?, ?, ?, ?)
                """,
                (
                    _now(),
                    int(result.get("score", 0)),
                    int(result.get("total", 0)),
                    str(result.get("level", "")),
                    detail,
                ),
            )
        row = self._conn.execute(
            "SELECT * FROM placement_result WHERE id = ?", (cur.lastrowid,)
        ).fetchone()
        return _placement_row(row) if row else {}

    def latest_placement(self) -> dict | None:
        """The most recent placement result, or None before the first test."""
        row = self._conn.execute(
            "SELECT * FROM placement_result ORDER BY id DESC LIMIT 1"
        ).fetchone()
        return _placement_row(row) if row else None

    # ---- skill events -------------------------------------------------

    def record_skill_event(
        self,
        *,
        skill: str,
        level: str,
        correct: bool,
        close: bool = False,
        lesson_id: str | None = None,
        segment_id: str | None = None,
    ) -> dict:
        """Store one scored attempt that is not a deck review (shadowing)."""
        with self._conn:
            cur = self._conn.execute(
                """
                INSERT INTO skill_event
                    (skill, level, correct, close, lesson_id, segment_id, created_at)
                VALUES (?, ?, ?, ?, ?, ?, ?)
                """,
                (
                    skill,
                    level,
                    1 if correct else 0,
                    1 if close else 0,
                    lesson_id,
                    segment_id,
                    _now(),
                ),
            )
        row = self._conn.execute(
            "SELECT * FROM skill_event WHERE id = ?", (cur.lastrowid,)
        ).fetchone()
        return dict(row) if row else {}

    def review_events(self) -> list[dict]:
        """Every recorded review with its item's kind and level."""
        rows = self._conn.execute(
            """
            SELECT i.kind AS kind, i.level AS level, r.correct AS correct
            FROM study_review r
            JOIN study_item i ON i.item_id = r.item_id
            """
        ).fetchall()
        return [dict(row) for row in rows]

    def skill_events(self) -> list[dict]:
        """Every recorded non-deck skill attempt (shadowing)."""
        rows = self._conn.execute("SELECT skill, level, correct FROM skill_event").fetchall()
        return [dict(row) for row in rows]

    # ---- counts -------------------------------------------------------

    def summary(self, now: float | None = None) -> dict:
        moment = time.time() if now is None else now
        row = self._conn.execute(
            """
            SELECT
                (SELECT COUNT(*) FROM study_item) AS total,
                (SELECT COUNT(*) FROM study_item WHERE state = ?) AS new,
                (SELECT COUNT(*) FROM study_item WHERE state != ? AND due_at <= ?) AS due,
                (SELECT COUNT(*) FROM study_item WHERE kind = 'dictation') AS dictation,
                (SELECT COUNT(*) FROM study_item WHERE kind = 'corpus') AS corpus,
                (SELECT COUNT(*) FROM study_error WHERE resolved_at IS NULL) AS errors,
                (SELECT COUNT(*) FROM study_review WHERE date(reviewed_at) = date('now')) AS reviewed_today
            """,
            (STATE_NEW, STATE_NEW, moment),
        ).fetchone()
        counts = dict(row)
        counts["learned"] = counts["total"] - counts["new"]
        return counts

    def close(self) -> None:
        self._conn.close()


def _interleave(rows: list[dict], limit: int) -> list[dict]:
    """Take up to `limit` new items, rotating through kinds.

    Without this the alphabetically first prefix (`corpus:` before `dictation:`
    before `recall:`) would fill every session with one kind; a session should mix
    corpus sentences, dictation and words.
    """
    buckets: dict[str, list[dict]] = {}
    for row in rows:
        buckets.setdefault(row["kind"], []).append(row)
    picked: list[dict] = []
    while len(picked) < limit:
        progressed = False
        for kind in sorted(buckets):
            bucket = buckets[kind]
            if not bucket:
                continue
            picked.append(bucket.pop(0))
            progressed = True
            if len(picked) >= limit:
                break
        if not progressed:
            break
    return picked


def _placement_row(row: sqlite3.Row) -> dict:
    data = dict(row)
    try:
        detail = json.loads(data.pop("detail", "{}") or "{}")
    except (TypeError, ValueError):
        detail = {}
    if not isinstance(detail, dict):
        detail = {}
    data["per_level"] = detail.get("per_level", [])
    data["details"] = detail.get("details", [])
    return data


def _now() -> str:
    return datetime.now(UTC).isoformat(timespec="seconds")
