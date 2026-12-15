"""The skill matrix: practice and accuracy per skill and CEFR level.

The pure derivation is pinned here (mapping, totals, ignored rows, no fake
rates), then the API: a graded dictation, corpus card or recall card fills the
right cells, and POST /api/study/shadow records a speaking attempt.
"""

from __future__ import annotations

import json
import socket
import sqlite3
import threading
import time
import urllib.request

import pytest
import uvicorn
from fastapi.testclient import TestClient

from v5.server import create_app
from v5.server.skills import LEVELS, build_matrix
from v5.server.study import StudyStore

LINE_ONE = "Guten Morgen zusammen, wir fangen mit dem Standup an."
LINE_TWO = "Ich habe gestern die Anmeldung fertiggestellt und getestet."
ENTRIES = [{"de": "der Zug", "en": "the train", "pos": "noun"}]


def _lesson() -> dict:
    return {
        "id": "A1-90",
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


def _build_app(tmp_path):
    lessons = tmp_path / "lessons"
    lessons.mkdir()
    (lessons / "A1-90.lesson.json").write_text(json.dumps(_lesson()), encoding="utf-8")
    audio = tmp_path / "audio" / "A1-90"
    audio.mkdir(parents=True)
    (audio / "lesson.mp3").write_bytes(b"fake")
    (audio / "manifest.json").write_text(json.dumps({"lesson_id": "A1-90"}), encoding="utf-8")
    clips = tmp_path / "clips.jsonl"
    clips.write_text(
        json.dumps(
            {
                "clip_id": "eg:vid0:0.0-5.0",
                "video_id": "vid0",
                "situation": "transport",
                "text_de": "Der Zug fährt morgen früh nach Berlin.",
            }
        )
        + "\n",
        encoding="utf-8",
    )
    seed = tmp_path / "seed.json"
    seed.write_text(json.dumps({"entries": ENTRIES}), encoding="utf-8")
    return create_app(
        lessons_dir=lessons,
        audio_dir=tmp_path / "audio",
        progress_db=tmp_path / "progress.sqlite",
        study_db=tmp_path / "study.sqlite",
        corpus_path=clips,
        dictionary_path=seed,
    )


@pytest.fixture
def client(tmp_path):
    with TestClient(_build_app(tmp_path)) as test_client:
        yield test_client


def _due(client, kind):
    body = client.get("/api/study/due", params={"limit": 50}).json()
    return next(item for item in body["items"] if item["kind"] == kind)


# --------------------------------------------------------------------------
# the derivation
# --------------------------------------------------------------------------


def test_an_empty_matrix_has_every_cell_without_a_fake_rate():
    data = build_matrix([], [])
    assert data["levels"] == list(LEVELS)
    assert [skill["id"] for skill in data["skills"]] == [
        "listening",
        "reading",
        "writing",
        "speaking",
    ]
    assert data["attempts"] == 0
    for skill in data["skills"]:
        for level in LEVELS:
            cell = data["matrix"][skill["id"]][level]
            assert cell == {"attempts": 0, "correct": 0, "rate": None}
        assert data["totals"][skill["id"]] == {"attempts": 0, "correct": 0, "rate": None}


def test_a_dictation_counts_for_listening_and_writing():
    data = build_matrix([{"kind": "dictation", "level": "A1", "correct": 1}], [])
    assert data["matrix"]["listening"]["A1"] == {"attempts": 1, "correct": 1, "rate": 1.0}
    assert data["matrix"]["writing"]["A1"] == {"attempts": 1, "correct": 1, "rate": 1.0}
    assert data["matrix"]["reading"]["A1"]["attempts"] == 0
    assert data["matrix"]["speaking"]["A1"]["attempts"] == 0


def test_a_corpus_cloze_counts_for_reading_and_writing():
    data = build_matrix(
        [
            {"kind": "corpus", "level": "B1", "correct": 0},
            {"kind": "recall", "level": "A2", "correct": 1},
        ],
        [],
    )
    assert data["matrix"]["reading"]["B1"] == {"attempts": 1, "correct": 0, "rate": 0.0}
    assert data["matrix"]["writing"]["B1"] == {"attempts": 1, "correct": 0, "rate": 0.0}
    assert data["matrix"]["reading"]["A2"] == {"attempts": 1, "correct": 1, "rate": 1.0}
    assert data["matrix"]["writing"]["A2"]["attempts"] == 0


def test_shadow_events_fill_speaking_and_unknown_rows_are_ignored():
    data = build_matrix(
        [
            {"kind": "mystery", "level": "A1", "correct": 1},
            {"kind": "recall", "level": "Z0", "correct": 1},
        ],
        [
            {"skill": "speaking", "level": "B2", "correct": 1},
            {"skill": "speaking", "level": "B2", "correct": 0},
            {"skill": "speaking", "level": "X9", "correct": 1},
            {"skill": "dancing", "level": "A1", "correct": 1},
        ],
    )
    assert data["matrix"]["speaking"]["B2"] == {
        "attempts": 2,
        "correct": 1,
        "rate": 0.5,
    }
    assert data["attempts"] == 2


def test_totals_sum_the_levels_of_one_skill():
    data = build_matrix(
        [
            {"kind": "dictation", "level": "A1", "correct": 1},
            {"kind": "dictation", "level": "A2", "correct": 0},
        ],
        [],
    )
    assert data["totals"]["listening"] == {"attempts": 2, "correct": 1, "rate": 0.5}
    assert data["totals"]["writing"] == {"attempts": 2, "correct": 1, "rate": 0.5}
    assert data["attempts"] == 4


# --------------------------------------------------------------------------
# the store migration
# --------------------------------------------------------------------------


def test_an_old_database_gains_the_level_column(tmp_path):
    path = tmp_path / "old.sqlite"
    conn = sqlite3.connect(path)
    conn.executescript(
        """
        CREATE TABLE study_item (
            item_id TEXT PRIMARY KEY, kind TEXT NOT NULL, lesson_id TEXT,
            segment_id TEXT, front TEXT NOT NULL, back TEXT NOT NULL,
            has_audio INTEGER NOT NULL DEFAULT 0, ease REAL NOT NULL DEFAULT 2.5,
            interval_days REAL NOT NULL DEFAULT 0, reps INTEGER NOT NULL DEFAULT 0,
            lapses INTEGER NOT NULL DEFAULT 0, state INTEGER NOT NULL DEFAULT 0,
            due_at REAL NOT NULL DEFAULT 0, last_grade INTEGER,
            created_at TEXT NOT NULL
        );
        """
    )
    conn.close()

    store = StudyStore(path)
    store.seed(
        [
            {
                "item_id": "recall:A1-90:g1",
                "kind": "recall",
                "lesson_id": "A1-90",
                "segment_id": None,
                "level": "A1",
                "front": "das Standup",
                "back": "the standup",
                "has_audio": 0,
            }
        ],
        ["A1-90"],
    )
    assert store.item("recall:A1-90:g1")["level"] == "A1"


# --------------------------------------------------------------------------
# the API
# --------------------------------------------------------------------------


def test_the_matrix_endpoint_starts_empty(client):
    body = client.get("/api/study/skills").json()
    assert body["attempts"] == 0
    assert body["levels"] == list(LEVELS)
    assert {skill["label"] for skill in body["skills"]} == {
        "Hören",
        "Lesen",
        "Schreiben",
        "Sprechen",
    }
    assert body["matrix"]["listening"]["A1"]["rate"] is None


def test_grading_a_dictation_fills_listening_and_writing(client):
    item = _due(client, "dictation")
    client.post("/api/study/grade", json={"item_id": item["item_id"], "grade": 5})
    body = client.get("/api/study/skills").json()
    assert body["matrix"]["listening"]["A1"] == {"attempts": 1, "correct": 1, "rate": 1.0}
    assert body["matrix"]["writing"]["A1"] == {"attempts": 1, "correct": 1, "rate": 1.0}
    assert body["matrix"]["reading"]["A1"]["attempts"] == 0
    assert body["matrix"]["speaking"]["A1"]["attempts"] == 0


def test_grading_a_corpus_card_fills_reading_and_writing(client):
    item = _due(client, "corpus")
    assert item["kind"] == "corpus"
    client.post("/api/study/grade", json={"item_id": item["item_id"], "grade": 0})
    body = client.get("/api/study/skills").json()
    assert body["matrix"]["reading"]["A2"] == {"attempts": 1, "correct": 0, "rate": 0.0}
    assert body["matrix"]["writing"]["A2"] == {"attempts": 1, "correct": 0, "rate": 0.0}
    assert body["matrix"]["listening"]["A2"]["attempts"] == 0


def test_grading_a_recall_card_fills_reading(client):
    item = _due(client, "recall")
    client.post("/api/study/grade", json={"item_id": item["item_id"], "grade": 3})
    body = client.get("/api/study/skills").json()
    assert body["matrix"]["reading"]["A1"] == {"attempts": 1, "correct": 1, "rate": 1.0}
    assert body["matrix"]["listening"]["A1"]["attempts"] == 0


def test_the_shadow_endpoint_scores_and_records_speaking(client):
    right = client.post(
        "/api/study/shadow",
        json={"lesson_id": "A1-90", "segment_id": "s1", "given": LINE_ONE},
    ).json()
    assert right["correct"] is True
    assert right["recorded"] is True
    assert right["expected"] == LINE_ONE

    wrong = client.post(
        "/api/study/shadow",
        json={"lesson_id": "A1-90", "segment_id": "s1", "given": "Ganz etwas anderes"},
    ).json()
    assert wrong["correct"] is False
    assert wrong["recorded"] is True

    body = client.get("/api/study/skills").json()
    assert body["matrix"]["speaking"]["A1"] == {
        "attempts": 2,
        "correct": 1,
        "rate": 0.5,
    }
    assert body["matrix"]["listening"]["A1"]["attempts"] == 0


def test_the_shadow_endpoint_refuses_unknown_lessons_and_segments(client):
    missing_lesson = client.post(
        "/api/study/shadow",
        json={"lesson_id": "Z9-99", "segment_id": "s1", "given": LINE_ONE},
    )
    assert missing_lesson.status_code == 404
    missing_segment = client.post(
        "/api/study/shadow",
        json={"lesson_id": "A1-90", "segment_id": "nope", "given": LINE_ONE},
    )
    assert missing_segment.status_code == 404
    assert client.get("/api/study/skills").json()["attempts"] == 0


# --------------------------------------------------------------------------
# the browser
# --------------------------------------------------------------------------


def test_the_skill_matrix_runs_in_the_browser(tmp_path):
    sync_playwright = pytest.importorskip("playwright.sync_api").sync_playwright
    app = _build_app(tmp_path)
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

    base_url = f"http://127.0.0.1:{port}"
    try:
        with sync_playwright() as p:
            browser = p.chromium.launch()
            page = browser.new_page()
            failures: list[str] = []
            page.on("pageerror", lambda err: failures.append(str(err)))

            page.goto(base_url, wait_until="load")
            page.evaluate("location.hash = '#/skills'")
            page.wait_for_selector("text=Noch keine Versuche", timeout=15_000)
            assert page.query_selector("th:has-text('Hören')") is not None
            assert page.query_selector("th:has-text('A1')") is not None

            # Record one dictation review and one spoken line through the API.
            due = json.loads(
                urllib.request.urlopen(f"{base_url}/api/study/due?limit=50", timeout=5)
                .read()
                .decode("utf-8")
            )["items"]
            dictation = next(item for item in due if item["kind"] == "dictation")
            request = urllib.request.Request(
                f"{base_url}/api/study/grade",
                data=json.dumps({"item_id": dictation["item_id"], "grade": 5}).encode("utf-8"),
                headers={"Content-Type": "application/json"},
                method="POST",
            )
            urllib.request.urlopen(request, timeout=5).read()
            request = urllib.request.Request(
                f"{base_url}/api/study/shadow",
                data=json.dumps(
                    {"lesson_id": "A1-90", "segment_id": "s1", "given": LINE_ONE}
                ).encode("utf-8"),
                headers={"Content-Type": "application/json"},
                method="POST",
            )
            urllib.request.urlopen(request, timeout=5).read()

            page.reload(wait_until="load")
            page.wait_for_selector("text=1/1 · 100 %", timeout=15_000)
            assert page.query_selector("text=Noch keine Versuche") is None
            body_text = page.inner_text("table.skill-matrix")
            assert "Hören" in body_text and "Sprechen" in body_text

            assert not failures, failures
            browser.close()
    finally:
        server.should_exit = True
        thread.join(timeout=5)
