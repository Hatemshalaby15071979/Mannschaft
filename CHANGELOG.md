# Changelog

All notable changes to Mannschaft are recorded here.
Format follows [Keep a Changelog](https://keepachangelog.com/).

Release history before this file existed is recorded in `STATUS.md` (the milestone log)
and `docs/archive/V6-REPORT.md` (the V6 evidence report); the two release tags on GitHub
are `v6.0.0` and `v6.0.1`, both dated 2026-11-21.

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
