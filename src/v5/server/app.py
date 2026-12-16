"""FastAPI app: content API + byte-range audio + render jobs on 127.0.0.1.

Design constraints that shape this file:

* The server never renders inline. A render is queued, because a 10-minute
  lesson would otherwise hold an HTTP connection for 10 minutes and no progress
  would be visible.
* Audio goes through ``FileResponse``, which implements HTTP Range correctly
  (206 + ``Content-Range``, 416 when unsatisfiable). Seeking is the feature, so
  it is not hand-rolled.
* Nothing binds to anything but loopback. ``assert_loopback`` refuses the rest.
"""

from __future__ import annotations

import ipaddress
import json
import logging
import mimetypes
import time
from datetime import UTC, datetime
from pathlib import Path

from fastapi import FastAPI, HTTPException, Query
from fastapi.responses import FileResponse, JSONResponse
from fastapi.staticfiles import StaticFiles
from pydantic import BaseModel, Field

from ..config import ROOT, load_voices, missing_profiles
from ..corpus.bank import build_corpus_items, clip_transcripts
from ..dictionary.attest import attestations
from ..dictionary.forms import article_paradigm
from ..dictionary.lookup import load_seed
from ..dictionary.lookup import lookup as dictionary_lookup
from ..events import EventStore
from ..media.manifest import load_manifest_cached
from ..render import (
    LessonNotFound,
    PipelineError,
    RenderOutcome,
    ValidationFailed,
    VoicesNotReady,
    render_lesson_to_disk,
    renderable,
)
from .catalog import Catalogue
from .health import DEFAULT_VOICESTUDIO_URL, probe
from .jobs import JobQueue
from .placement import (
    LEVEL_ORDER,
    build_questions,
    grade_placement,
    public_question,
)
from .progress import ProgressStore
from .skills import build_matrix
from .study import NEW_ITEMS_PER_SESSION, StudyStore, build_deck_items, score_dictation
from .writing import check_text, noun_heads

PORT = 8766
CORPUS_PATH = ROOT / "content" / "corpus" / "clips.jsonl"
MEDIA_PATH = ROOT / "content" / "lesson_media.json"
CARDS_DIR = ROOT / "content" / "cards"
DICTIONARY_PATH = ROOT / "content" / "dictionary" / "seed.json"
CLIENT_DIR = Path(__file__).resolve().parent.parent / "client"

# The client may post these; anything else is ignored by the model.
EVENT_KINDS = ("card_graded", "clip_opened")

# Python's mimetypes does not know .webmanifest on every platform; without this
# some browsers refuse the PWA manifest as application/octet-stream.
mimetypes.add_type("application/manifest+json", ".webmanifest")

# One structured line per request: timestamp, method, route, status, duration.
# A dedicated handler keeps the format stable whether the app runs under
# uvicorn, in tests, or from the CLI. No query string and no headers are logged.
_http_log = logging.getLogger("v5.http")
if not _http_log.handlers:
    _handler = logging.StreamHandler()
    _handler.setFormatter(logging.Formatter("%(message)s"))
    _http_log.addHandler(_handler)
    _http_log.setLevel(logging.INFO)
    _http_log.propagate = False


class ProgressUpdate(BaseModel):
    lesson_id: str = Field(min_length=1)
    # `seg_id` stays first-class for the v5 player. A card or clip event may not
    # have one (a `produce` card has no audio), so it is optional for events.
    seg_id: str | None = Field(default=None, min_length=1)
    position_ms: int = Field(default=0, ge=0)
    completed: bool = False
    event: str | None = None
    detail: dict | None = None


class StudyGrade(BaseModel):
    """One answer to one deck item. Grade 0 is wrong, 5 is easy."""

    item_id: str = Field(min_length=1)
    grade: int = Field(ge=0, le=5)


class StudyWord(BaseModel):
    """A word the learner picked out of a lesson."""

    word: str = Field(min_length=1)
    meaning: str = ""
    lesson_id: str | None = None


class StudyError(BaseModel):
    """A wrong answer from a lesson, written into the error log."""

    kind: str = Field(min_length=1)
    prompt: str = ""
    expected: str = ""
    given: str = ""
    lesson_id: str | None = None
    segment_id: str | None = None


class DictationAttempt(BaseModel):
    """A sentence the learner typed after hearing it."""

    lesson_id: str = Field(min_length=1)
    segment_id: str = Field(min_length=1)
    given: str = ""


class CorpusAttempt(BaseModel):
    """The missing word a learner typed into a corpus sentence."""

    item_id: str = Field(min_length=1)
    given: str = ""


class ShadowAttempt(BaseModel):
    """What the browser's speech recognition heard for a lesson line."""

    lesson_id: str = Field(min_length=1)
    segment_id: str = Field(min_length=1)
    given: str = ""


class PlacementSubmission(BaseModel):
    """The options a learner chose in the placement test, by question id."""

    answers: dict[str, str] = Field(default_factory=dict)


class WritingSubmission(BaseModel):
    """A short learner text to check against the local writing rules."""

    lesson_id: str = Field(min_length=1)
    text: str = ""


def _public_item(item: dict) -> dict:
    """What the client is allowed to see.

    A dictation card and a corpus card must not give the answer away before the
    learner has written it, so their answers stay out until the attempt is scored.
    """
    public = {
        "item_id": item.get("item_id"),
        "kind": item.get("kind"),
        "lesson_id": item.get("lesson_id"),
        "segment_id": item.get("segment_id"),
        "front": item.get("front"),
        "has_audio": bool(item.get("has_audio")),
        "state": item.get("state"),
        "reps": item.get("reps"),
        "lapses": item.get("lapses"),
        "ease": item.get("ease"),
        "interval_days": item.get("interval_days"),
        "due_at": item.get("due_at"),
    }
    if item.get("kind") not in ("dictation", "corpus"):
        public["back"] = item.get("back")
    return public


def assert_loopback(host: str) -> str:
    """Invariant 9: nothing binds to 0.0.0.0. Refuse anything non-loopback."""
    if host in ("localhost", "::1"):
        return host
    try:
        address = ipaddress.ip_address(host)
    except ValueError as exc:
        raise ValueError(f"{host!r} is not an IP address; use 127.0.0.1") from exc
    if not address.is_loopback:
        raise ValueError(f"refusing to bind to {host} — this app is localhost-only")
    return host


_clip_counts: dict[str, tuple[float, int]] = {}


def _count_clips(path: Path) -> int:
    """Cheap, honest corpus size for the KPI tile. Cached by mtime."""
    try:
        mtime = path.stat().st_mtime
    except OSError:
        return 0
    cached = _clip_counts.get(str(path))
    if cached is not None and cached[0] == mtime:
        return cached[1]
    try:
        with path.open(encoding="utf-8") as fh:
            count = sum(1 for line in fh if line.strip())
    except OSError:
        return 0
    _clip_counts[str(path)] = (mtime, count)
    return count


def make_render_fn(catalogue: Catalogue):
    """Bind the pipeline to this app's lesson/audio dirs.

    Without this, an app created with test directories would still render from
    the real `content/` tree — a test could quietly write to production audio.
    """

    def render(lesson_id: str, on_progress) -> RenderOutcome:
        return render_lesson_to_disk(
            lesson_id,
            lessons_dir=catalogue.lessons_dir,
            audio_dir=catalogue.audio_dir,
            on_progress=on_progress,
        )

    return render


def seed_study_deck(
    catalogue: Catalogue,
    study: StudyStore,
    corpus_path: Path | None = None,
    dictionary_path: Path | None = None,
) -> int:
    """Fold the lessons and the corpus bank into the learner's deck.

    Called at start-up, so a new lesson or a reworded line reaches the deck on
    its own — the deck is derived, never a second copy of the content. The
    corpus exercises are derived from the mined clips the same way.
    """
    summaries = catalogue.summaries()
    rendered = {summary.id for summary in summaries if summary.rendered}
    items = build_deck_items(catalogue.lessons_dir, rendered)
    items.extend(
        build_corpus_items(
            Path(corpus_path or CORPUS_PATH),
            Path(dictionary_path or DICTIONARY_PATH),
        )
    )
    return study.seed(items, [summary.id for summary in summaries])


def create_app(
    *,
    lessons_dir: Path | None = None,
    audio_dir: Path | None = None,
    progress_db: Path | None = None,
    voicestudio_url: str = DEFAULT_VOICESTUDIO_URL,
    render_fn=None,
    voices=None,
    client_dir: Path | None = None,
    corpus_path: Path | None = None,
    media_path: Path | None = None,
    cards_dir: Path | None = None,
    dictionary_path: Path | None = None,
    events_db: Path | None = None,
    study_db: Path | None = None,
) -> FastAPI:
    app = FastAPI(
        title="Mannschaft",
        version="6.2.1",
        docs_url="/api/docs",
        openapi_url="/api/openapi.json",
        redoc_url=None,
    )

    catalogue = Catalogue(lessons_dir=lessons_dir, audio_dir=audio_dir)
    store = ProgressStore(progress_db or ROOT / "user" / "progress.sqlite")
    if events_db is None:
        events_db = (
            Path(progress_db).with_name("events.sqlite")
            if progress_db is not None
            else ROOT / "user" / "events.sqlite"
        )
    events = EventStore(events_db)
    study = StudyStore(study_db or ROOT / "user" / "study.sqlite")
    queue = JobQueue(render_fn or make_render_fn(catalogue))

    app.state.catalogue = catalogue
    app.state.progress = store
    app.state.events = events
    app.state.study = study
    app.state.jobs = queue
    app.state.voicestudio_url = voicestudio_url
    app.state.media_path = Path(media_path or MEDIA_PATH)
    app.state.cards_dir = Path(cards_dir or CARDS_DIR)
    app.state.dictionary_path = Path(dictionary_path or DICTIONARY_PATH)

    # The deck follows the content, so it is folded in at start-up.
    seed_study_deck(catalogue, study, corpus_path, app.state.dictionary_path)

    def configured_voices():
        return voices if voices is not None else load_voices()

    @app.middleware("http")
    async def log_requests(request, call_next):
        started = time.perf_counter()
        response = await call_next(request)
        if request.url.path in ("/", "/index.html", "/sw.js", "/manifest.webmanifest"):
            response.headers["Cache-Control"] = "no-cache"
        _http_log.info(
            "ts=%s method=%s route=%s status=%d ms=%.1f",
            datetime.now(UTC).isoformat(timespec="seconds"),
            request.method,
            request.url.path,
            response.status_code,
            (time.perf_counter() - started) * 1000,
        )
        return response

    # ---- meta ----------------------------------------------------------

    @app.get("/api")
    def api_root() -> dict:
        return {"app": "v5", "status": "ok", "docs": "/api/docs"}

    @app.get("/api/health")
    def health() -> dict:
        engine = probe(app.state.voicestudio_url)
        configured = configured_voices()
        missing = missing_profiles(configured)
        summaries = catalogue.summaries()
        return {
            "app": "ok",
            "voicestudio": engine,
            "voices_ok": not missing,
            "missing_voices": missing,
            "lessons": {
                "total": len(summaries),
                "rendered": sum(1 for s in summaries if s.rendered),
            },
            "corpus": {"clips": _count_clips(corpus_path or CORPUS_PATH)},
        }

    # ---- content -------------------------------------------------------

    @app.get("/api/lessons")
    def lessons(
        level: str | None = Query(default=None),
        tag: str | None = Query(default=None),
    ) -> dict:
        rows = catalogue.summaries(level=level, tag=tag)
        return {"lessons": [row.as_dict() for row in rows], "count": len(rows)}

    @app.get("/api/lessons/{lesson_id}")
    def lesson_detail(lesson_id: str) -> dict:
        detail = catalogue.detail(lesson_id)
        if detail is None:
            raise HTTPException(status_code=404, detail=f"no such lesson: {lesson_id}")
        return detail

    # ---- audio (byte-range comes free with FileResponse) ---------------

    @app.get("/api/audio/{lesson_id}")
    def lesson_audio(lesson_id: str) -> FileResponse:
        path = catalogue.audio_path(lesson_id)
        if path is None:
            raise HTTPException(
                status_code=404,
                detail=f"{lesson_id} has no rendered audio — POST /api/render/{lesson_id}",
            )
        return FileResponse(path, media_type="audio/mpeg")

    @app.get("/api/audio/{lesson_id}/lines/{segment_id}")
    def line_audio(lesson_id: str, segment_id: str) -> FileResponse:
        path = catalogue.line_path(lesson_id, segment_id)
        if path is None:
            raise HTTPException(
                status_code=404,
                detail=f"{lesson_id} has no clip {segment_id!r}",
            )
        return FileResponse(path, media_type="audio/mpeg")

    # ---- progress ------------------------------------------------------

    @app.get("/api/progress")
    def get_progress() -> dict:
        return JSONResponse(
            {
                "resume": store.resume(),
                "lessons": store.all(),
                # Additive V6 fields: old clients ignore unknown keys.
                "events": events.recent(50),
                "event_counts": events.counts(),
            },
            headers={"Cache-Control": "no-store"},
        )

    @app.post("/api/progress")
    def post_progress(update: ProgressUpdate) -> dict:
        if catalogue.get(update.lesson_id) is None:
            raise HTTPException(status_code=404, detail=f"no such lesson: {update.lesson_id}")

        if update.event is not None:
            if update.event not in EVENT_KINDS:
                raise HTTPException(
                    status_code=422,
                    detail=f"unknown event {update.event!r}; expected one of {list(EVENT_KINDS)}",
                )
            event = events.add(update.lesson_id, update.event, update.detail)
            if update.seg_id:
                row = store.upsert(
                    update.lesson_id,
                    update.seg_id,
                    update.position_ms,
                    completed=update.completed,
                )
            else:
                row = store.for_lesson(update.lesson_id)
            return {"event": event, "progress": row}

        if not update.seg_id:
            raise HTTPException(status_code=422, detail="seg_id is required for a progress update")
        row = store.upsert(
            update.lesson_id,
            update.seg_id,
            update.position_ms,
            completed=update.completed,
        )
        return {"progress": row}

    # ---- study: deck, error log, daily plan ----------------------------

    @app.get("/api/study/summary")
    def study_summary() -> dict:
        """What the learner owes and what they have already covered."""
        return {"counts": study.summary()}

    @app.get("/api/study/plan")
    def study_plan() -> dict:
        """The plan for today: what is due, what is new, what to read next."""
        counts = study.summary()
        resume = store.resume()
        placement = study.latest_placement()
        next_lesson = None
        if resume:
            summary = catalogue.get(resume["lesson_id"])
            if summary is not None:
                next_lesson = summary.as_dict()
        if next_lesson is None:
            started = {row["lesson_id"] for row in store.all()}
            floor = LEVEL_ORDER.get(placement["level"], 0) if placement else 0
            for summary in catalogue.summaries():
                if summary.id in started:
                    continue
                if LEVEL_ORDER.get(summary.level, 0) < floor:
                    continue
                next_lesson = summary.as_dict()
                break
            if next_lesson is None:
                for summary in catalogue.summaries():
                    if summary.id not in started:
                        next_lesson = summary.as_dict()
                        break
        session_items = counts["due"] + min(counts["new"], NEW_ITEMS_PER_SESSION)
        return {
            "counts": counts,
            "session": {"items": min(session_items, 15), "minutes": 10},
            "next_lesson": next_lesson,
            "placement": placement,
            "errors": study.errors(limit=5),
        }

    @app.get("/api/study/due")
    def study_due(limit: int = Query(default=15, ge=1, le=50)) -> dict:
        """The items to practise now."""
        items = [_public_item(item) for item in study.due_items(limit=limit)]
        return {"items": items, "count": len(items)}

    @app.post("/api/study/grade")
    def study_grade(grade: StudyGrade) -> dict:
        """One answer, one step forward (or back) in the schedule."""
        try:
            updated = study.grade(grade.item_id, grade.grade)
        except KeyError as exc:
            raise HTTPException(status_code=404, detail=f"no such item: {grade.item_id}") from exc
        return {"item": _public_item(updated), "counts": study.summary()}

    @app.post("/api/study/add")
    def study_add(word: StudyWord) -> dict:
        """Put a word the learner picked into the deck."""
        try:
            item = study.add_word(word.word, word.meaning, word.lesson_id)
        except ValueError as exc:
            raise HTTPException(status_code=422, detail=str(exc)) from exc
        return {"item": _public_item(item)}

    @app.get("/api/study/errors")
    def study_errors(limit: int = Query(default=50, ge=1, le=200)) -> dict:
        """The error log: what the learner got wrong and has not cleared yet."""
        rows = study.errors(limit=limit)
        return {"errors": rows, "count": len(rows)}

    @app.post("/api/study/error")
    def study_error(error: StudyError) -> dict:
        """Note a wrong answer from a lesson check."""
        row = study.record_error(
            kind=error.kind,
            prompt=error.prompt,
            expected=error.expected,
            given=error.given,
            lesson_id=error.lesson_id,
            segment_id=error.segment_id,
        )
        return {"error": row}

    @app.post("/api/study/dictation")
    def study_dictation(attempt: DictationAttempt) -> dict:
        """Score a typed sentence against the line the learner heard."""
        detail = catalogue.detail(attempt.lesson_id)
        if detail is None:
            raise HTTPException(status_code=404, detail=f"no such lesson: {attempt.lesson_id}")
        segment = next(
            (item for item in detail["lesson"]["segments"] if item["id"] == attempt.segment_id),
            None,
        )
        if segment is None:
            raise HTTPException(
                status_code=404,
                detail=f"{attempt.lesson_id} has no segment {attempt.segment_id!r}",
            )
        expected = str(segment.get("text") or "")
        result = score_dictation(attempt.given, expected)
        return {
            "correct": result["correct"],
            "close": result["close"],
            "similarity": result["similarity"],
            "expected": expected,
        }

    @app.post("/api/study/corpus")
    def study_corpus(attempt: CorpusAttempt) -> dict:
        """Score the missing word the learner typed into a corpus sentence."""
        item = study.item(attempt.item_id)
        if item is None or item.get("kind") != "corpus":
            raise HTTPException(
                status_code=404, detail=f"no such corpus item: {attempt.item_id}"
            )
        expected = str(item.get("back") or "")
        result = score_dictation(attempt.given, expected)
        return {
            "correct": result["correct"],
            "close": result["close"],
            "similarity": result["similarity"],
            "expected": expected,
        }

    @app.post("/api/study/shadow")
    def study_shadow(attempt: ShadowAttempt) -> dict:
        """Score a spoken line and record the attempt for the skill matrix."""
        detail = catalogue.detail(attempt.lesson_id)
        if detail is None:
            raise HTTPException(status_code=404, detail=f"no such lesson: {attempt.lesson_id}")
        segment = next(
            (item for item in detail["lesson"]["segments"] if item["id"] == attempt.segment_id),
            None,
        )
        if segment is None:
            raise HTTPException(
                status_code=404,
                detail=f"{attempt.lesson_id} has no segment {attempt.segment_id!r}",
            )
        expected = str(segment.get("text") or "")
        result = score_dictation(attempt.given, expected)
        level = str(detail["lesson"].get("level") or attempt.lesson_id.split("-")[0])
        event = study.record_skill_event(
            skill="speaking",
            level=level,
            correct=result["correct"],
            close=result["close"],
            lesson_id=attempt.lesson_id,
            segment_id=attempt.segment_id,
        )
        return {
            "correct": result["correct"],
            "close": result["close"],
            "similarity": result["similarity"],
            "expected": expected,
            "recorded": bool(event),
        }

    @app.get("/api/study/skills")
    def study_skills() -> dict:
        """The skill matrix: practice and accuracy per skill and CEFR level."""
        return build_matrix(study.review_events(), study.skill_events())

    @app.post("/api/writing/check")
    def writing_check(submission: WritingSubmission) -> dict:
        """Check a short learner text with deterministic local rules."""
        detail = catalogue.detail(submission.lesson_id)
        if detail is None:
            raise HTTPException(status_code=404, detail=f"no such lesson: {submission.lesson_id}")
        seed = load_seed(app.state.dictionary_path)
        entries = [entry.model_dump(mode="json") for entry in seed.entries] if seed else []
        return check_text(
            submission.text,
            lesson=detail["lesson"],
            noun_heads=noun_heads(entries),
        )

    # ---- placement test ------------------------------------------------

    @app.get("/api/study/placement")
    def study_placement() -> dict:
        """The placement questions (no answers) and the latest result."""
        questions = build_questions(catalogue.lessons_dir)
        return {
            "questions": [public_question(question) for question in questions],
            "count": len(questions),
            "latest": study.latest_placement(),
        }

    @app.post("/api/study/placement")
    def study_placement_submit(submission: PlacementSubmission) -> dict:
        """Score a placement submission and remember the recommended level."""
        questions = build_questions(catalogue.lessons_dir)
        if not questions:
            raise HTTPException(
                status_code=404,
                detail="no lesson glossaries to build a placement test",
            )
        result = grade_placement(questions, submission.answers)
        saved = study.save_placement(result)
        return {"result": saved}

    # ---- render jobs ---------------------------------------------------

    @app.post("/api/render/{lesson_id}", status_code=202)
    def queue_render(lesson_id: str) -> dict:
        # Pre-flight synchronously so a bad request fails with a useful status
        # instead of becoming a job that reports the same error later.
        try:
            renderable(lesson_id, lessons_dir=catalogue.lessons_dir, voices=configured_voices())
        except LessonNotFound as exc:
            raise HTTPException(status_code=404, detail=str(exc)) from exc
        except ValidationFailed as exc:
            raise HTTPException(
                status_code=422,
                detail={
                    "message": f"{lesson_id} failed validation",
                    "issues": [str(i) for i in exc.issues],
                },
            ) from exc
        except VoicesNotReady as exc:
            raise HTTPException(
                status_code=409,
                detail={"message": str(exc), "missing_voices": exc.missing},
            ) from exc
        except PipelineError as exc:
            raise HTTPException(status_code=400, detail=str(exc)) from exc

        job = queue.submit(lesson_id)
        return {"job": job.as_dict(), "already_active": job.state in ("queued", "running")}

    @app.get("/api/render/{job_id}")
    def render_status(job_id: str) -> dict:
        job = queue.get(job_id)
        if job is None:
            raise HTTPException(status_code=404, detail=f"no such job: {job_id}")
        return job.as_dict()

    # ---- corpus --------------------------------------------------------

    @app.get("/api/corpus/suggest")
    def corpus_suggest(
        level: str | None = Query(default=None),
        situation: str | None = Query(default=None),
        limit: int = Query(default=10, ge=1, le=100),
    ) -> dict:
        from ..corpus.suggest import suggest

        candidates = suggest(
            corpus_path or CORPUS_PATH,
            level=level,
            situation=situation,
            limit=limit,
        )
        result: dict = {"candidates": candidates, "count": len(candidates)}
        if not candidates and not (corpus_path or CORPUS_PATH).exists():
            result["reason"] = "corpus not built yet (M6)"
        return result

    # ---- V6: media, cards, dictionary, journey context -----------------

    @app.get("/api/media/{lesson_id}")
    def lesson_media(lesson_id: str) -> dict:
        if catalogue.get(lesson_id) is None:
            raise HTTPException(status_code=404, detail=f"no such lesson: {lesson_id}")
        manifest = load_manifest_cached(app.state.media_path)
        if manifest is None:
            raise HTTPException(
                status_code=404,
                detail="lesson media not generated — run python -m v5.media.select",
            )
        item = manifest.lessons.get(lesson_id)
        if item is None:
            raise HTTPException(status_code=404, detail=f"no media entry for {lesson_id}")
        picks = ([item.primary] if item.primary else []) + list(item.alternates)
        known = clip_transcripts(corpus_path or CORPUS_PATH)
        transcripts = {
            pick.clip_id: known[pick.clip_id] for pick in picks if pick.clip_id in known
        }
        return {
            "lesson_id": lesson_id,
            "primary": item.primary.model_dump(mode="json") if item.primary else None,
            "alternates": [pick.model_dump(mode="json") for pick in item.alternates],
            "fallback": item.fallback,
            "relevance": item.relevance.model_dump(mode="json"),
            "embed_url": manifest.embed_url(lesson_id),
            "transcripts": transcripts,
        }

    @app.get("/api/cards/{lesson_id}")
    def lesson_cards(lesson_id: str) -> dict:
        if catalogue.get(lesson_id) is None:
            raise HTTPException(status_code=404, detail=f"no such lesson: {lesson_id}")
        path = app.state.cards_dir / f"{lesson_id}.json"
        if not path.exists():
            raise HTTPException(
                status_code=404,
                detail=f"no card deck for {lesson_id} — run python -m v5.cards.build",
            )
        try:
            return json.loads(path.read_text(encoding="utf-8"))
        except (OSError, json.JSONDecodeError) as exc:
            raise HTTPException(status_code=500, detail=f"unreadable deck: {exc}") from exc

    @app.get("/api/dict")
    def dictionary(q: str = Query(default=""), limit: int = Query(default=20, ge=1, le=100)) -> dict:
        payload = dictionary_lookup(q, path=app.state.dictionary_path, limit=limit)
        for entry in payload.get("local", []):
            entry["forms"] = article_paradigm(entry.get("article"))
            entry["attestations"] = attestations(entry, catalogue.lessons_dir)
        return payload

    @app.get("/api/lesson/{lesson_id}/context")
    def lesson_context(lesson_id: str) -> dict:
        detail = catalogue.detail(lesson_id)
        if detail is None:
            raise HTTPException(status_code=404, detail=f"no such lesson: {lesson_id}")
        lesson = detail["lesson"]
        scene = lesson.get("scene") or {}
        manifest = load_manifest_cached(app.state.media_path)
        item = manifest.lessons.get(lesson_id) if manifest else None
        card_count = None
        deck_path = app.state.cards_dir / f"{lesson_id}.json"
        if deck_path.exists():
            try:
                card_count = len(json.loads(deck_path.read_text(encoding="utf-8")).get("cards", []))
            except (OSError, json.JSONDecodeError):
                card_count = None
        return {
            "id": lesson_id,
            "level": lesson.get("level"),
            "title": lesson.get("title"),
            "minutes": lesson.get("minutes"),
            "can_do": {"de": scene.get("can_do_de"), "en": scene.get("can_do_en")},
            "situation_tags": scene.get("situation_tags") or [],
            "grammar_focus": scene.get("grammar_focus") or [],
            "register": scene.get("register"),
            "rendered": bool(detail.get("summary") and detail["summary"].get("rendered")),
            "media": {
                "has_clip": bool(item and item.primary),
                "embed_url": manifest.embed_url(lesson_id) if manifest else None,
                "fallback": item.fallback if item else "rendered_audio",
            },
            "cards": {"count": card_count, "available": card_count is not None},
        }

    # ---- client (mounted last: API routes win, everything else is the PWA) --

    assets = Path(client_dir) if client_dir is not None else CLIENT_DIR
    if (assets / "index.html").exists():
        app.mount("/", StaticFiles(directory=assets, html=True), name="client")

    return app
