"""Shadowing: the browser screen with a mocked speech recogniser and the fallback.

These tests pin the three paths a learner can hit: recognition matches the line,
recognition hears something else and the wrong attempt can be sent to the error
log, and a browser without SpeechRecognition gets the honest self-assessment.
"""

from __future__ import annotations

import json
import socket
import threading
import time
import urllib.request

import pytest
import uvicorn

from v5.server import create_app

LINE_ONE = "Guten Morgen zusammen, wir fangen mit dem Standup an."
LINE_TWO = "Ich habe gestern die Anmeldung fertiggestellt und getestet."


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


@pytest.fixture
def live_app(tmp_path):
    lessons = tmp_path / "lessons"
    lessons.mkdir()
    (lessons / "A1-90.lesson.json").write_text(json.dumps(_lesson()), encoding="utf-8")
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

    yield f"http://127.0.0.1:{port}"

    server.should_exit = True
    thread.join(timeout=5)


FAKE_RECOGNITION = """
window.__shadowTranscript = 'Guten Morgen zusammen, wir fangen mit dem Standup an.';
window.SpeechRecognition = class {
  constructor() { this.lang = ''; this.onresult = null; this.onerror = null; this.onend = null; }
  start() {
    const text = window.__shadowTranscript;
    setTimeout(() => {
      if (this.onresult) this.onresult({ results: [[{ transcript: text }]] });
      if (this.onend) this.onend();
    }, 10);
  }
  abort() {}
  stop() {}
};
"""


def _open_shadow(page, base_url):
    page.goto(base_url, wait_until="load")
    page.evaluate("location.hash = '#/shadow/A1-90'")
    page.wait_for_selector("text=Satz 1 von 2", timeout=15_000)


def test_shadowing_accepts_a_matching_spoken_line(live_app):
    sync_playwright = pytest.importorskip("playwright.sync_api").sync_playwright
    with sync_playwright() as p:
        browser = p.chromium.launch()
        page = browser.new_page()
        page.add_init_script(FAKE_RECOGNITION)
        failures: list[str] = []
        page.on("pageerror", lambda err: failures.append(str(err)))

        _open_shadow(page, live_app)
        page.click("text=Sprechen")
        page.wait_for_selector("text=Sehr gut.", timeout=15_000)
        page.wait_for_selector("text=Erkannt:", timeout=15_000)
        page.click("text=Weiter")
        page.wait_for_selector("text=Satz 2 von 2", timeout=15_000)

        assert not failures, failures
        browser.close()


def test_a_mismatch_can_be_sent_to_the_error_log(live_app):
    sync_playwright = pytest.importorskip("playwright.sync_api").sync_playwright
    with sync_playwright() as p:
        browser = p.chromium.launch()
        page = browser.new_page()
        page.add_init_script(FAKE_RECOGNITION)
        page.add_init_script("window.__shadowTranscript = 'Ganz etwas anderes gesagt';")
        failures: list[str] = []
        page.on("pageerror", lambda err: failures.append(str(err)))

        _open_shadow(page, live_app)
        page.click("text=Sprechen")
        page.wait_for_selector("text=Noch nicht ganz.", timeout=15_000)
        page.click("text=In den Fehlerlog")
        page.wait_for_selector("text=Im Fehlerprotokoll", timeout=15_000)

        with urllib.request.urlopen(f"{live_app}/api/study/errors", timeout=5) as response:
            errors = json.loads(response.read().decode("utf-8"))["errors"]
        assert any(row["kind"] == "shadow" for row in errors)

        assert not failures, failures
        browser.close()


def test_without_recognition_the_screen_offers_self_assessment(live_app):
    sync_playwright = pytest.importorskip("playwright.sync_api").sync_playwright
    with sync_playwright() as p:
        browser = p.chromium.launch()
        page = browser.new_page()
        page.add_init_script(
            "Object.defineProperty(window, 'SpeechRecognition', { value: undefined, configurable: true });"
            "Object.defineProperty(window, 'webkitSpeechRecognition', { value: undefined, configurable: true });"
        )
        failures: list[str] = []
        page.on("pageerror", lambda err: failures.append(str(err)))

        _open_shadow(page, live_app)
        page.wait_for_selector(
            "text=Spracherkennung ist in diesem Browser nicht verfügbar", timeout=15_000
        )
        assert page.query_selector("text=Sprechen") is None
        page.click("text=Gut gesprochen")
        page.wait_for_selector("text=Satz 2 von 2", timeout=15_000)

        assert not failures, failures
        browser.close()
