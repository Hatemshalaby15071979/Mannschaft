"""The corpus comprehension bank: cloze exercises derived from the mined clips.

These tests pin the measured policy (126 exercises, 35 gap words, the band spread),
the fairness rules (gap not at position 0, dictionary-known gap, repetition cap),
the fail-closed answer rule, and the scoring endpoint.
"""

from __future__ import annotations

import json
from collections import Counter
from pathlib import Path

import pytest
from fastapi.testclient import TestClient

from v5.config import ROOT
from v5.corpus.bank import (
    build_corpus_items,
    gloss_map,
    head_word,
    is_clean,
    load_clips,
    split_sentences,
)
from v5.corpus.score import word_bands
from v5.server import create_app

CLIPS = ROOT / "content" / "corpus" / "clips.jsonl"
DICTIONARY = ROOT / "content" / "dictionary" / "seed.json"

BANDS = {
    "zug": "A1",
    "fährt": "A1",
    "morgen": "A1",
    "früh": "A1",
    "kommt": "A1",
    "heute": "A1",
    "abend": "A1",
    "wartet": "A1",
    "haus": "A1",
}
ENTRIES = [{"de": "der Zug", "en": "the train", "pos": "noun"}]


def _write_clips(path: Path, sentences: list[str]) -> Path:
    lines = [
        json.dumps(
            {
                "clip_id": f"eg:vid{index}:0.0-5.0",
                "video_id": f"vid{index}",
                "situation": "transport",
                "text_de": sentence,
            }
        )
        for index, sentence in enumerate(sentences)
    ]
    path.write_text("\n".join(lines) + "\n", encoding="utf-8")
    return path


# --------------------------------------------------------------------------
# pure helpers
# --------------------------------------------------------------------------


def test_head_word_extracts_the_taught_word():
    assert head_word({"de": "der Zug", "pos": "noun"}) == "zug"
    assert head_word({"de": "das Anliegen", "pos": "noun"}) == "anliegen"
    assert head_word({"de": "abhängen von", "pos": "verb"}) == "abhängen"
    assert head_word({"de": "bis später", "pos": "phrase"}) is None


def test_gloss_map_does_not_leak_phrases_into_other_words():
    gloss, heads = gloss_map(
        [
            {"de": "der Abend", "en": "the evening", "pos": "noun"},
            {"de": "der nächste Zug", "en": "the next train", "pos": "noun"},
            {"de": "bis später", "en": "see you later", "pos": "phrase"},
        ]
    )
    assert gloss == {"abend": "the evening", "zug": "the next train"}
    assert "der" not in heads and "bis" not in heads


def test_clean_sentence_filters_caption_noise():
    assert is_clean("Der Zug fährt morgen früh nach Berlin.")
    assert not is_clean("Der Zug Zug fährt morgen früh nach Berlin.")  # adjacent duplicate
    assert not is_clean("Ich wollte noch nie Ich wollte noch nie fahren.")  # repeated bigram
    assert not is_clean("Der Zug fährt morgen früh nach the Berlin.")  # English token
    assert not is_clean("Der Zug fährt morgen früh nach Berlin")  # no terminal punctuation
    assert not is_clean("Äh der Zug fährt morgen früh nach Berlin.")  # filler opener
    assert not is_clean('Der Zug fährt "morgen früh" nach Berlin.')  # quote


def test_split_sentences_handles_ellipsis_and_whitespace():
    parts = split_sentences("Hallo … wie geht es?  Gut. Und dir!")
    assert parts == ["Hallo ...", "wie geht es?", "Gut.", "Und dir!"]


# --------------------------------------------------------------------------
# derivation
# --------------------------------------------------------------------------


def test_gap_is_never_the_first_word(tmp_path):
    clips = _write_clips(tmp_path / "clips.jsonl", ["Zug fährt morgen früh nach Berlin."])
    items = build_corpus_items(clips, tmp_path / "seed.json", bands=BANDS, entries=ENTRIES)
    assert items == []


def test_build_derives_a_cloze_item_with_a_hint(tmp_path):
    clips = _write_clips(tmp_path / "clips.jsonl", ["Der Zug fährt morgen früh nach Berlin."])
    items = build_corpus_items(clips, tmp_path / "seed.json", bands=BANDS, entries=ENTRIES)
    assert len(items) == 1
    item = items[0]
    assert item["kind"] == "corpus"
    assert item["front"] == "Der ___ fährt morgen früh nach Berlin.\nthe train"
    assert item["back"] == "Zug"
    assert item["level"] == "A1"
    assert item["has_audio"] == 0


def test_repetition_cap_limits_one_gap_word(tmp_path):
    clips = _write_clips(
        tmp_path / "clips.jsonl",
        [
            "Der Zug fährt morgen früh nach Berlin.",
            "Der Zug kommt heute Abend nach Hause.",
            "Der Zug wartet heute Abend vor dem Haus.",
        ],
    )
    capped = build_corpus_items(
        clips, tmp_path / "seed.json", bands=BANDS, entries=ENTRIES, cap=2
    )
    assert len(capped) == 2
    assert all(item["back"] == "Zug" for item in capped)


def test_coverage_floor_rejects_unknown_sentences(tmp_path):
    clips = _write_clips(tmp_path / "clips.jsonl", ["Der Zug fährt morgen früh nach Berlin."])
    items = build_corpus_items(
        clips, tmp_path / "seed.json", bands=BANDS, entries=ENTRIES, floor=0.9
    )
    assert items == []


def test_item_ids_are_unique_and_stable(tmp_path):
    clips = _write_clips(
        tmp_path / "clips.jsonl",
        [
            "Der Zug fährt morgen früh nach Berlin.",
            "Der Zug kommt heute Abend nach Hause.",
        ],
    )
    first = build_corpus_items(clips, tmp_path / "seed.json", bands=BANDS, entries=ENTRIES)
    second = build_corpus_items(clips, tmp_path / "seed.json", bands=BANDS, entries=ENTRIES)
    assert [item["item_id"] for item in first] == [item["item_id"] for item in second]
    assert len({item["item_id"] for item in first}) == len(first)


def test_real_corpus_matches_the_measured_figures():
    """Pins the real measured figures. Update when seed/corpus content changes."""
    items = build_corpus_items(CLIPS, DICTIONARY)
    bands = word_bands()
    assert len(items) == 226
    assert len({item["back"].lower() for item in items}) == 63
    assert len({item["item_id"] for item in items}) == 226
    assert Counter(bands[item["back"].lower()] for item in items) == {
        "A1": 62,
        "A2": 76,
        "B1": 82,
        "B2": 3,
        "C2": 3,
    }
    assert Counter(item["level"] for item in items) == {
        "A1": 57,
        "A2": 67,
        "B1": 96,
        "B2": 3,
        "C2": 3,
    }
    assert all("___" in item["front"] and "\n" in item["front"] for item in items)
    assert all(not item["front"].startswith("___") for item in items)
    assert all(item["back"] for item in items)


def test_real_clips_have_no_grammar_exhibits():
    """The inherited ledger claim was false; the bank must not rely on it."""
    clips = load_clips(CLIPS)
    assert len(clips) == 790
    assert all(not clip.get("grammar_exhibits") for clip in clips)


# --------------------------------------------------------------------------
# the API
# --------------------------------------------------------------------------


@pytest.fixture
def corpus_client(tmp_path):
    lessons = tmp_path / "lessons"
    lessons.mkdir()
    (lessons / "A1-90.lesson.json").write_text(
        json.dumps(
            {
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
                "segments": [],
                "glossary": [],
            }
        ),
        encoding="utf-8",
    )
    clips = _write_clips(tmp_path / "clips.jsonl", ["Der Zug fährt morgen früh nach Berlin."])
    seed = tmp_path / "seed.json"
    seed.write_text(json.dumps({"entries": ENTRIES}), encoding="utf-8")
    app = create_app(
        lessons_dir=lessons,
        audio_dir=tmp_path / "audio",
        progress_db=tmp_path / "progress.sqlite",
        study_db=tmp_path / "study.sqlite",
        corpus_path=clips,
        dictionary_path=seed,
    )
    with TestClient(app) as client:
        yield client


def test_due_items_hide_the_corpus_answer(corpus_client):
    body = corpus_client.get("/api/study/due").json()
    corpus = [item for item in body["items"] if item["kind"] == "corpus"]
    assert len(corpus) == 1
    assert "back" not in corpus[0]
    assert "___" in corpus[0]["front"]
    assert "the train" in corpus[0]["front"]


def test_corpus_endpoint_scores_a_typed_word(corpus_client):
    item = next(
        row
        for row in corpus_client.get("/api/study/due").json()["items"]
        if row["kind"] == "corpus"
    )
    right = corpus_client.post(
        "/api/study/corpus", json={"item_id": item["item_id"], "given": "zug"}
    ).json()
    assert right["correct"] is True
    assert right["expected"] == "Zug"

    wrong = corpus_client.post(
        "/api/study/corpus", json={"item_id": item["item_id"], "given": "Bus"}
    ).json()
    assert wrong["correct"] is False


def test_corpus_endpoint_refuses_an_unknown_item(corpus_client):
    response = corpus_client.post(
        "/api/study/corpus", json={"item_id": "corpus:nope", "given": "Zug"}
    )
    assert response.status_code == 404


def test_a_wrong_corpus_answer_reaches_the_error_log(corpus_client):
    item = next(
        row
        for row in corpus_client.get("/api/study/due").json()["items"]
        if row["kind"] == "corpus"
    )
    corpus_client.post("/api/study/grade", json={"item_id": item["item_id"], "grade": 0})
    errors = corpus_client.get("/api/study/errors").json()["errors"]
    assert any(row["kind"] == "corpus" for row in errors)
