"""The corpus comprehension bank: cloze exercises derived from the mined clips.

These tests pin the measured policy (860 exercises, 364 gap words, the band spread),
the fairness rules (gap not at position 0, dictionary-known gap, POS-matching
capitalisation, repetition cap), the fail-closed answer rule, and the scoring endpoint.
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
    load_entries,
    pos_map,
    split_sentences,
    surface_matches_pos,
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


def _write_clips(path: Path, sentences: list[str], level: str | None = None) -> Path:
    lines = [
        json.dumps(
            {
                "clip_id": f"eg:vid{index}:0.0-5.0",
                "video_id": f"vid{index}",
                "situation": "transport",
                **({"level_est": level} if level else {}),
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


def test_the_clip_level_is_the_card_level(tmp_path):
    """The mined `level_est` is the playlist the clip came from: the honest load."""
    clips = _write_clips(
        tmp_path / "clips.jsonl", ["Der Zug fährt morgen früh nach Berlin."], level="B2"
    )
    items = build_corpus_items(clips, tmp_path / "seed.json", bands=BANDS, entries=ENTRIES)
    assert len(items) == 1
    assert items[0]["level"] == "B2"


def test_a_gap_word_far_above_the_card_level_is_rejected(tmp_path):
    """A banded gap may sit at most one band above the level the clip carries."""
    clips = _write_clips(
        tmp_path / "clips.jsonl", ["Der Zug fährt morgen früh nach Berlin."], level="A1"
    )
    bands = {**BANDS, "zug": "C1"}
    assert (
        build_corpus_items(clips, tmp_path / "seed.json", bands=bands, entries=ENTRIES) == []
    )


def test_a_dictionary_known_gap_needs_no_band_map_entry(tmp_path):
    """A word an authored lesson teaches is a legal answer without a band."""
    clips = _write_clips(
        tmp_path / "clips.jsonl",
        ["Der Zug fährt morgen früh nach Berlin.", "Der Zug kommt heute Abend nach Hause."],
    )
    bands = {key: band for key, band in BANDS.items() if key != "zug"}
    entries = [{"de": "der Zug", "en": "the train", "pos": "noun"}]
    items = build_corpus_items(clips, tmp_path / "seed.json", bands=bands, entries=entries)
    assert len(items) == 2
    assert {item["back"] for item in items} == {"Zug"}
    assert all(item["level"] == "A1" for item in items)  # ceiling fallback, no level_est


def test_a_noun_entry_never_glosses_a_lowercase_verb_surface(tmp_path):
    """`die Macht` must not put "the power" on the finite verb `macht`."""
    clips = _write_clips(
        tmp_path / "clips.jsonl", ["Er macht heute Abend die Tür zu und geht heim."]
    )
    entries = [{"de": "der Zug", "en": "the train", "pos": "noun"},
               {"de": "die Macht", "en": "the power", "pos": "noun"}]
    bands = {**BANDS, "macht": "A2"}
    items = build_corpus_items(clips, tmp_path / "seed.json", bands=bands, entries=entries)
    assert items == []
    # The same sentence with a capitalised noun is fine.
    clips = _write_clips(
        tmp_path / "clips.jsonl", ["Heute Abend geht die Macht an das neue Team über."]
    )
    items = build_corpus_items(clips, tmp_path / "seed.json", bands=bands, entries=entries)
    assert [item["back"] for item in items] == ["Macht"]
    assert items[0]["front"].endswith("\nthe power")


def test_surface_matches_pos_reads_german_capitalisation():
    assert surface_matches_pos("Zug", "noun")
    assert not surface_matches_pos("zug", "noun")
    assert not surface_matches_pos("Zug", "verb")
    assert surface_matches_pos("fährt", "verb")
    assert not surface_matches_pos("Fährt", "verb")
    assert surface_matches_pos("Zug", "")  # nothing recorded, nothing contradicted


def test_pos_map_keeps_the_first_entry_for_a_head():
    entries = [
        {"de": "der Zug", "en": "the train", "pos": "noun"},
        {"de": "der Zug", "en": "the train", "pos": "noun", "plural": "die Züge"},
        {"de": "bis später", "en": "see you later", "pos": "phrase"},
    ]
    assert pos_map(entries) == {"zug": "noun"}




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
    assert len(items) == 860
    assert len({item["back"].lower() for item in items}) == 364
    assert len({item["item_id"] for item in items}) == 860
    assert len({item["item_id"].split(":")[2] for item in items}) == 45  # source videos
    assert Counter(item["level"] for item in items) == {
        "A1": 7,
        "A2": 165,
        "B1": 207,
        "B2": 473,
        "C1": 8,
    }
    # The upper bands must actually be exercised: the old band-map-ceiling policy
    # measured B2 3 / C1 0 while 455 of the 790 clips are B2.
    levels = Counter(item["level"] for item in items)
    assert levels["B2"] >= 400
    assert levels["C1"] >= 5
    assert all(item["level"] in {"A1", "A2", "B1", "B2", "C1", "C2"} for item in items)
    assert all("___" in item["front"] and "\n" in item["front"] for item in items)
    assert all(not item["front"].startswith("___") for item in items)
    assert all(item["back"] for item in items)
    # Every gap is a real, glossed, band-mapped-or-dictionary-known answer.
    gloss, heads = gloss_map(load_entries(DICTIONARY))
    assert all(item["back"].lower() in heads for item in items)
    assert all(gloss[item["back"].lower()] for item in items)
    # ...and its capitalisation agrees with the entry's part of speech.
    parts = pos_map(load_entries(DICTIONARY))
    assert all(
        surface_matches_pos(item["back"], parts.get(item["back"].lower(), ""))
        for item in items
    )
    # The corpus holds no C2 clip, so the bank honestly produces no C2 card.
    assert {clip.get("level_est") for clip in load_clips(CLIPS)} == {
        "A1",
        "A2",
        "B1",
        "B2",
        "C1",
    }
    assert not [item for item in items if item["level"] == "C2"]
    assert bands  # the band map is still loaded; it no longer decides the level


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
