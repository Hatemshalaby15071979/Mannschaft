"""Dictionary depth: gender/case, article paradigm, lesson attestations, speech.

The seed has no genitive or verb principal parts, so the only table is the
standard definite-article paradigm; the extra context comes from real lesson
sentences. These tests pin the table, the whole-word/phrase attestation search,
the enriched API and the browser screen (including de-DE speech).
"""

from __future__ import annotations

import json
import socket
import threading
import time
import urllib.request
from pathlib import Path

import pytest
import uvicorn
from fastapi.testclient import TestClient

from v5.dictionary.attest import attestations, search_term
from v5.dictionary.forms import article_paradigm
from v5.server import create_app


def _lesson(lesson_id: str, segments: list[dict], glossary: list[dict] | None = None) -> dict:
    return {
        "id": lesson_id,
        "level": lesson_id[:2],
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
        "segments": segments,
        "glossary": glossary or [],
    }


def _write_lesson(directory: Path, lesson: dict) -> None:
    directory.mkdir(parents=True, exist_ok=True)
    (directory / f"{lesson['id']}.lesson.json").write_text(
        json.dumps(lesson), encoding="utf-8"
    )


# --------------------------------------------------------------------------
# the article paradigm
# --------------------------------------------------------------------------


def test_article_paradigm_has_four_cases_for_each_gender():
    masculine = article_paradigm("der")
    assert masculine is not None
    assert masculine["gender"] == "maskulin"
    assert [row["case"] for row in masculine["rows"]] == [
        "Nominativ",
        "Akkusativ",
        "Dativ",
        "Genitiv",
    ]
    assert [row["singular"] for row in masculine["rows"]] == ["der", "den", "dem", "des"]
    assert [row["plural"] for row in masculine["rows"]] == ["die", "die", "den", "der"]

    feminine = article_paradigm("die")
    assert feminine is not None
    assert feminine["gender"] == "feminin"
    assert [row["singular"] for row in feminine["rows"]] == ["die", "die", "der", "der"]

    neuter = article_paradigm("das")
    assert neuter is not None
    assert neuter["gender"] == "neutrum"
    assert [row["singular"] for row in neuter["rows"]] == ["das", "das", "dem", "des"]


def test_article_paradigm_is_none_without_a_known_article():
    assert article_paradigm(None) is None
    assert article_paradigm("") is None
    assert article_paradigm("den") is None


# --------------------------------------------------------------------------
# attestations
# --------------------------------------------------------------------------


def test_search_term_uses_head_word_or_whole_phrase():
    assert search_term({"de": "das Standup", "pos": "noun"}) == "Standup"
    assert search_term({"de": "abhängen von", "pos": "verb"}) == "abhängen"
    assert search_term({"de": "ich bin", "pos": "phrase"}) == "ich bin"
    assert search_term({"de": "abhängig", "pos": "adjective"}) == "abhängig"
    assert search_term({"de": "  ", "pos": "noun"}) is None


def test_attestations_find_whole_words_and_skip_the_own_example(tmp_path):
    lessons = tmp_path / "lessons"
    _write_lesson(
        lessons,
        _lesson(
            "A1-90",
            [
                {
                    "id": "s1",
                    "type": "line",
                    "speaker": "narrator",
                    "text": "Der Zug fährt nach Berlin.",
                },
                {
                    "id": "s2",
                    "type": "line",
                    "speaker": "narrator",
                    "text": "Die Zugabe ist groß.",
                },
            ],
            [
                {
                    "id": "g1",
                    "de": "der Zug",
                    "en": "the train",
                    "pos": "noun",
                    "example_de": "Der Zug hält am Bahnhof.",
                    "example_en": "The train stops at the station.",
                }
            ],
        ),
    )
    entry = {
        "de": "der Zug",
        "pos": "noun",
        "example_de": "Der Zug hält am Bahnhof.",
    }
    rows = attestations(entry, lessons)
    texts = [row["text"] for row in rows]
    assert "Der Zug fährt nach Berlin." in texts
    assert all("Zugabe" not in text for text in texts)
    assert all(row["text"] != entry["example_de"] for row in rows)
    assert rows[0]["lesson_id"] == "A1-90"
    assert rows[0]["segment_id"] == "s1"


def test_attestations_match_phrases_and_respect_the_limit(tmp_path):
    lessons = tmp_path / "lessons"
    _write_lesson(
        lessons,
        _lesson(
            "A2-90",
            [
                {"id": "s1", "type": "line", "speaker": "narrator", "text": "Ich bin Tom."},
                {
                    "id": "s2",
                    "type": "line",
                    "speaker": "narrator",
                    "text": "Ich bin nicht müde.",
                },
                {"id": "s3", "type": "line", "speaker": "narrator", "text": "Bin ich das?"},
            ],
        ),
    )
    entry = {"de": "ich bin", "pos": "phrase"}
    assert len(attestations(entry, lessons, limit=1)) == 1
    rows = attestations(entry, lessons, limit=5)
    texts = [row["text"] for row in rows]
    assert texts == ["Ich bin Tom.", "Ich bin nicht müde."]


def test_attestations_for_a_verb_find_the_infinitive(tmp_path):
    lessons = tmp_path / "lessons"
    _write_lesson(
        lessons,
        _lesson(
            "B1-90",
            [
                {
                    "id": "s1",
                    "type": "line",
                    "speaker": "narrator",
                    "text": "Wir müssen von ihm abhängen.",
                },
                {
                    "id": "s2",
                    "type": "line",
                    "speaker": "narrator",
                    "text": "Davon abhängig ist die Frist.",
                },
            ],
        ),
    )
    rows = attestations({"de": "abhängen von", "pos": "verb"}, lessons)
    assert [row["text"] for row in rows] == ["Wir müssen von ihm abhängen."]


# --------------------------------------------------------------------------
# the API
# --------------------------------------------------------------------------


@pytest.fixture
def client(tmp_path):
    app = create_app(
        progress_db=tmp_path / "progress.sqlite",
        events_db=tmp_path / "events.sqlite",
        study_db=tmp_path / "study.sqlite",
    )
    with TestClient(app) as test_client:
        yield test_client


def test_dictionary_api_enriches_a_noun_with_forms_and_attestations(client):
    body = client.get("/api/dict", params={"q": "der Zug"}).json()
    entry = body["local"][0]
    assert entry["de"] == "der Zug"
    assert entry["forms"]["gender"] == "maskulin"
    assert entry["forms"]["rows"][3] == {
        "case": "Genitiv",
        "singular": "des",
        "plural": "der",
    }
    assert entry["attestations"]
    assert all("Zug" in row["text"] for row in entry["attestations"])
    assert all(row["lesson_id"].startswith(("A", "B", "C")) for row in entry["attestations"])


def test_dictionary_api_leaves_verbs_without_invented_tables(client):
    body = client.get("/api/dict", params={"q": "abhängen"}).json()
    entry = body["local"][0]
    assert entry["de"] == "abhängen von"
    assert entry["forms"] is None
    assert entry["attestations"]


def test_dictionary_api_unknown_word_keeps_links(client):
    body = client.get("/api/dict", params={"q": "flurbelwort"}).json()
    assert body["local"] == []
    assert body["links"]


# --------------------------------------------------------------------------
# the browser
# --------------------------------------------------------------------------

FAKE_SPEECH = """
window.__spoken = [];
window.SpeechSynthesisUtterance = class {
  constructor(text) { this.text = text; this.lang = ''; this.rate = 1; }
};
Object.defineProperty(window, 'speechSynthesis', {
  configurable: true,
  value: {
    speak: (utterance) => window.__spoken.push({ text: utterance.text, lang: utterance.lang }),
    cancel: () => {},
  },
});
"""


def test_the_dictionary_card_shows_forms_attestations_and_speaks(tmp_path):
    sync_playwright = pytest.importorskip("playwright.sync_api").sync_playwright
    app = create_app(
        progress_db=tmp_path / "progress.sqlite",
        events_db=tmp_path / "events.sqlite",
        study_db=tmp_path / "study.sqlite",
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

    base_url = f"http://127.0.0.1:{port}"
    try:
        with sync_playwright() as p:
            browser = p.chromium.launch()
            page = browser.new_page()
            page.add_init_script(FAKE_SPEECH)
            failures: list[str] = []
            page.on("pageerror", lambda err: failures.append(str(err)))

            page.goto(f"{base_url}/#/dict?q=der%20Zug", wait_until="load")
            page.wait_for_selector("h2:has-text('der Zug')", timeout=15_000)
            card = page.locator("article.dict-result").first
            assert "maskulin" in card.inner_text()
            assert "Plural:" in card.inner_text()

            page.click("summary:has-text('Fälle')")
            assert "Nominativ" in card.inner_text()
            assert "Genitiv" in card.inner_text()

            assert "In den Lektionen" in card.inner_text()
            assert page.query_selector("a[href^='#/lesson/']") is not None

            page.click("button:has-text('Wort hören')")
            page.click("button:has-text('Beispiel hören')")
            spoken = page.evaluate("window.__spoken")
            assert spoken[0] == {"text": "der Zug", "lang": "de-DE"}
            assert spoken[1]["lang"] == "de-DE"
            assert "Zug" in spoken[1]["text"]

            assert not failures, failures
            browser.close()
    finally:
        server.should_exit = True
        thread.join(timeout=5)
