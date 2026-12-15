"""Writing practice with offline rule checks.

Six deterministic rules on the learner's own text (length, sentence start,
sentence end, noun capitalisation, spacing, lesson glossary) — no model, no
network. These tests pin the helpers, every rule pass/fail, the API and the
browser screen with its local draft.
"""

from __future__ import annotations

import json
import socket
import threading
import time
import urllib.request

import pytest
import uvicorn
from fastapi.testclient import TestClient

from v5.server import create_app
from v5.server.writing import check_text, noun_heads, split_sentences, words

GOOD_TEXT = (
    "Das Standup beginnt heute um neun Uhr. "
    "Die Anmeldung ist schon fertig und geprüft."
)
LESSON = {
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
            "text": "Das Standup beginnt heute um neun Uhr.",
            "translation": "The standup starts today at nine.",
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
ENTRIES = [
    {"de": "der Zug", "en": "the train", "pos": "noun", "article": "der"},
    {"de": "das Standup", "en": "the standup", "pos": "noun", "article": "das"},
    {"de": "die Anmeldung", "en": "the registration", "pos": "noun", "article": "die"},
    {"de": "perfekt", "en": "perfect", "pos": "noun", "article": "das"},
    {"de": "perfekt", "en": "perfect", "pos": "adjective"},
    {"de": "abhängen von", "en": "to depend on", "pos": "verb"},
]


def _build_app(tmp_path):
    lessons = tmp_path / "lessons"
    lessons.mkdir()
    (lessons / "A1-90.lesson.json").write_text(json.dumps(LESSON), encoding="utf-8")
    seed = tmp_path / "seed.json"
    seed.write_text(json.dumps({"entries": ENTRIES}), encoding="utf-8")
    return create_app(
        lessons_dir=lessons,
        audio_dir=tmp_path / "audio",
        progress_db=tmp_path / "progress.sqlite",
        study_db=tmp_path / "study.sqlite",
        dictionary_path=seed,
    )


@pytest.fixture
def client(tmp_path):
    with TestClient(_build_app(tmp_path)) as test_client:
        yield test_client


def _checks(result: dict) -> dict[str, dict]:
    return {check["id"]: check for check in result["checks"]}


# --------------------------------------------------------------------------
# helpers
# --------------------------------------------------------------------------


def test_split_sentences_keeps_single_letter_abbreviations_together():
    sentences = split_sentences("Ich wohne in Berlin, z. B. am Alex. Das ist schön!")
    assert sentences == [
        "Ich wohne in Berlin, z. B. am Alex.",
        "Das ist schön!",
    ]
    assert split_sentences("   ") == []


def test_words_ignores_digits_and_keeps_hyphenated_compounds():
    assert words("Der Zug fährt 5 Minuten bis Haupt-Bahnhof.") == [
        "Der",
        "Zug",
        "fährt",
        "Minuten",
        "bis",
        "Haupt-Bahnhof",
    ]


def test_noun_heads_skips_words_that_are_also_another_pos():
    heads = noun_heads(ENTRIES)
    assert {"zug", "standup", "anmeldung"} <= heads
    assert "perfekt" not in heads
    assert "abhängen" not in heads


# --------------------------------------------------------------------------
# the rules
# --------------------------------------------------------------------------


def test_a_clean_text_passes_every_rule():
    result = check_text(GOOD_TEXT, lesson=LESSON, noun_heads=noun_heads(ENTRIES))
    assert result["passed"] is True
    assert result["word_count"] == 14
    assert result["sentence_count"] == 2
    assert result["glossary_hits"] == ["das Standup", "die Anmeldung"]
    assert [check["id"] for check in result["checks"]] == [
        "length",
        "sentence_start",
        "sentence_end",
        "noun_caps",
        "spacing",
        "glossary",
    ]
    assert all(check["ok"] for check in result["checks"])


def test_length_requires_enough_words_and_sentences():
    result = check_text(
        "Das Standup beginnt.",
        lesson=LESSON,
        noun_heads=noun_heads(ENTRIES),
    )
    length = _checks(result)["length"]
    assert length["ok"] is False
    assert result["passed"] is False


def test_sentence_start_flags_a_lowercase_first_letter():
    text = (
        "das Standup beginnt heute um neun Uhr. "
        "Die Anmeldung ist schon fertig und geprüft."
    )
    result = check_text(text, lesson=LESSON, noun_heads=noun_heads(ENTRIES))
    start = _checks(result)["sentence_start"]
    assert start["ok"] is False
    assert "das Standup" in start["detail"]


def test_sentence_end_flags_a_missing_full_stop():
    text = (
        "Das Standup beginnt heute um neun Uhr. "
        "Die Anmeldung ist schon fertig und geprüft"
    )
    result = check_text(text, lesson=LESSON, noun_heads=noun_heads(ENTRIES))
    assert _checks(result)["sentence_end"]["ok"] is False


def test_noun_caps_flags_a_lowercase_known_noun():
    text = (
        "Das standup beginnt heute um neun Uhr. "
        "Die Anmeldung ist schon fertig und geprüft."
    )
    result = check_text(text, lesson=LESSON, noun_heads=noun_heads(ENTRIES))
    caps = _checks(result)["noun_caps"]
    assert caps["ok"] is False
    assert "standup" in caps["detail"]


def test_spacing_flags_double_spaces_and_space_before_punctuation():
    text = (
        "Das Standup beginnt heute  um neun Uhr . "
        "Die Anmeldung ist schon fertig und geprüft."
    )
    result = check_text(text, lesson=LESSON, noun_heads=noun_heads(ENTRIES))
    spacing = _checks(result)["spacing"]
    assert spacing["ok"] is False
    assert "doppelte" in spacing["detail"]
    assert "vor Satzzeichen" in spacing["detail"]


def test_glossary_needs_two_lesson_words():
    text = (
        "Der Zug fährt heute um neun Uhr los. "
        "Die Leute warten schon lange am Bahnhof."
    )
    result = check_text(text, lesson=LESSON, noun_heads=noun_heads(ENTRIES))
    glossary = _checks(result)["glossary"]
    assert glossary["ok"] is False
    assert result["glossary_hits"] == []
    assert "mindestens 2" in glossary["detail"]


def test_a_lesson_without_glossary_cannot_pass_the_glossary_rule():
    lesson = dict(LESSON, glossary=[])
    result = check_text(GOOD_TEXT, lesson=lesson, noun_heads=noun_heads(ENTRIES))
    glossary = _checks(result)["glossary"]
    assert glossary["ok"] is False
    assert "kein Glossar" in glossary["detail"]


# --------------------------------------------------------------------------
# the API
# --------------------------------------------------------------------------


def test_the_check_endpoint_returns_every_rule(client):
    response = client.post(
        "/api/writing/check",
        json={"lesson_id": "A1-90", "text": GOOD_TEXT},
    )
    assert response.status_code == 200
    body = response.json()
    assert body["passed"] is True
    assert body["lesson_id"] == "A1-90"
    assert len(body["checks"]) == 6
    assert body["glossary_hits"] == ["das Standup", "die Anmeldung"]


def test_the_check_endpoint_refuses_an_unknown_lesson(client):
    response = client.post(
        "/api/writing/check",
        json={"lesson_id": "Z9-99", "text": GOOD_TEXT},
    )
    assert response.status_code == 404


# --------------------------------------------------------------------------
# the browser
# --------------------------------------------------------------------------


def test_writing_practice_keeps_a_draft_and_checks_in_the_browser(tmp_path):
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

            page.goto(f"{base_url}/#/writing/A1-90", wait_until="load")
            page.wait_for_selector("h1:has-text('Schreiben')", timeout=15_000)
            assert page.input_value("select[aria-label='Lektion wählen']") == "A1-90"
            assert "Standup" in page.inner_text(".writing-prompt")

            page.fill("textarea.writing-text", GOOD_TEXT)
            page.reload(wait_until="load")
            page.wait_for_selector("textarea.writing-text", timeout=15_000)
            assert page.input_value("textarea.writing-text") == GOOD_TEXT

            page.click("button:has-text('Prüfen')")
            page.wait_for_selector("text=Bestanden", timeout=15_000)
            result = page.inner_text(".writing-result")
            assert "14 Wörter" in result
            assert "2 Sätze" in result
            assert page.locator(".writing-checks li.ok").count() == 6
            assert page.locator(".writing-checks li.fail").count() == 0

            assert not failures, failures
            browser.close()
    finally:
        server.should_exit = True
        thread.join(timeout=5)
