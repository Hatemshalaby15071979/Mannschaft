"""Offline corpus clips: the clip screen without the internet.

The YouTube embed needs a network and is never cached by design. The transcript
is already local, so `GET /api/media/{lesson_id}` now carries it per pick and
the clip screen falls back to it — readable and spoken via browser de-DE
speech — when the browser is offline. No media is downloaded or re-hosted.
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

from v5.config import ROOT
from v5.corpus.bank import clip_transcripts
from v5.server import create_app

CORPUS = ROOT / "content" / "corpus" / "clips.jsonl"


def _real_app(tmp_path):
    return create_app(
        progress_db=tmp_path / "progress.sqlite",
        study_db=tmp_path / "study.sqlite",
    )


@pytest.fixture
def client(tmp_path):
    with TestClient(_real_app(tmp_path)) as test_client:
        yield test_client


# --------------------------------------------------------------------------
# the transcript lookup
# --------------------------------------------------------------------------


def test_clip_transcripts_maps_ids_and_skips_bad_lines(tmp_path):
    path = tmp_path / "clips.jsonl"
    path.write_text(
        "\n".join(
            [
                json.dumps({"clip_id": "eg:aaa:1.0-5.0", "text_de": "Der Zug fährt."}),
                "not json",
                json.dumps({"clip_id": "eg:bbb:1.0-5.0", "text_de": "  "}),
                json.dumps({"clip_id": "eg:ccc:1.0-5.0", "text_de": "Guten Morgen."}),
            ]
        ),
        encoding="utf-8",
    )
    assert clip_transcripts(path) == {
        "eg:aaa:1.0-5.0": "Der Zug fährt.",
        "eg:ccc:1.0-5.0": "Guten Morgen.",
    }
    assert clip_transcripts(tmp_path / "missing.jsonl") == {}


# --------------------------------------------------------------------------
# the API
# --------------------------------------------------------------------------


def test_media_api_carries_transcripts_for_primary_and_alternates(client):
    body = client.get("/api/media/A1-01").json()
    primary = body["primary"]
    assert primary is not None
    assert body["embed_url"].startswith("https://www.youtube-nocookie.com/embed/")
    transcripts = body["transcripts"]
    assert primary["clip_id"] in transcripts
    assert transcripts[primary["clip_id"]].strip()
    for alt in body["alternates"]:
        assert alt["clip_id"] in transcripts
        assert transcripts[alt["clip_id"]].strip()


def test_media_api_transcript_matches_the_real_clip_text(client):
    expected = clip_transcripts(CORPUS)
    body = client.get("/api/media/A1-01").json()
    primary = body["primary"]
    assert body["transcripts"][primary["clip_id"]] == expected[primary["clip_id"]]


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

FAKE_ONLINE = """
window.__online = true;
Object.defineProperty(navigator, 'onLine', {
  configurable: true,
  get: () => window.__online,
});
"""


def _serve(app):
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
    return server, thread, f"http://127.0.0.1:{port}"


def test_clip_screen_shows_the_local_transcript_and_speaks_it(tmp_path):
    sync_playwright = pytest.importorskip("playwright.sync_api").sync_playwright
    app = _real_app(tmp_path)
    server, thread, base_url = _serve(app)
    try:
        with sync_playwright() as p:
            browser = p.chromium.launch()
            page = browser.new_page()
            page.add_init_script(FAKE_SPEECH)
            page.add_init_script(FAKE_ONLINE)
            failures: list[str] = []
            page.on("pageerror", lambda err: failures.append(str(err)))

            page.goto(f"{base_url}/#/clip/A1-01", wait_until="load")
            page.wait_for_selector("h2:has-text('Transkript des Clips')", timeout=15_000)
            assert page.locator(".clip-frame iframe").count() == 1
            src = page.locator(".clip-frame iframe").get_attribute("src")
            assert "youtube-nocookie.com/embed/" in src
            first_text = page.inner_text(".clip-transcript-text")
            assert first_text.strip()

            page.click("button:has-text('Vorlesen')")
            spoken = page.evaluate("window.__spoken")
            assert spoken[0] == {"text": first_text, "lang": "de-DE"}

            page.click("button:has-text('Anderer Clip')")
            page.wait_for_timeout(200)
            second_text = page.inner_text(".clip-transcript-text")
            assert second_text != first_text
            assert page.locator(".clip-frame iframe").get_attribute("src") != src

            assert not failures, failures
            browser.close()
    finally:
        server.should_exit = True
        thread.join(timeout=5)


def test_clip_screen_falls_back_to_the_transcript_when_offline(tmp_path):
    sync_playwright = pytest.importorskip("playwright.sync_api").sync_playwright
    app = _real_app(tmp_path)
    server, thread, base_url = _serve(app)
    try:
        with sync_playwright() as p:
            browser = p.chromium.launch()
            page = browser.new_page()
            page.add_init_script(FAKE_SPEECH)
            page.add_init_script(FAKE_ONLINE)
            failures: list[str] = []
            page.on("pageerror", lambda err: failures.append(str(err)))

            page.goto(f"{base_url}/#/clip/A1-01", wait_until="load")
            page.wait_for_selector("h2:has-text('Transkript des Clips')", timeout=15_000)
            assert page.locator(".clip-frame iframe").count() == 1

            page.evaluate("window.__online = false; window.dispatchEvent(new Event('offline'))")
            page.wait_for_selector(".clip-offline", timeout=5_000)
            assert page.locator(".clip-frame iframe").count() == 0
            assert "Offline." in page.inner_text(".clip-offline")
            assert "Transkript des Clips" in page.inner_text(".clip-transcript")

            transcript = page.inner_text(".clip-transcript-text")
            page.click("button:has-text('Vorlesen')")
            spoken = page.evaluate("window.__spoken")
            assert spoken[-1] == {"text": transcript, "lang": "de-DE"}

            page.evaluate("window.__online = true; window.dispatchEvent(new Event('online'))")
            page.wait_for_selector(".clip-frame iframe", timeout=5_000)
            assert page.locator(".clip-offline").count() == 0

            assert not failures, failures
            browser.close()
    finally:
        server.should_exit = True
        thread.join(timeout=5)
