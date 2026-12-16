"""The learning loop: spaced repetition, the error log, dictation, the daily plan.

These tests cover the parts that can quietly be wrong: the schedule maths, the rule
that a dictation card never carries its own answer before the attempt, and the rule
that a wrong answer always reaches the error log.
"""

from __future__ import annotations

import json
from pathlib import Path

import pytest
from fastapi.testclient import TestClient

from v5.server import create_app
from v5.server.study import (
    LAPSE_DELAY_SECONDS,
    MIN_EASE,
    NEW_ITEMS_PER_SESSION,
    StudyStore,
    build_deck_items,
    schedule,
    score_dictation,
)

LINE_ONE = "Guten Morgen zusammen, wir fangen mit dem Standup an."
LINE_TWO = "Ich habe gestern die Anmeldung fertiggestellt und getestet."


def _lesson(lesson_id: str = "A1-90") -> dict:
    return {
        "id": lesson_id,
        "level": "A1",
        "title": {"de": "Kurz", "en": "Short"},
        "minutes": 2,
        "scene": {
            "setting_de": "Ein Test.",
            "setting_en": "A test.",
            "register": "neutral",
            "can_do_de": "Ich kann testen.",
            "can_do_en": "I can test.",
            "situation_tags": ["test"],
            "grammar_focus": ["test"],
        },
        "cast": [{"role": "narrator", "voice": "de_narrator_f"}],
        "segments": [
            {
                "id": "s1",
                "type": "line",
                "speaker": "narrator",
                "text": LINE_ONE,
                "translation": "Good morning together, we start with the standup.",
                "pause_after_ms": 400,
            },
            {
                "id": "s2",
                "type": "line",
                "speaker": "narrator",
                "text": LINE_TWO,
                "translation": "I finished and tested the registration yesterday.",
                "pause_after_ms": 400,
            },
            {
                "id": "s3",
                "type": "check",
                "speaker": "narrator",
                "text": "Wie geht es?",
                "translation": "How are you?",
                "answers": ["gut"],
                "answer_pause_ms": 1500,
                "pause_after_ms": 0,
            },
        ],
        "glossary": [
            {
                "id": "g_standup",
                "de": "das Standup",
                "en": "the standup",
                "pos": "noun",
                "example_de": "Das Standup dauert fünfzehn Minuten.",
                "example_en": "The standup lasts fifteen minutes.",
            },
            {
                "id": "g_anmeldung",
                "de": "die Anmeldung",
                "en": "the registration",
                "pos": "noun",
                "example_de": "Die Anmeldung ist fertig.",
                "example_en": "The registration is done.",
            },
        ],
    }


@pytest.fixture
def lessons_dir(tmp_path) -> Path:
    directory = tmp_path / "lessons"
    directory.mkdir()
    (directory / "A1-90.lesson.json").write_text(json.dumps(_lesson()), encoding="utf-8")
    return directory


@pytest.fixture
def store(tmp_path) -> StudyStore:
    return StudyStore(tmp_path / "study.sqlite")


@pytest.fixture
def client(tmp_path, lessons_dir) -> TestClient:
    # A rendered lesson, so the deck holds dictation cards as well as words.
    audio = tmp_path / "audio" / "A1-90"
    audio.mkdir(parents=True)
    (audio / "lesson.mp3").write_bytes(b"fake")
    (audio / "manifest.json").write_text(json.dumps({"lesson_id": "A1-90"}), encoding="utf-8")
    app = create_app(
        lessons_dir=lessons_dir,
        audio_dir=tmp_path / "audio",
        progress_db=tmp_path / "progress.sqlite",
        study_db=tmp_path / "study.sqlite",
        corpus_path=tmp_path / "corpus.jsonl",
    )
    with TestClient(app) as test_client:
        yield test_client


# --------------------------------------------------------------------------
# the schedule
# --------------------------------------------------------------------------


def test_schedule_walks_an_item_further_out():
    now = 1_700_000_000.0
    first = schedule(ease=2.5, interval_days=0, reps=0, lapses=0, state=0, grade=5, now=now)
    assert first.interval_days == 1.0

    second = schedule(
        ease=first.ease,
        interval_days=first.interval_days,
        reps=first.reps,
        lapses=first.lapses,
        state=first.state,
        grade=5,
        now=now,
    )
    assert second.interval_days == 6.0

    third = schedule(
        ease=second.ease,
        interval_days=second.interval_days,
        reps=second.reps,
        lapses=second.lapses,
        state=second.state,
        grade=5,
        now=now,
    )
    assert third.interval_days == pytest.approx(6.0 * second.ease, rel=0.01)
    assert third.reps == 3
    assert third.state == 2  # a reviewed item


def test_a_wrong_grade_sends_the_item_back():
    now = 1_700_000_000.0
    planned = schedule(
        ease=2.5, interval_days=10, reps=3, lapses=0, state=2, grade=0, now=now
    )
    assert planned.reps == 0
    assert planned.lapses == 1
    assert planned.interval_days == 0
    assert planned.due_at == now + LAPSE_DELAY_SECONDS
    assert planned.ease < 2.5


def test_ease_never_falls_below_the_floor():
    ease = 2.5
    for _ in range(20):
        ease = schedule(
            ease=ease, interval_days=0, reps=0, lapses=0, state=0, grade=0, now=0
        ).ease
    assert ease == MIN_EASE


# --------------------------------------------------------------------------
# dictation scoring
# --------------------------------------------------------------------------


def test_dictation_ignores_case_and_punctuation():
    assert score_dictation("Guten Morgen, zusammen!", "Guten Morgen zusammen")["correct"]


def test_dictation_accepts_umlauts_written_as_two_letters():
    assert score_dictation("Gruesse aus Muenchen", "Grüße aus München")["correct"]


def test_dictation_marks_a_different_sentence_as_wrong():
    result = score_dictation("Das Wetter ist schön", LINE_ONE)
    assert result["correct"] is False
    assert result["close"] is False


def test_dictation_of_an_empty_expectation_is_never_correct():
    assert score_dictation("irgendwas", "")["correct"] is False


# --------------------------------------------------------------------------
# the deck
# --------------------------------------------------------------------------


def test_build_deck_items_reads_the_lessons(lessons_dir):
    items = build_deck_items(lessons_dir, {"A1-90"})
    kinds = {item["kind"] for item in items}
    assert kinds == {"recall", "dictation"}
    assert len([item for item in items if item["kind"] == "recall"]) == 2
    assert len([item for item in items if item["kind"] == "dictation"]) == 2
    assert all(item["has_audio"] == 1 for item in items if item["kind"] == "dictation")


def test_a_lesson_without_audio_has_no_dictation_cards(lessons_dir):
    items = build_deck_items(lessons_dir, set())
    assert [item for item in items if item["kind"] == "dictation"] == []
    assert len([item for item in items if item["kind"] == "recall"]) == 2


def test_seeding_keeps_the_schedule_of_an_item(store, lessons_dir):
    items = build_deck_items(lessons_dir, {"A1-90"})
    store.seed(items, ["A1-90"])
    item = store.due_items(limit=1)[0]
    store.grade(item["item_id"], 5)
    before = store.item(item["item_id"])

    store.seed(items, ["A1-90"])  # a restart folds the deck in again

    after = store.item(item["item_id"])
    assert after["reps"] == before["reps"]
    assert after["ease"] == before["ease"]


def test_seeding_drops_items_of_a_lesson_that_is_gone(store, lessons_dir):
    store.seed(build_deck_items(lessons_dir, {"A1-90"}), ["A1-90"])
    assert store.summary()["total"] > 0

    store.seed(build_deck_items(lessons_dir, {"A1-90"}), ["B1-01"])

    assert store.summary()["total"] == 0


def test_seeding_drops_an_item_the_content_stopped_producing(store, lessons_dir):
    """A renumbered glossary id must not sit in the deck for ever.

    The lesson-level delete cannot see it — the lesson still exists — so the
    real `user/study.sqlite` carried one such row (`recall:A1-01:g1`, front
    "Test") from the pilot era and the live deck counted one card more than the
    content produces.
    """
    items = build_deck_items(lessons_dir, {"A1-90"})
    store.seed(items, ["A1-90"])
    kept = items[0]
    store.grade(kept["item_id"], 5)

    renumbered = [item for item in items if item["item_id"] != kept["item_id"]]
    store.seed(renumbered, ["A1-90"])

    assert store.item(kept["item_id"]) is None
    assert store.summary()["total"] == len(renumbered)


def test_due_items_caps_the_new_items(store):
    store.seed(
        [
            {
                "item_id": f"recall:{index}",
                "kind": "recall",
                "lesson_id": "A1-90",
                "front": f"Wort {index}",
                "back": "word",
            }
            for index in range(30)
        ],
        ["A1-90"],
    )
    assert len(store.due_items(limit=50)) == NEW_ITEMS_PER_SESSION


def test_a_wrong_grade_writes_into_the_error_log(store, lessons_dir):
    store.seed(build_deck_items(lessons_dir, {"A1-90"}), ["A1-90"])
    item = store.due_items(limit=1)[0]
    store.grade(item["item_id"], 0)

    errors = store.errors()
    assert len(errors) == 1
    assert errors[0]["item_id"] == item["item_id"]
    assert store.summary()["errors"] == 1


def test_a_good_grade_writes_no_error(store, lessons_dir):
    store.seed(build_deck_items(lessons_dir, {"A1-90"}), ["A1-90"])
    item = store.due_items(limit=1)[0]
    store.grade(item["item_id"], 5)

    assert store.errors() == []


def test_a_word_the_learner_picked_lands_in_the_deck(store):
    item = store.add_word("die Anmeldung", "the registration")
    assert item["kind"] == "word"
    assert item["front"] == "die Anmeldung"
    assert store.item(item["item_id"])["back"] == "the registration"


# --------------------------------------------------------------------------
# the API
# --------------------------------------------------------------------------


def test_summary_counts_the_deck(client):
    body = client.get("/api/study/summary").json()
    assert body["counts"]["total"] == 4  # two words, two sentences
    assert body["counts"]["new"] == 4


def test_due_items_never_carry_the_dictation_answer(client):
    body = client.get("/api/study/due").json()
    dictation = [item for item in body["items"] if item["kind"] == "dictation"]
    recall = [item for item in body["items"] if item["kind"] == "recall"]
    assert dictation and recall
    assert all("back" not in item for item in dictation)
    assert all(item["back"] for item in recall)


def test_grading_moves_the_item_and_records_the_error(client):
    item = client.get("/api/study/due").json()["items"][0]
    response = client.post("/api/study/grade", json={"item_id": item["item_id"], "grade": 0})
    assert response.status_code == 200
    assert response.json()["item"]["reps"] == 0

    errors = client.get("/api/study/errors").json()
    assert errors["count"] == 1


def test_grading_an_unknown_item_is_refused(client):
    response = client.post("/api/study/grade", json={"item_id": "recall:nope", "grade": 3})
    assert response.status_code == 404


def test_a_grade_outside_the_scale_is_refused(client):
    item = client.get("/api/study/due").json()["items"][0]
    response = client.post("/api/study/grade", json={"item_id": item["item_id"], "grade": 9})
    assert response.status_code == 422


def test_dictation_scores_a_typed_sentence(client):
    response = client.post(
        "/api/study/dictation",
        json={
            "lesson_id": "A1-90",
            "segment_id": "s1",
            "given": "Guten Morgen zusammen, wir fangen mit dem Standup an.",
        },
    )
    body = response.json()
    assert body["correct"] is True
    assert body["expected"] == LINE_ONE

    wrong = client.post(
        "/api/study/dictation",
        json={"lesson_id": "A1-90", "segment_id": "s1", "given": "Guten Abend"},
    ).json()
    assert wrong["correct"] is False


def test_dictation_of_an_unknown_segment_is_refused(client):
    response = client.post(
        "/api/study/dictation",
        json={"lesson_id": "A1-90", "segment_id": "s99", "given": "irgendwas"},
    )
    assert response.status_code == 404


def test_a_word_can_be_added_through_the_api(client):
    response = client.post(
        "/api/study/add", json={"word": "die Anmeldung", "meaning": "the registration"}
    )
    assert response.status_code == 200
    assert response.json()["item"]["kind"] == "word"


def test_adding_an_empty_word_is_refused(client):
    response = client.post("/api/study/add", json={"word": ""})
    assert response.status_code == 422


def test_the_plan_names_the_next_lesson(client):
    body = client.get("/api/study/plan").json()
    assert body["next_lesson"]["id"] == "A1-90"
    assert body["session"]["items"] == 4
    assert body["counts"]["new"] == 4


def test_a_wrong_lesson_check_can_be_logged(client):
    response = client.post(
        "/api/study/error",
        json={
            "kind": "check",
            "prompt": "Wie geht es?",
            "expected": "gut",
            "given": "schlecht",
            "lesson_id": "A1-90",
            "segment_id": "s3",
        },
    )
    assert response.status_code == 200
    assert client.get("/api/study/errors").json()["count"] == 1


# --------------------------------------------------------------------------
# the screen in a browser
# --------------------------------------------------------------------------


@pytest.fixture
def live_app(tmp_path, lessons_dir):
    """The app on an ephemeral port, for the browser test."""
    import socket
    import threading
    import time
    import urllib.request

    import uvicorn

    audio = tmp_path / "audio" / "A1-90"
    (audio / "lines").mkdir(parents=True)
    (audio / "lesson.mp3").write_bytes(b"not real audio")
    (audio / "manifest.json").write_text(json.dumps({"lesson_id": "A1-90"}), encoding="utf-8")
    for segment in ("s1", "s2"):
        (audio / "lines" / f"{segment}.mp3").write_bytes(b"not real audio")

    app = create_app(
        lessons_dir=lessons_dir,
        audio_dir=tmp_path / "audio",
        progress_db=tmp_path / "progress.sqlite",
        study_db=tmp_path / "study.sqlite",
        corpus_path=tmp_path / "corpus.jsonl",
    )
    with socket.socket() as probe:
        probe.bind(("127.0.0.1", 0))
        port = probe.getsockname()[1]
    server = uvicorn.Server(uvicorn.Config(app, host="127.0.0.1", port=port, log_level="error"))
    thread = threading.Thread(target=server.run, daemon=True)
    thread.start()
    deadline = time.time() + 15
    while time.time() < deadline:
        try:
            urllib.request.urlopen(f"http://127.0.0.1:{port}/api/health", timeout=0.5)
            break
        except Exception:
            time.sleep(0.1)
    else:
        pytest.fail("server did not come up")

    yield f"http://127.0.0.1:{port}"

    server.should_exit = True
    thread.join(timeout=5)


def test_the_session_screen_runs_in_the_browser(live_app):
    """The screen a learner actually sees: open it, practise, grade, move on."""
    sync_playwright = pytest.importorskip("playwright.sync_api").sync_playwright
    with sync_playwright() as p:
        browser = p.chromium.launch()
        page = browser.new_page()
        failures: list[str] = []
        page.on("pageerror", lambda err: failures.append(str(err)))

        page.goto(live_app, wait_until="load")
        page.evaluate("location.hash = '#/session'")
        page.wait_for_selector("text=Session starten", timeout=15_000)
        page.click("text=Session starten")
        page.wait_for_selector(".card", timeout=15_000)

        if page.query_selector(".card input"):
            # A dictation card: write the sentence down and check it.
            page.fill(".card input", LINE_ONE)
            page.click("text=Prüfen")
            page.wait_for_selector("text=Richtig.", timeout=15_000)
        else:
            # A recall card: show the answer first.
            page.click("text=Antwort zeigen")
            page.wait_for_selector(".card-answer", timeout=15_000)

        page.click("text=Okay")
        page.wait_for_selector("text=2 von", timeout=15_000)

        assert not failures, failures
        browser.close()


CORPUS_SENTENCE = "Der Zug fährt morgen früh nach Berlin."


@pytest.fixture
def live_corpus_app(tmp_path, lessons_dir):
    """The app on an ephemeral port with one synthetic corpus sentence."""
    import socket
    import threading
    import time
    import urllib.request

    import uvicorn

    audio = tmp_path / "audio" / "A1-90"
    (audio / "lines").mkdir(parents=True)
    (audio / "lesson.mp3").write_bytes(b"not real audio")
    (audio / "manifest.json").write_text(json.dumps({"lesson_id": "A1-90"}), encoding="utf-8")
    for segment in ("s1", "s2"):
        (audio / "lines" / f"{segment}.mp3").write_bytes(b"not real audio")

    corpus = tmp_path / "corpus.jsonl"
    corpus.write_text(
        json.dumps(
            {
                "clip_id": "eg:test:0.0-5.0",
                "video_id": "test",
                "situation": "transport",
                "text_de": CORPUS_SENTENCE,
            }
        )
        + "\n",
        encoding="utf-8",
    )
    dictionary = tmp_path / "seed.json"
    dictionary.write_text(
        json.dumps({"entries": [{"de": "der Zug", "en": "the train", "pos": "noun"}]}),
        encoding="utf-8",
    )
    app = create_app(
        lessons_dir=lessons_dir,
        audio_dir=tmp_path / "audio",
        progress_db=tmp_path / "progress.sqlite",
        study_db=tmp_path / "study.sqlite",
        corpus_path=corpus,
        dictionary_path=dictionary,
    )
    with socket.socket() as probe:
        probe.bind(("127.0.0.1", 0))
        port = probe.getsockname()[1]
    server = uvicorn.Server(uvicorn.Config(app, host="127.0.0.1", port=port, log_level="error"))
    thread = threading.Thread(target=server.run, daemon=True)
    thread.start()
    deadline = time.time() + 15
    while time.time() < deadline:
        try:
            urllib.request.urlopen(f"http://127.0.0.1:{port}/api/health", timeout=0.5)
            break
        except Exception:
            time.sleep(0.1)
    else:
        pytest.fail("server did not come up")

    yield f"http://127.0.0.1:{port}"

    server.should_exit = True
    thread.join(timeout=5)


def test_the_corpus_card_runs_in_the_browser(live_corpus_app):
    """A real corpus sentence with a missing word: type it, check it, grade it."""
    sync_playwright = pytest.importorskip("playwright.sync_api").sync_playwright
    with sync_playwright() as p:
        browser = p.chromium.launch()
        page = browser.new_page()
        failures: list[str] = []
        page.on("pageerror", lambda err: failures.append(str(err)))

        page.goto(live_corpus_app, wait_until="load")
        page.evaluate("location.hash = '#/session'")
        page.wait_for_selector("text=Session starten", timeout=15_000)
        page.click("text=Session starten")
        page.wait_for_selector(".card", timeout=15_000)
        assert page.inner_text(".card-kind") == "Lückentext"
        assert "___" in page.inner_text(".card-prompt")

        page.fill(".card input", "Zug")
        page.click("text=Prüfen")
        page.wait_for_selector("text=Richtig.", timeout=15_000)
        page.click("text=Okay")
        page.wait_for_selector("text=2 von", timeout=15_000)

        assert not failures, failures
        browser.close()
