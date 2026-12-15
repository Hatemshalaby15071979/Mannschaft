"""The placement test: question derivation, grading, storage and the screen.

These tests pin the honest rules: 18 questions (3 per level) from real lesson
glossaries, deterministic options with no answer leak, first-unpassed-level
recommendation, result persistence, and plan integration.
"""

from __future__ import annotations

import json
import socket
import threading
import time
import urllib.request

import pytest
from fastapi.testclient import TestClient

from v5.config import ROOT
from v5.server import create_app
from v5.server.placement import (
    LEVELS,
    build_questions,
    grade_placement,
    public_question,
    recommended_level,
)

LESSONS = ROOT / "content" / "lessons"


def _synthetic_lesson(lesson_id: str = "A1-90", level: str = "A1") -> dict:
    return {
        "id": lesson_id,
        "level": level,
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
                "text": "Guten Morgen zusammen, wir fangen mit dem Standup an.",
                "translation": "Good morning together, we start with the standup.",
                "pause_after_ms": 400,
            },
        ],
        "glossary": [
            {"id": "g_1", "de": "der Zug", "en": "the train", "pos": "noun"},
            {"id": "g_2", "de": "das Haus", "en": "the house", "pos": "noun"},
            {"id": "g_3", "de": "das Brot", "en": "the bread", "pos": "noun"},
            {"id": "g_4", "de": "der Tisch", "en": "the table", "pos": "noun"},
        ],
    }


# --------------------------------------------------------------------------
# pure derivation and grading
# --------------------------------------------------------------------------


def test_real_lessons_yield_eighteen_questions_three_per_level():
    questions = build_questions(LESSONS)
    assert len(questions) == 18
    for level in LEVELS:
        assert len([q for q in questions if q["level"] == level]) == 3
    assert len({q["id"] for q in questions}) == 18
    for question in questions:
        assert question["prompt"]
        assert question["answer"] in question["options"]
        assert len(question["options"]) == 4
        assert len({option.casefold() for option in question["options"]}) == 4


def test_public_question_never_carries_the_answer():
    questions = build_questions(LESSONS)
    for question in questions:
        public = public_question(question)
        assert "answer" not in public
        assert "correct" not in public
        assert public["options"] == question["options"]


def test_questions_are_deterministic():
    first = build_questions(LESSONS)
    second = build_questions(LESSONS)
    assert [q["id"] for q in first] == [q["id"] for q in second]
    assert [q["options"] for q in first] == [q["options"] for q in second]


def test_synthetic_lesson_builds_four_options(tmp_path):
    (tmp_path / "A1-90.lesson.json").write_text(
        json.dumps(_synthetic_lesson()), encoding="utf-8"
    )
    questions = build_questions(tmp_path)
    assert len(questions) == 3
    assert all(len(q["options"]) == 4 for q in questions)
    assert all(q["level"] == "A1" for q in questions)
    assert all("answer" not in public_question(q) for q in questions)


def test_all_correct_recommends_c2():
    questions = build_questions(LESSONS)
    answers = {q["id"]: q["answer"] for q in questions}
    result = grade_placement(questions, answers)
    assert result["score"] == 18
    assert result["total"] == 18
    assert result["level"] == "C2"
    assert all(row["correct"] == row["total"] == 3 for row in result["per_level"])


def test_recommendation_is_the_first_unpassed_level():
    assert recommended_level({level: 3 for level in LEVELS}) == "C2"
    assert recommended_level({"A1": 3, "A2": 3, "B1": 1, "B2": 3, "C1": 3, "C2": 3}) == "B1"
    assert recommended_level({"A1": 1, "A2": 3, "B1": 3, "B2": 3, "C1": 3, "C2": 3}) == "A1"


def test_grade_marks_wrong_and_missing_answers():
    questions = build_questions(LESSONS)
    answers = {q["id"]: q["answer"] for q in questions if q["level"] in ("A1", "A2")}
    result = grade_placement(questions, answers)
    assert result["score"] == 6
    assert result["level"] == "B1"
    details = {row["id"]: row for row in result["details"]}
    wrong = next(row for row in details.values() if not row["correct"])
    assert wrong["given"] == ""
    assert wrong["expected"]


# --------------------------------------------------------------------------
# the API
# --------------------------------------------------------------------------


@pytest.fixture
def client(tmp_path):
    app = create_app(
        progress_db=tmp_path / "progress.sqlite",
        study_db=tmp_path / "study.sqlite",
        corpus_path=tmp_path / "clips.jsonl",
    )
    with TestClient(app) as test_client:
        yield test_client


def test_get_placement_returns_questions_without_answers(client):
    body = client.get("/api/study/placement").json()
    assert body["count"] == 18
    assert len(body["questions"]) == 18
    assert body["latest"] is None
    assert all("answer" not in q and len(q["options"]) == 4 for q in body["questions"])


def test_submit_stores_the_result_and_returns_details(client):
    questions = build_questions(LESSONS)
    answers = {q["id"]: q["answer"] for q in questions}
    response = client.post("/api/study/placement", json={"answers": answers})
    assert response.status_code == 200
    result = response.json()["result"]
    assert result["level"] == "C2"
    assert result["score"] == 18
    assert len(result["details"]) == 18
    assert result["taken_at"]

    latest = client.get("/api/study/placement").json()["latest"]
    assert latest["level"] == "C2"
    assert latest["score"] == 18


def test_submit_with_partial_answers_recommends_the_first_gap(client):
    questions = build_questions(LESSONS)
    answers = {q["id"]: q["answer"] for q in questions if q["level"] in ("A1", "A2")}
    result = client.post("/api/study/placement", json={"answers": answers}).json()["result"]
    assert result["level"] == "B1"
    assert result["score"] == 6


def test_plan_uses_the_placed_level_for_the_next_lesson(client):
    before = client.get("/api/study/plan").json()
    assert before["next_lesson"]["id"] == "A1-01"
    assert before["placement"] is None

    questions = build_questions(LESSONS)
    # Pass A1, A2 and B1, fail B2 → placed at B2.
    answers = {
        q["id"]: q["answer"] if q["level"] in ("A1", "A2", "B1") else "falsch"
        for q in questions
    }
    result = client.post("/api/study/placement", json={"answers": answers}).json()["result"]
    assert result["level"] == "B2"

    after = client.get("/api/study/plan").json()
    assert after["next_lesson"]["id"] == "B2-01"
    assert after["placement"]["level"] == "B2"


# --------------------------------------------------------------------------
# the screen in a browser
# --------------------------------------------------------------------------


def test_the_placement_screen_runs_in_the_browser(tmp_path):
    sync_playwright = pytest.importorskip("playwright.sync_api").sync_playwright
    import uvicorn

    lessons = tmp_path / "lessons"
    lessons.mkdir()
    (lessons / "A1-90.lesson.json").write_text(
        json.dumps(_synthetic_lesson()), encoding="utf-8"
    )
    app = create_app(
        lessons_dir=lessons,
        audio_dir=tmp_path / "audio",
        progress_db=tmp_path / "progress.sqlite",
        study_db=tmp_path / "study.sqlite",
        corpus_path=tmp_path / "clips.jsonl",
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

    try:
        with sync_playwright() as p:
            browser = p.chromium.launch()
            page = browser.new_page()
            failures: list[str] = []
            page.on("pageerror", lambda err: failures.append(str(err)))

            page.goto(f"http://127.0.0.1:{port}", wait_until="load")
            page.evaluate("location.hash = '#/placement'")
            page.wait_for_selector("text=Test starten", timeout=15_000)
            page.click("text=Test starten")
            page.wait_for_selector("text=1 von 3", timeout=15_000)

            for step in range(3):
                page.locator(".placement-options input").first.check()
                label = "Auswerten" if step == 2 else "Weiter"
                page.click(f"text={label}")
                if step < 2:
                    page.wait_for_selector(f"text={step + 2} von 3", timeout=15_000)

            page.wait_for_selector("text=Empfohlene Stufe:", timeout=15_000)
            assert not failures, failures
            browser.close()
    finally:
        server.should_exit = True
        thread.join(timeout=5)
