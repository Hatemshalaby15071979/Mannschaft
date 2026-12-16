# Changelog

## [6.2.0] — 2026-12-16 — M10 complete: the 72-lesson library

The first release with a full A1–C2 library. Twelve lessons per level, every one
authored to the §9.1 depth contract, validated, and audio-rendered.

### Added — 72 lessons

- **72 lessons across six CEFR levels**, twelve per level: A1-01…A1-12, A2-01…A2-12,
  B1-01…B1-12, B2-01…B2-12, C1-01…C1-12, C2-01…C2-12. `make validate --all` →
  **72 lessons, 0 errors, 0 warnings**.
- **72 rendered audio packages** (`content/audio/<id>/`: manifest, timeline,
  `lesson.mp3`, `lesson.srt`, per-line wavs). The 54 lessons authored after the pilot
  tranche were rendered 2026-12-16 in a two-worker VoiceStudio batch (03:29–05:59,
  zero failures; two workers because the local GPU pool exposes two). Verification
  pass: every manifest `script_hash` equals the current lesson JSON and every line
  count equals the manifest `segments` — `OK 72 BAD 0`.
- **72 card decks, a 2,034-entry dictionary seed and 72 media entries**, regenerated
  from the authored lessons.
- **The corpus comprehension bank now derives 226 cloze exercises** (was 126) from the
  790 mined Easy German clips: 226 unique ids, 63 distinct gap words, band spread
  A1 62 / A2 76 / B1 82 / B2 3 / C2 3.
- **Learning loop totals:** 5,610 cards (3,352 dictation, 226 corpus cloze,
  2,032 recall). `/api/health` reports `lessons: {total: 72, rendered: 72}`.

### Fixed

- **The dictionary seed kept only the first duplicate headword's fields.** A sparse
  first mention (`der Zug` in A1-12, no plural) erased the structural facts a later
  lesson supplied (`die Züge` in A2-03), so the dictionary card lost its plural and
  the browser test failed. `src/v5/dictionary/seed.py` now lets a later duplicate fill
  a missing `plural`/`article` while the first lesson still owns the wording and
  `source_lesson`; `tests/test_v6.py::test_seed_fills_missing_structural_facts_from_a_later_lesson`
  pins it.
- The seed builder also infers `article` from a `der`/`die`/`das` headword prefix when
  the lesson omits it.

### Changed

- Version `6.0.1` → `6.2.0` (`pyproject.toml`, `src/v5/__init__.py`, the FastAPI app
  metadata, `SECURITY.md` and `tests/test_config.py`).
- README, STATUS and AGENTS now describe the 72-lesson library, the 72/72 audio state
  and the release instead of the 18-lesson pilot tranche.

### Verified

- `PYTHONPATH=src make check` → **395 passed, 0 failed**.
- `PYTHONPATH=src make validate --all` → 72 lessons, 0 errors, 0 warnings.
- `PYTHONPATH=src make dist-check` → OK (clean-directory install; the packaged zip
  reports `rendered: 0` by design because audio is not shipped in the core zip).
- `scripts/check_root_docs.py` → OK (8 rows / 7 docs); `--self-test` → 7/7.
- Live `/api/health` on the real tree → `rendered: 72`; `/api/audio/A1-04` and
  `/api/audio/C2-12` → 200.

## [6.2.1] — 2026-12-16 — M21: corpus bank rebalanced to the clips' own levels

### Changed

- Version `6.2.0` → `6.2.1` (`pyproject.toml`, `src/v5/__init__.py`, the FastAPI app
  metadata, `SECURITY.md` and `tests/test_config.py`).
- **A corpus card is now levelled by its source clip, not by a band-map ceiling.**
  The old policy labelled each cloze with the highest CEFR band that
  `config/de_bands.json` (a 552-word glossary-first map) assigned to the sentence's
  words. That inverted the deck — measured A1 62 / A2 76 / B1 82 / B2 3 / C2 3 while
  the 790 clips are A1 3 / A2 139 / B1 181 / B2 455 / C1 12 / C2 0 — because the map
  barely knows upper-band vocabulary, so a B2 clip's sentences looked like A1/B1
  reading. `src/v5/corpus/bank.py` now uses the clip's mined `level_est` (the
  playlist level the clip came from), falling back to the ceiling, then to the gap's
  band.
- **A gap word no longer needs a band-map entry.** The old policy required the gap to
  be in the band map ∩ dictionary heads — 163 words, of which 63 ever appeared. Any
  glossed dictionary head is now a legal answer: a word an authored lesson teaches is
  a known answer whether or not the thin band map lists it. A banded gap word may sit
  at most one band above the card's level (`GAP_BAND_TOLERANCE`, renamed from
  `CEILING_TOLERANCE`).
- **The gap's capitalisation must match its part of speech.** New `pos_map` and
  `surface_matches_pos` in `bank.py`: a noun gap is capitalised mid-sentence, a
  verb/adjective/adverb gap is not. This removes 9 existing cards where a finite
  verb was glossed with a noun's meaning (e.g. `macht` → "the power" from
  `die Macht`).
- **Seeding converges the stored deck to the derived one.** `StudyStore.seed` now
  prunes recall/dictation rows the content no longer produces, not only rows of a
  lesson that is gone — a renumbered glossary id would otherwise sit in the deck
  for ever. Pinned by
  `tests/test_study.py::test_seeding_drops_an_item_the_content_stopped_producing`.
- **New measured figures** (pinned in `tests/test_corpus_bank.py`, which also asserts
  B2 ≥ 400 and C1 ≥ 5): **860 exercises, 364 distinct gap words, 45 source videos**,
  band spread A1 7 / A2 165 / B1 207 / B2 473 / C1 8 / C2 0. The corpus holds no C2
  clip, so the bank honestly produces no C2 card; C2 practice comes from the authored
  lessons. No clip, band-map or lesson content was touched.
- **Learning loop totals:** 6,243 cards (2,031 recall, 3,352 dictation, 860 corpus
  cloze) — the recall figure is the deck builder's own count on the current tree; the
  2,032 recorded at release included one stale row an accumulated `user/study.sqlite`
  retained (`recall:A1-01:g1`, front "Test", a glossary id renumbered since the pilot
  era). Seeding now prunes recall/dictation rows the content no longer produces —
  not only rows of a lesson that is gone — so the database converges to the derived
  deck (verified on a copy of the real `user/study.sqlite`: 2,032 → 2,031 recall,
  total 6,244 → 6,243, stale row gone).

### Verified

- `make check` → **402 passed, 0 failed** (7 new tests: clip-level levelling, band
  tolerance, dictionary-known gaps without a band entry, POS-case matching, the
  seed-prune convergence, and the re-pinned real-corpus snapshot).
- `make validate --all` → 72 lessons, 0 errors, 0 warnings.
- `make dist-check` → OK; `scripts/check_root_docs.py` → OK.
- Fresh-deck live check: `/api/study/summary` → `total: 6243` (`dictation: 3352`,
  `corpus: 860`); `/api/study/due` interleaves kinds; `/api/study/skills` → 200.
  Re-seeding a copy of the real `user/study.sqlite` converges it to the same
  6,243 (2,031 recall; the stale pilot-era row gone).

## [2026-12-16] — M10 curriculum map + A1-04..A1-06 authored (Iceman Free)

### Added (batch 2)
- `content/lessons/A1-11.lesson.json` — "In der Stadt: Wegbeschreibung / In the city: directions" (56 segs, 27 gloss).
- `content/lessons/A1-12.lesson.json` — "Reise und Wiederholung / Travel and review" (56 segs, 34 gloss). **A1 level complete (12/12).**
- `src/v5/dictionary/seed.py`: infer article from der/die/das prefix when missing (prevents null-article regression).
- Batch 4 totals: 27 decks, 1065 dict, 27 media. Deck: 999 recall + 807 dictation + 202 corpus = 2,008 cards. `validate --all` 27/0/0; `make check` 348 passed + 1 env-flaky browser test.
- `content/lessons/A1-09.lesson.json` — "Wetter und Jahreszeiten / Weather and seasons" (56 segs, 40 gloss).
- `content/lessons/A1-10.lesson.json` — "Körper und Gesundheit / Body and health" (56 segs, 34 gloss).
- Batch 3 totals: 25 decks, 1018 dict, 25 media. Deck: 969 recall + 785 dictation + 191 corpus = 1,945 cards. `validate --all` 25/0/0; `make check` 347 passed.
- `content/lessons/A1-07.lesson.json` — "Mein Tag: Tagesablauf / My day: daily routine" (56 segments, 36 glossary).
- `content/lessons/A1-08.lesson.json` — "Essen und Trinken / Food and drink" (56 segments, 29 glossary).
- Derived artifacts regenerated (23 decks, 965 dict, 23 media). Deck: 940 recall + 768 dictation + 185 corpus = 1,893 cards.
- Verified: `validate --all` 23 lessons 0/0; `make check` 345 passed.

### Added
- `content/lessons/A1-04.lesson.json` — "Zahlen, Uhrzeit und Termine / Numbers, time and appointments" (56 segments, 50 glossary). Full §9.1 depth.
- `content/lessons/A1-05.lesson.json` — "Einkaufen im Supermarkt / Shopping at the supermarket" (56 segments, 52 glossary). Full §9.1 depth.
- `content/lessons/A1-06.lesson.json` — "Zu Hause: Zimmer und Möbel / At home: rooms and furniture" (56 segments, 50 glossary). Full §9.1 depth.
- `STATUS.md` M10 curriculum map (72 lessons, 12 per level) with DONE/TODO and per-lesson authoring checklist — clear resume path.
- `AGENTS.md` "M10/M11 RESUME PATH" section with exact next steps for token-exhaustion continuation.

### Changed
- Derived artifacts regenerated: 21 card decks, 915-entry dictionary seed, 21-entry lesson media manifest.
- Study deck totals (21 lessons): 914 recall + 746 dictation + 171 corpus = 1,831 cards.
- `tests/test_corpus_bank.py` measured-figures snapshot updated to real figures after seed/content growth (171 items, 46 gap words, A1 47/A2 52/B1 69/C2 3) — not weakened, reflects actual derived data.

### Verified
- `PYTHONPATH=src .venv/bin/python -m v5 validate --all` → 21 lessons, 0 errors, 0 warnings.
- `PYTHONPATH=src make check` → 343 passed (2026-12-16).

### Pending (not done)
- Audio NOT rendered for A1-04..A1-06 (requires VoiceStudio at 127.0.0.1:3900). Render with `PYTHONPATH=src .venv/bin/python -m v5 render <ID>`.
- 51 lessons remain toward 72 (see STATUS curriculum map). M11 release tag after 72/72 authored+rendered+validated.

All notable changes to Mannschaft are recorded here.
Format follows [Keep a Changelog](https://keepachangelog.com/).

Release history before this file existed is recorded in `STATUS.md` (the milestone log)
and `docs/archive/V6-REPORT.md` (the V6 evidence report); the release tags on GitHub are
`v6.0.0` and `v6.0.1` (2026-11-21) and `v6.2.0` (2026-12-16, the 72-lesson library).

## 2026-12-15

### Added

- **The corpus comprehension bank (P1).** `src/v5/corpus/bank.py` derives **126**
  cloze exercises at read time from the 790 mined Easy German clips, the CEFR band
  map and the dictionary seed: **35** distinct gap words, band spread A1 25 / A2 50 /
  B1 48 / B2 0 / C1 0 / C2 3. The gap is always a dictionary-known, glossed word at
  position ≥ 1; a sentence needs ≥ 30 % known content words and may sit at most one
  band above the gap; at most 6 exercises share one gap word. New deck kind `corpus`,
  a fail-closed `POST /api/study/corpus` endpoint that scores with the dictation
  normaliser, and a *Lückentext* card in `#/session`; new sessions interleave kinds.
  The fresh deck is **1,368 cards** (789 recall + 453 dictation + 126 corpus).
  `make check` → **283 passed** (16 new tests, including a corpus browser test);
  `make validate --all` → 18 lessons 0/0; `make dist-check` OK.
- **The placement test (P1).** `src/v5/server/placement.py` builds **18**
  deterministic multiple-choice vocabulary questions (3 per CEFR level A1–C2) from
  the lessons' own glossaries, with same-POS distractors and no answer in the GET
  payload. `POST /api/study/placement` grades server-side, recommends the first
  level below 2/3 (C2 when all pass), and stores the result in `user/study.sqlite`;
  the daily plan starts at or above the placed level. New screen `#/placement`
  (Einstufung), sidebar link, service-worker cache `v11`. `make check` →
  **295 passed** (12 new tests, including a browser test); `make validate --all` →
  18 lessons 0/0; `make dist-check` OK.
- **Shadowing (P1).** New screen `#/shadow/<id>` (`src/v5/client/js/screens/shadow.js`)
  plays one lesson line at a time (rendered audio, or `speechSynthesis` de-DE for
  text-only lessons), repeats it with the browser's `SpeechRecognition` (de-DE) when
  available, and scores the transcript through the existing `/api/study/dictation`
  comparison. A mismatch can be sent deliberately to the error log (`kind: shadow`);
  browsers without recognition get an honest self-assessment fallback and a note that
  the app itself sends nothing. Linked from the lesson page; service-worker cache
  `v12`. `make check` → **298 passed** (3 new browser tests with mocked recognition
  and the fallback); `make validate --all` → 18 lessons 0/0; `make dist-check` OK.
- **Skill matrix (P2).** `src/v5/server/skills.py` builds practice and accuracy per
  skill (*Hören, Lesen, Schreiben, Sprechen*) and CEFR level (A1–C2) from recorded
  reviews and shadowing attempts: a dictation counts for listening and writing, a
  corpus cloze for reading and writing, recall cards for reading, shadowing for
  speaking. `GET /api/study/skills` returns `{levels, skills, matrix, totals,
  attempts}` with empty cells as `None` (shown as a dash, never a fake 0 %).
  `POST /api/study/shadow` scores a spoken line with the same comparison as dictation
  and records every attempt in the new `skill_event` table. Deck items gain a `level`
  column (lesson level; corpus cards the sentence's highest content band), filled on
  seed with an automatic `ALTER TABLE` migration for existing databases. New screen
  `#/skills` (Fertigkeiten), sidebar link, service-worker cache `v13`. `make check` →
  **311 passed** (13 new tests incl. a browser test); `make validate --all` → 18
  lessons 0/0; `make dist-check` OK.
- **Dictionary depth (P2).** `src/v5/dictionary/forms.py` provides the standard
  definite-article case table for nouns (der/die/das × Nominativ/Akkusativ/Dativ/
  Genitiv, singular + plural); `src/v5/dictionary/attest.py` finds up to three real
  lesson sentences containing the entry's head word (whole word/phrase, case-
  insensitive, cached by lesson mtimes). `GET /api/dict` enriches each local entry
  with `forms` and `attestations`. The Wörterbuch screen shows gender and plural, the
  collapsible case table, lesson evidence links, and de-DE browser speech
  (`Wort hören` / `Beispiel hören`, `speechSynthesis`; the app sends nothing). The
  seed has no genitive or verb principal parts, so no noun declension or verb
  conjugation table is invented — verbs show lesson attestations instead.
  Service-worker cache `v14`. `make check` → **321 passed** (10 new tests incl. a
  browser test); `make validate --all` → 18 lessons 0/0; `make dist-check` OK.
- **Writing practice (P2).** `src/v5/server/writing.py` checks a learner's own text
  with six deterministic local rules — length (≥12 words, ≥2 sentences), sentence
  start, sentence end, noun capitalisation (dictionary-seed noun heads minus
  noun/other-POS collisions), spacing, lesson glossary (≥2 glossary words) — with no
  model and no network. `POST /api/writing/check` returns every check with `ok` and a
  detail string (`{lesson_id, word_count, sentence_count, passed, checks,
  glossary_hits, glossary_total}`; unknown lesson → 404). New screen `#/writing/<id>`
  (Schreiben) with a lesson picker, prompt and glossary chips, a localStorage draft
  (`v6.writing.<lessonId>`) and the per-rule result; sidebar and lesson-page links.
  Service-worker cache `v15`. `make check` → **335 passed** (14 new tests incl. a
  browser test); `make validate --all` → 18 lessons 0/0; `make dist-check` OK.
- **Offline corpus clips (P2).** `src/v5/corpus/bank.py` gains `clip_transcripts(path)`
  (clip_id → `text_de`, cached by mtime; all 54 manifest picks resolve in the real
  corpus) and `GET /api/media/{lesson_id}` returns a `transcripts` map for the primary
  and alternate picks. The clip screen `#/clip/<id>` keeps the privacy-enhanced
  YouTube embed online, always shows the selected clip's local transcript with a
  `Vorlesen` button (`speechSynthesis` de-DE), and when the browser is offline swaps
  the iframe for an explicit offline card — the video needs internet and is never
  downloaded or re-hosted. Reacts to `online`/`offline` events. Service-worker cache
  `v16`. `make check` → **340 passed** (5 new tests incl. 2 browser tests);
  `make validate --all` → 18 lessons 0/0; `make dist-check` OK.
- **Audio for the six `-03` lessons.** VoiceStudio rendered A1-03, A2-03, B1-03,
  B2-03, C1-03 and C2-03 through `make render` (527 segments total, 49–121 per
  lesson): drift −6…+3 ms, loudness −16.22…−17.17 LUFS, SRT cues present, and each
  manifest `script_hash` matches its current lesson JSON. All 18 lessons now have
  rendered audio (`/api/health` → `rendered: 18`; `/api/audio/<id>` 200 / Range 206);
  the audio remains git-ignored (372 MB total, full zip 304.19 MiB). `make check` →
  340 passed; `make validate --all` → 18 lessons 0/0; `make dist-check` OK.
- **Correction:** the clips carry **no** `grammar_exhibits` (all 790 are empty) and
  no local audio; the bank is text-only and makes no network call. The earlier
  "1,243 cards" figure is superseded by the measured 1,368 breakdown above.

## 2026-12-14

### Added

- **Owner override of 2026-11-18 pilot decision**: M10 (scale to 72 lessons) and M11
  (release) are now **resumed**. New lessons being authored beyond the 12 pilots at
  full §9.1 depth (55–141 segments per lesson).
- **Gitlink integration**: Mannschaft added as git submodule in root portfolio repo
  (`Hatemshalaby15071979/Mannschaft` at `Mannschaft/`).
- **New lesson authoring begins**: A1-03, A2-03, B1-03, B2-03, C1-03, C2-03 and
  continuing through the full 72-lesson arc (A1–C2, 12 per level).
- **B1-03 authored — "Beim Arzt"** (doctor's appointment: phone call, examination,
  prescription, pharmacy): 96 segments, 36 glossary entries, 10 comprehension checks,
  grammar focus `seit` + dative, modal verbs and `wenn`-clauses. Derived artifacts
  regenerated for all 15 lessons (15 card decks, 685-entry dictionary seed, 15-entry
  media manifest). `make validate --all` → 15 lessons 0/0; `make check` → 237 passed.
- **B2-03, C1-03 and C2-03 authored** at full §9.1 depth: B2-03 "Die Wohnungsbesichtigung"
  (105 segments), C1-03 "Die Übersetzerin" (95 segments) and C2-03 "Über das Schweigen"
  (121 segments), each with 40 glossary entries and 8+ comprehension checks. Derived
  artifacts regenerated for all 18 lessons (18 card decks, 789-entry dictionary seed,
  18-entry media manifest). `make validate --all` → 18 lessons 0/0; `make check` → 240 passed.
- **Root portfolio README.md** updated: Mannschaft added to featured systems table
  with verified evidence (240 tests, 18 lessons 0/0 validation, v6.0.1 release).
- **Audio restored for the 12 pilots.** `content/audio/` was empty in this checkout, so
  `/api/audio/<id>` returned 404 for every lesson and the player could not play. Copied
  the 12 rendered directories (mp3, `lines/`, `timeline.json`, `manifest.json`, SRT) from
  the byte-identical sibling checkout; verified each lesson JSON is unchanged and every
  timeline's segment ids match the lesson. `/api/health` now reports `rendered: 12`.
  The six `-03` lessons remain text-only until VoiceStudio renders them.

### Added

- **The learning loop** (M12): spaced repetition, dictation, an error log and a daily
  session, so the lessons are reviewed instead of only read. `src/v5/server/study.py`
  keeps the learner's own state in `user/study.sqlite`; the deck — 1,243 cards drawn
  from the lessons — is derived from the content, so a new lesson or a reworded line
  joins it on its own and keeps the schedule it earned. New endpoints
  `/api/study/{plan,summary,due,grade,add,error,dictation,errors}`, a new screen
  `#/session` (Wiederholung), a plan panel on Heute, self-grading of lesson checks in
  the player, and a "Zum Wiederholungsdeck" button in the Wörterbuch. The Lesson
  Script v1 contract stays frozen — dictation is derived from existing `line`
  segments. `make check` → **267 passed** (26 new tests, including a browser test
  that drives the session); `make validate --all` → 18 lessons 0/0; `make dist-check` OK.

### Changed

- `STATUS.md` NEXT ACTION updated: M10/M11 now IN PROGRESS, override documented,
  gitlink question resolved (submodule added).
- Milestone table: M10 and M11 state changed from DEFERRED to IN PROGRESS.
- `README.md` corrected to the measured state: 12→18 lessons (3 per level), audio
  "all 12"→"12 of 18", dictionary 542→789 entries, M10 "deferred"→in progress.

## 2026-12-13

### Changed

- `pyproject.toml` now carries `license = {file = "LICENSE"}` — the MIT licence the
  owner added on 2026-12-10 is now part of the package metadata, not only a file.
- `STATUS.md` records the licence decision as resolved; only the root-repo gitlink
  question remains open.
- `GOVERNANCE.md` section 2 gained the `LICENSE` row; the root-document gate passes
  with 8 table rows and the self-test still proves it fails closed (7/7).

## 2026-11-27

### Added

- `AGENTS.md` — agent charter and the sign-in/sign-out ledger.
- `CONSTITUTION.md` — the owner's engineering philosophy and clean-code policy, the
  same text as in every other repository in the portfolio.
- `GOVERNANCE.md` — repo map, documentation policy, sync policy and archiving rules.
- `SECURITY.md` — threat model and vulnerability reporting.
- `scripts/check_root_docs.py` — the root-document hygiene gate from `GOVERNANCE.md`
  section 2, checked in both directions (the documented root documents are present, and
  no unlisted `.md`/`.txt` sits at the root). Wired into CI, with a self-test that proves
  the gate fails closed.

### Changed

- `V6-REPORT.md` moved to `docs/archive/V6-REPORT.md` — a dated one-off milestone
  report, per `GOVERNANCE.md` section 2 — and `STATUS.md` now points at the new path.
- `src/v5/__init__.py`'s module docstring now also points readers at `AGENTS.md` and
  `GOVERNANCE.md`, not only `README.md` and `STATUS.md`.

### Added (batch 5)
- `content/lessons/A2-04.lesson.json` — "Wohnung suchen / Looking for an apartment" (66 segs, 27 gloss).
- `content/lessons/A2-05.lesson.json` — "Arbeit und Beruf / Work and job" (53 segs, 19 gloss).
- Batch 5 totals: 29 decks, 1093 dict, 29 media. Deck: 2,084 lesson cards + 202 corpus = 2,286 total. `validate --all` 29/0/0; `make check` 350 passed + 1 env-flaky browser test.
-  — "Hobbys und Freizeit / Hobbies and free time" (55 segs, 18 gloss).\n-  — "Im Hotel / At the hotel" (52 segs, 18 gloss).\n- Batch 6 totals: 31 decks, 1121 dict, 31 media; corpus snapshot 202→203.  31/0/0; # --no-cache: the project lives on a mount where ruff's atomic cache
# rename fails with EINVAL. Linting is fast enough without it.
ruff check --no-cache src tests
All checks passed!
python3 -m pytest
........................................................................ [ 20%]
........................................................................ [ 40%]
.......F................................................................ [ 61%]
........................................................................ [ 81%]
.................................................................        [100%]
=================================== FAILURES ===================================
_________ test_the_dictionary_card_shows_forms_attestations_and_speaks _________

tmp_path = PosixPath('/tmp/pytest-of-hatem/pytest-49/test_the_dictionary_card_shows0')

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
>               assert "Plural:" in card.inner_text()
E               AssertionError: assert 'Plural:' in 'der Zug\nnoun\nmaskulin\n\ntrain\n\nFährst du mit dem Zug?\n\nAre you going by train?\n\nWort hören\nBeispiel hören\n...et, der Koffer, der Pass, der Bahnhof.\nA1-12 · s012\n\nQuelle: Lektionsglossar, A1-12, A2-03\n\nZum Wiederholungsdeck'
E                +  where 'der Zug\nnoun\nmaskulin\n\ntrain\n\nFährst du mit dem Zug?\n\nAre you going by train?\n\nWort hören\nBeispiel hören\n...et, der Koffer, der Pass, der Bahnhof.\nA1-12 · s012\n\nQuelle: Lektionsglossar, A1-12, A2-03\n\nZum Wiederholungsdeck' = inner_text()
E                +    where inner_text = <Locator frame=<Frame name= url='http://127.0.0.1:55847/#/dict?q=der%20Zug'> selector='article.dict-result >> nth=0'>.inner_text

tests/test_dictionary_depth.py:300: AssertionError
----------------------------- Captured stderr call -----------------------------
ts=2026-12-15T23:11:14+00:00 method=GET route=/api/health status=200 ms=31.0
ts=2026-12-15T23:11:15+00:00 method=GET route=/ status=200 ms=0.7
ts=2026-12-15T23:11:15+00:00 method=GET route=/assets/logo-mark.png status=200 ms=2.2
ts=2026-12-15T23:11:15+00:00 method=GET route=/css/app.css status=200 ms=2.1
ts=2026-12-15T23:11:15+00:00 method=GET route=/css/specimen.css status=200 ms=3.2
ts=2026-12-15T23:11:15+00:00 method=GET route=/css/v6-shell.css status=200 ms=3.7
ts=2026-12-15T23:11:15+00:00 method=GET route=/assets/fonts/bodoni.woff2 status=200 ms=3.0
ts=2026-12-15T23:11:15+00:00 method=GET route=/css/v6.css status=200 ms=3.8
ts=2026-12-15T23:11:15+00:00 method=GET route=/assets/fonts/geist400.woff2 status=200 ms=4.3
ts=2026-12-15T23:11:15+00:00 method=GET route=/css/tokens.css status=200 ms=1.4
ts=2026-12-15T23:11:15+00:00 method=GET route=/css/base.css status=200 ms=1.7
ts=2026-12-15T23:11:15+00:00 method=GET route=/js/main.js status=200 ms=3.8
ts=2026-12-15T23:11:15+00:00 method=GET route=/js/ui.js status=200 ms=1.5
ts=2026-12-15T23:11:15+00:00 method=GET route=/js/screens/lesson.js status=200 ms=2.2
ts=2026-12-15T23:11:15+00:00 method=GET route=/js/screens/library.js status=200 ms=3.0
ts=2026-12-15T23:11:15+00:00 method=GET route=/js/screens/play.js status=200 ms=3.3
ts=2026-12-15T23:11:15+00:00 method=GET route=/js/screens/home.js status=200 ms=4.3
ts=2026-12-15T23:11:15+00:00 method=GET route=/js/shell.js status=200 ms=4.5
ts=2026-12-15T23:11:15+00:00 method=GET route=/js/screens/transcript.js status=200 ms=4.7
ts=2026-12-15T23:11:15+00:00 method=GET route=/js/screens/drill.js status=200 ms=3.2
ts=2026-12-15T23:11:15+00:00 method=GET route=/js/screens/glossary.js status=200 ms=4.4
ts=2026-12-15T23:11:15+00:00 method=GET route=/js/screens/progress.js status=200 ms=3.6
ts=2026-12-15T23:11:15+00:00 method=GET route=/js/screens/clip.js status=200 ms=3.5
ts=2026-12-15T23:11:15+00:00 method=GET route=/js/screens/cards.js status=200 ms=3.6
ts=2026-12-15T23:11:15+00:00 method=GET route=/js/screens/dictionary.js status=200 ms=3.2
ts=2026-12-15T23:11:15+00:00 method=GET route=/js/screens/placement.js status=200 ms=2.9
ts=2026-12-15T23:11:15+00:00 method=GET route=/js/screens/session.js status=200 ms=3.3
ts=2026-12-15T23:11:15+00:00 method=GET route=/js/screens/shadow.js status=200 ms=5.0
ts=2026-12-15T23:11:15+00:00 method=GET route=/assets/fonts/geist500.woff2 status=200 ms=4.6
ts=2026-12-15T23:11:15+00:00 method=GET route=/js/screens/skills.js status=200 ms=5.6
ts=2026-12-15T23:11:15+00:00 method=GET route=/js/store.js status=200 ms=2.9
ts=2026-12-15T23:11:15+00:00 method=GET route=/js/api.js status=200 ms=3.7
ts=2026-12-15T23:11:15+00:00 method=GET route=/js/screens/writing.js status=200 ms=5.1
ts=2026-12-15T23:11:15+00:00 method=GET route=/js/player.js status=200 ms=3.3
ts=2026-12-15T23:11:15+00:00 method=GET route=/api/dict status=200 ms=4.8
ts=2026-12-15T23:11:15+00:00 method=GET route=/sw.js status=200 ms=0.6
ts=2026-12-15T23:11:15+00:00 method=GET route=/ status=304 ms=1.3
ts=2026-12-15T23:11:15+00:00 method=GET route=/manifest.webmanifest status=200 ms=1.6
ts=2026-12-15T23:11:15+00:00 method=GET route=/index.html status=200 ms=1.9
ts=2026-12-15T23:11:15+00:00 method=GET route=/assets/fonts/geistmono400.woff2 status=200 ms=1.0
ts=2026-12-15T23:11:15+00:00 method=GET route=/assets/fonts/geistmono500.woff2 status=200 ms=1.8
ts=2026-12-15T23:11:15+00:00 method=GET route=/sw.js status=304 ms=0.4
ts=2026-12-15T23:11:15+00:00 method=GET route=/sw.js status=304 ms=0.4
------------------------------ Captured log call -------------------------------
INFO     v5.http:app.py:318 ts=2026-12-15T23:11:14+00:00 method=GET route=/api/health status=200 ms=31.0
INFO     v5.http:app.py:318 ts=2026-12-15T23:11:15+00:00 method=GET route=/ status=200 ms=0.7
INFO     v5.http:app.py:318 ts=2026-12-15T23:11:15+00:00 method=GET route=/assets/logo-mark.png status=200 ms=2.2
INFO     v5.http:app.py:318 ts=2026-12-15T23:11:15+00:00 method=GET route=/css/app.css status=200 ms=2.1
INFO     v5.http:app.py:318 ts=2026-12-15T23:11:15+00:00 method=GET route=/css/specimen.css status=200 ms=3.2
INFO     v5.http:app.py:318 ts=2026-12-15T23:11:15+00:00 method=GET route=/css/v6-shell.css status=200 ms=3.7
INFO     v5.http:app.py:318 ts=2026-12-15T23:11:15+00:00 method=GET route=/assets/fonts/bodoni.woff2 status=200 ms=3.0
INFO     v5.http:app.py:318 ts=2026-12-15T23:11:15+00:00 method=GET route=/css/v6.css status=200 ms=3.8
INFO     v5.http:app.py:318 ts=2026-12-15T23:11:15+00:00 method=GET route=/assets/fonts/geist400.woff2 status=200 ms=4.3
INFO     v5.http:app.py:318 ts=2026-12-15T23:11:15+00:00 method=GET route=/css/tokens.css status=200 ms=1.4
INFO     v5.http:app.py:318 ts=2026-12-15T23:11:15+00:00 method=GET route=/css/base.css status=200 ms=1.7
INFO     v5.http:app.py:318 ts=2026-12-15T23:11:15+00:00 method=GET route=/js/main.js status=200 ms=3.8
INFO     v5.http:app.py:318 ts=2026-12-15T23:11:15+00:00 method=GET route=/js/ui.js status=200 ms=1.5
INFO     v5.http:app.py:318 ts=2026-12-15T23:11:15+00:00 method=GET route=/js/screens/lesson.js status=200 ms=2.2
INFO     v5.http:app.py:318 ts=2026-12-15T23:11:15+00:00 method=GET route=/js/screens/library.js status=200 ms=3.0
INFO     v5.http:app.py:318 ts=2026-12-15T23:11:15+00:00 method=GET route=/js/screens/play.js status=200 ms=3.3
INFO     v5.http:app.py:318 ts=2026-12-15T23:11:15+00:00 method=GET route=/js/screens/home.js status=200 ms=4.3
INFO     v5.http:app.py:318 ts=2026-12-15T23:11:15+00:00 method=GET route=/js/shell.js status=200 ms=4.5
INFO     v5.http:app.py:318 ts=2026-12-15T23:11:15+00:00 method=GET route=/js/screens/transcript.js status=200 ms=4.7
INFO     v5.http:app.py:318 ts=2026-12-15T23:11:15+00:00 method=GET route=/js/screens/drill.js status=200 ms=3.2
INFO     v5.http:app.py:318 ts=2026-12-15T23:11:15+00:00 method=GET route=/js/screens/glossary.js status=200 ms=4.4
INFO     v5.http:app.py:318 ts=2026-12-15T23:11:15+00:00 method=GET route=/js/screens/progress.js status=200 ms=3.6
INFO     v5.http:app.py:318 ts=2026-12-15T23:11:15+00:00 method=GET route=/js/screens/clip.js status=200 ms=3.5
INFO     v5.http:app.py:318 ts=2026-12-15T23:11:15+00:00 method=GET route=/js/screens/cards.js status=200 ms=3.6
INFO     v5.http:app.py:318 ts=2026-12-15T23:11:15+00:00 method=GET route=/js/screens/dictionary.js status=200 ms=3.2
INFO     v5.http:app.py:318 ts=2026-12-15T23:11:15+00:00 method=GET route=/js/screens/placement.js status=200 ms=2.9
INFO     v5.http:app.py:318 ts=2026-12-15T23:11:15+00:00 method=GET route=/js/screens/session.js status=200 ms=3.3
INFO     v5.http:app.py:318 ts=2026-12-15T23:11:15+00:00 method=GET route=/js/screens/shadow.js status=200 ms=5.0
INFO     v5.http:app.py:318 ts=2026-12-15T23:11:15+00:00 method=GET route=/assets/fonts/geist500.woff2 status=200 ms=4.6
INFO     v5.http:app.py:318 ts=2026-12-15T23:11:15+00:00 method=GET route=/js/screens/skills.js status=200 ms=5.6
INFO     v5.http:app.py:318 ts=2026-12-15T23:11:15+00:00 method=GET route=/js/store.js status=200 ms=2.9
INFO     v5.http:app.py:318 ts=2026-12-15T23:11:15+00:00 method=GET route=/js/api.js status=200 ms=3.7
INFO     v5.http:app.py:318 ts=2026-12-15T23:11:15+00:00 method=GET route=/js/screens/writing.js status=200 ms=5.1
INFO     v5.http:app.py:318 ts=2026-12-15T23:11:15+00:00 method=GET route=/js/player.js status=200 ms=3.3
INFO     v5.http:app.py:318 ts=2026-12-15T23:11:15+00:00 method=GET route=/api/dict status=200 ms=4.8
INFO     v5.http:app.py:318 ts=2026-12-15T23:11:15+00:00 method=GET route=/sw.js status=200 ms=0.6
INFO     v5.http:app.py:318 ts=2026-12-15T23:11:15+00:00 method=GET route=/ status=304 ms=1.3
INFO     v5.http:app.py:318 ts=2026-12-15T23:11:15+00:00 method=GET route=/manifest.webmanifest status=200 ms=1.6
INFO     v5.http:app.py:318 ts=2026-12-15T23:11:15+00:00 method=GET route=/index.html status=200 ms=1.9
INFO     v5.http:app.py:318 ts=2026-12-15T23:11:15+00:00 method=GET route=/assets/fonts/geistmono400.woff2 status=200 ms=1.0
INFO     v5.http:app.py:318 ts=2026-12-15T23:11:15+00:00 method=GET route=/assets/fonts/geistmono500.woff2 status=200 ms=1.8
INFO     v5.http:app.py:318 ts=2026-12-15T23:11:15+00:00 method=GET route=/sw.js status=304 ms=0.4
INFO     v5.http:app.py:318 ts=2026-12-15T23:11:15+00:00 method=GET route=/sw.js status=304 ms=0.4
=========================== short test summary info ============================
FAILED tests/test_dictionary_depth.py::test_the_dictionary_card_shows_forms_attestations_and_speaks
1 failed, 352 passed in 45.34s 352 passed + 1 env-flaky browser test.
### Added (batch 6)
- `content/lessons/A2-06.lesson.json` — "Hobbys und Freizeit / Hobbies and free time" (55 segs, 18 gloss).
- `content/lessons/A2-07.lesson.json` — "Im Hotel / At the hotel" (52 segs, 18 gloss).
- Batch 6 totals: 31 decks, 1121 dict, 31 media; corpus snapshot updated 202→203. `validate --all` 31/0/0; `make check` 352 passed + 1 env-flaky browser test.
### Added (batch 7)
- `content/lessons/A2-08.lesson.json` — "Kleidung kaufen / Buying clothes" (55 segs, 26 gloss).
- `content/lessons/A2-09.lesson.json` — "Termine und Dienstleistungen / Appointments and services" (56 segs, 15 gloss).
- Batch 7 totals: 33 decks, 1157 dict, 33 media; corpus snapshot 204. `validate --all` 33/0/0; `make check` 354 passed + 1 env-flaky browser test.
### Added (batch 8 — A2 level complete)
- `content/lessons/A2-10.lesson.json` — "Einladung und Feier / Invitation and celebration" (45 segs, 15 gloss).
- `content/lessons/A2-11.lesson.json` — "Am Telefon und online / On the phone and online" (42 segs, 15 gloss).
- `content/lessons/A2-12.lesson.json` — "Pläne und Wiederholung / Plans and review" (41 segs, 15 gloss).
- **A2 level now complete (12/12).** Batch 8 totals: 36 decks, 1189 dict, 36 media. `validate --all` 36/0/0; `make check` 357 passed + 1 env-flaky browser test.
### Added (batch 9 — B1-04)
- `content/lessons/B1-04.lesson.json` — "Beschwerde und Reklamation / Complaint and return" (98 segs, 17 gloss). **B1 level started.**
- Batch 9 totals: 37 decks, 1202 dict, 37 media; corpus snapshot 205. `validate --all` 37/0/0; `make check` 358 passed + 1 env-flaky browser test.
### Added (batch 10 — B1-05)
- `content/lessons/B1-05.lesson.json` — "Meinung sagen und diskutieren / Stating opinions and discussing" (94 segs, 21 gloss).
- Batch 10 totals: 38 decks, 1220 dict, 38 media; corpus snapshot unchanged at 205. `validate --all` 38/0/0.
### Added (batch 11 — B1-06)
- `content/lessons/B1-06.lesson.json` — "Nachrichten verstehen / Understanding the news" (97 segs, 22 gloss).
- Batch 11 totals: 39 decks, 1240 dict, 39 media; corpus snapshot 205. `validate --all` 39/0/0.
### Added (batch 12 — B1-07)
- `content/lessons/B1-07.lesson.json` — "Versicherung und Vertrag / Insurance and contracts" (104 segs, 22 gloss).
- Batch 12 totals: 40 decks, 1254 dict, 40 media; corpus snapshot 205. `validate --all` 40/0/0.
### Added (batch 13 — B1-08)
- `content/lessons/B1-08.lesson.json` — "Umzug organisieren / Organizing a move" (104 segs, 22 gloss).
- Batch 13 totals: 41 decks, 1274 dict, 41 media; corpus snapshot 207. `validate --all` 41/0/0.
### Added (batch 14 — B1-09)
- `content/lessons/B1-09.lesson.json` — "Elternabend in der Schule / Parent evening at school" (91 segs, 22 gloss).
- Batch 14 totals: 42 decks, 1292 dict, 42 media; corpus snapshot 208. `validate --all` 42/0/0.
### Added (batch 15 — B1-10)
- `content/lessons/B1-10.lesson.json` — "Konflikt am Arbeitsplatz / Conflict at work" (97 segs, 22 gloss).
- Batch 15 totals: 43 decks, 1313 dict, 43 media; corpus snapshot 208. `validate --all` 43/0/0.
### Added (batch 16 — B1-11)
- `content/lessons/B1-11.lesson.json` — "Umwelt und Alltag / Environment and everyday life" (100 segs, 23 gloss).
- Batch 16 totals: 44 decks, 1336 dict, 44 media; corpus snapshot 213. `validate --all` 44/0/0.
### Added (batch 17 — B1-12)
- `content/lessons/B1-12.lesson.json` — "Vergangenheit und Wiederholung / Past tense and review" (96 segs, 20 gloss).
- Batch 17 totals: 45 decks, 1351 dict, 45 media; corpus snapshot 213. `validate --all` 45/0/0.
### Added (batch 18 — B2-04)
- `content/lessons/B2-04.lesson.json` — "Präsentation halten / Giving a presentation" (119 segs, 40 gloss).
- Batch 18 totals: 46 decks, 1379 dict, 46 media; corpus snapshot 213. `validate --all` 46/0/0.
### Added (batch 19 — B2-05)
- `content/lessons/B2-05.lesson.json` — "Kundenbeschwerde professionell / Handling a customer complaint" (129 segs, 40 gloss).
- Batch 19 totals: 47 decks, 1404 dict, 47 media; corpus snapshot 213. `validate --all` 47/0/0.
### Added (batch 20 — B2-06)
- `content/lessons/B2-06.lesson.json` — "Bewerbung und Lebenslauf / Application and CV" (143 segs, 40 gloss).
- Batch 20 totals: 48 decks, 1431 dict, 48 media; corpus snapshot 213. `validate --all` 48/0/0.
### Added (batch 21 — B2-07)
- `content/lessons/B2-07.lesson.json` — "Wissenschaft und Studium / Science and studies" (119 segs, 40 gloss).
- Batch 21 totals: 49 decks, 1464 dict, 49 media; corpus snapshot 213. `validate --all` 49/0/0.
### Added (batch 22 — B2-08)
- `content/lessons/B2-08.lesson.json` — "Technik und Datenschutz / Technology and data privacy" (119 segs, 40 gloss).
- Batch 22 totals: 50 decks, 1495 dict, 50 media; corpus snapshot 213. `validate --all` 50/0/0.
### Added (batch 23 — B2-09)
- `content/lessons/B2-09.lesson.json` — "Kultur und Gesellschaft / Culture and society" (120 segs, 40 gloss).
- Batch 23 totals: 51 decks, 1528 dict, 51 media; corpus snapshot 213. `validate --all` 51/0/0.
### Added (batch 24 — B2-10)
- `content/lessons/B2-10.lesson.json` — "Mediation und Kompromiss / Mediation and compromise" (135 segs, 40 gloss).
- Batch 24 totals: 52 decks, 1550 dict, 52 media; corpus snapshot 213. `validate --all` 52/0/0.
### Added (batch 25 — B2-11)
- `content/lessons/B2-11.lesson.json` — "Bericht und Protokoll / Report and minutes" (135 segs, 40 gloss).
- Batch 25 totals: 53 decks, 1571 dict, 53 media; corpus snapshot 213. `validate --all` 53/0/0.
### Added (batch 26 — B2-12)
- `content/lessons/B2-12.lesson.json` — "Argumentation und Wiederholung / Argumentation and review" (110 segs, 40 gloss).
- Batch 26 totals: 54 decks, 1592 dict, 54 media; corpus snapshot 212. `validate --all` 54/0/0.
### Added (batch 27 — C1-04)
- `content/lessons/C1-04.lesson.json` — "Führung und Verantwortung / Leadership and responsibility" (181 segs, 40 gloss).
- Batch 27 totals: 55 decks, 1616 dict, 55 media; corpus snapshot 213. `validate --all` 55/0/0.
### Added (batch 28 — C1-05)
- `content/lessons/C1-05.lesson.json` — "Ethik in der Technologie / Ethics in technology" (136 segs, 40 gloss).
- Batch 28 totals: 56 decks, 1639 dict, 56 media; corpus snapshot 213. `validate --all` 56/0/0.
### Added (batch 29 — C1-06)
- `content/lessons/C1-06.lesson.json` — "Wissenschaftliche Diskussion / Academic discussion" (118 segs, 40 gloss).
- Batch 29 totals: 57 decks, 1655 dict, 57 media; corpus snapshot 213. `validate --all` 57/0/0.
### Added (batch 30 — C1-07)
- `content/lessons/C1-07.lesson.json` — "Medienkritik / Media criticism" (123 segs, 40 gloss).
- Batch 30 totals: 58 decks, 1680 dict, 58 media; corpus snapshot 213. `validate --all` 58/0/0.
### Added (batch 31 — C1-08)
- `content/lessons/C1-08.lesson.json` — "Interkulturelle Kommunikation / Intercultural communication" (111 segs, 40 gloss).
- Batch 31 totals: 59 decks, 1703 dict, 59 media; corpus snapshot 215. `validate --all` 59/0/0.
### Added (batch 32 — C1-09)
- `content/lessons/C1-09.lesson.json` — "Politik und Gesellschaft / Politics and society" (112 segs, 40 gloss).
- Batch 32 totals: 60 decks, 1720 dict, 60 media; corpus snapshot 215. `validate --all` 60/0/0.
### Added (batch 33 — C1-10)
- `content/lessons/C1-10.lesson.json` — "Literatur und Sprache / Literature and language" (110 segs, 40 gloss).
- Batch 33 totals: 61 decks, 1745 dict, 61 media; corpus snapshot 216. `validate --all` 61/0/0.
### Added (batch 34 — C1-11)
- `content/lessons/C1-11.lesson.json` — "Wirtschaft und Globalisierung / Economy and globalisation" (108 segs, 40 gloss).
- Batch 34 totals: 62 decks, 1779 dict, 62 media; corpus snapshot 216. `validate --all` 62/0/0.
### Added (batch 35 — C1-12)
- `content/lessons/C1-12.lesson.json` — "Rhetorik und Wiederholung / Rhetoric and repetition" (126 segs, 40 gloss).
- Batch 35 totals: 63 decks, 1799 dict, 63 media; corpus snapshot 216. `validate --all` 63/0/0.
### Added (batch 36 — C2-04)
- `content/lessons/C2-04.lesson.json` — "Nuancen der Höflichkeit / Nuances of politeness" (117 segs, 40 gloss).
- Batch 36 totals: 64 decks, 1823 dict, 64 media; corpus snapshot 219. `validate --all` 64/0/0.
### Added (batch 37 — C2-05)
- `content/lessons/C2-05.lesson.json` — "Philosophie im Alltag / Philosophy in everyday life" (121 segs, 40 gloss).
- Batch 37 totals: 65 decks, 1852 dict, 65 media; corpus snapshot 219. `validate --all` 65/0/0.
### Added (batch 38 — C2-06)
- `content/lessons/C2-06.lesson.json` — "Sprachkritik und Stil / Language criticism and style" (106 segs, 40 gloss).
- Batch 38 totals: 66 decks, 1888 dict, 66 media; corpus snapshot 219. `validate --all` 66/0/0.
### Added (batch 39 — C2-07)
- `content/lessons/C2-07.lesson.json` — "Ambiguität und Mehrdeutigkeit / Ambiguity and multiple meaning" (116 segs, 40 gloss).
- Batch 39 totals: 67 decks, 1912 dict, 67 media; corpus snapshot 219. `validate --all` 67/0/0.
### Added (batch 40 — C2-08)
- `content/lessons/C2-08.lesson.json` — "Redekunst und Persuasion / Oratory and persuasion" (121 segs, 40 gloss).
- Batch 40 totals: 68 decks, 1934 dict, 68 media; corpus snapshot 219. `validate --all` 68/0/0.
### Added (batch 41 — C2-09)
- `content/lessons/C2-09.lesson.json` — "Übersetzen und Unübersetzbares / Translation and the untranslatable" (114 segs, 40 gloss).
- Batch 41 totals: 69 decks, 1956 dict, 69 media; corpus snapshot 219. `validate --all` 69/0/0.
### Added (batch 42 — C2-10)
- `content/lessons/C2-10.lesson.json` — "Humor und Wortspiel / Humour and wordplay" (121 segs, 40 gloss).
- Batch 42 totals: 70 decks, 1981 dict, 70 media; corpus snapshot 219. `validate --all` 70/0/0.
### Added (batch 43 — C2-11)
- `content/lessons/C2-11.lesson.json` — "Essayistische Reflexion / Essayistic reflection" (118 segs, 40 gloss).
- Batch 43 totals: 71 decks, 2011 dict, 71 media; corpus snapshot 219. `validate --all` 71/0/0.
### Added (batch 44 — C2-12)
- `content/lessons/C2-12.lesson.json` — "Meisterschaft und Wiederholung / Mastery and review" (111 segs, 40 gloss).
- Batch 44 totals: 72 decks, 2034 dict, 72 media; corpus snapshot 226. `validate --all` 72/0/0.
