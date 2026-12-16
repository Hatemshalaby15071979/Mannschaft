<div align="center">

<img src="https://raw.githubusercontent.com/Hatemshalaby15071979/Helix-Solutions/main/assets/helix-solutions-logo.png"
     alt="Helix Solutions" width="72" height="72" style="margin-bottom:0.5rem">

# Mannschaft

**Deutsch hören, von A1 bis C2.** Listen-first German learning, locally — Lokal. Ruhig. Für einen Menschen.

*by Helix Solutions*

</div>


<!-- badges:start -->

[![CI](https://github.com/Hatemshalaby15071979/Mannschaft/actions/workflows/ci.yml/badge.svg)](https://github.com/Hatemshalaby15071979/Mannschaft/actions)
![licence](https://img.shields.io/badge/licence-MIT-blue)
[![last commit](https://img.shields.io/github/last-commit/Hatemshalaby15071979/Mannschaft)](https://github.com/Hatemshalaby15071979/Mannschaft/commits/main)
![status](https://img.shields.io/badge/ci-success-brightgreen?label=success%20(2026-12-10))

*Measured 2026-12-10 — CI **success**; head `6a953ef` (2026-12-10); Python.*

<!-- No static test or coverage count is shown here: a frozen
     number decays silently. Run the suite for a current figure;
     the CI badge above is the live status. -->
<!-- badges:end -->

## What this is and why it's here

Mannschaft is a single-user, localhost, listening-first German learning app for
A1–C2: seventy-two hand-authored lessons (twelve per level), six German TTS voices,
rendered audio with measured timelines for all seventy-two lessons, a YouTube clip per
lesson, sentence cards, and an offline-capable PWA. On top of the lessons it runs
a learning loop: every word comes back when it is about to be forgotten, and the
mined corpus adds 860 real-sentence cloze exercises.

It exists because listening input is the scarcest resource for a self-learner.
Everything runs on your own machine: `127.0.0.1:8766`, nothing phones home,
nothing binds to a LAN address, and no content is scraped at runtime. The
current release is **V6**; `v5/` is the internal tree name. This repository is
the published product — the release zips, the packaging gate and the provenance
record live here.

---

## Honest status

| Fact | State |
|---|---|
| Lessons | **72** (12 per level, A1–C2), 41–181 segments each, authored by hand |
| Audio | Rendered and verified for **72 of 72** (`content/audio/`, ~2.0 GB, not in git); the last 54 rendered 2026-12-16 in a two-worker batch, every manifest `script_hash` matching its lesson JSON |
| Corpus | 790 scored candidate clips from Easy German, **synthetic/uneven** (A1 has 3, B2 has 455, none C2); the comprehension bank derives **860** cloze exercises (364 gap words; A1 7 / A2 165 / B1 207 / B2 473 / C1 8 / C2 0 — the spread follows the clips, so no C2 cards exist and C2 practice comes from the lessons) |
| Voices | Six VoiceStudio design profiles; used to render the seventy-two lessons (not needed at runtime) |
| Scale-out | M10 (72 lessons) **DONE**: 72/72 authored and rendered; current release **`v6.2.1`** (M11 `v6.2.0` + the M21 corpus rebalance) |
| Dictionary | Local seed built from the lessons' own glossaries (2,034 entries), with gender/plural, the definite-article case table for nouns, real lesson attestations per entry, de-DE browser speech, and outbound links only |
| Learning loop | Spaced repetition (SM-2) over **6,243** cards (2,031 recall, 3,352 dictation, 860 corpus cloze), dictation from the rendered audio, an error log, a daily session (`#/session`), placement test, shadowing, writing practice (`#/writing`) and a skill matrix (`#/skills`) |
| Certification | None. This is not a certified course and does not claim to be |

The app is additive over the original eight-screen build: those screens, `/api/render`,
the service worker and every rendered file are untouched. V6 adds three screens
(Video, Karten, Wörterbuch) and four read-only routes.

---

## Install

### From the core zip (no audio, ~0.9 MB)

```bash
unzip mannschaft-core.zip -d Mannschaft
cd Mannschaft
python3 -m venv .venv && . .venv/bin/activate
pip install -e '.[dev]'
make check          # ruff + pytest
make serve          # http://127.0.0.1:8766
```

The core zip contains code, lessons, cards, the dictionary seed, the media
manifest, config and `clips.jsonl`. It does **not** contain rendered audio, so
lessons show their transcript and cards but no MP3 until you render.

### From the full zip (with rendered audio, ~304 MB)

```bash
unzip mannschaft-full.zip -d Mannschaft
cd Mannschaft
pip install -e '.[dev]'
make serve
```

The full zip adds `content/audio/` and the corpus working files. All seventy-two
lessons have rendered audio (A1-01…C2-12) and play immediately; VoiceStudio is not
needed for them.

### From source

```bash
pip install -e '.[dev]'
make check
make serve
```

---

## Run

```bash
make check                 # ruff + pytest (the gate)
make validate              # python -m v5 validate --all
make serve                 # foreground, 127.0.0.1:8766
make serve-bg              # detached, idempotent, logs to /tmp/opencode/
make stop-bg               # stop the detached server
make render ID=A1-01       # optional: synthesise + assemble (needs VoiceStudio)
make assemble ID=A1-01     # re-assemble from already-rendered segments
make corpus-suggest LEVEL=B1 SITUATION=work
```

Screens: `#/` (Heute), `#/library`, `#/lesson/<id>`, `#/play/<id>`,
`#/transcript/<id>`, `#/glossary/<id>`, `#/drill/<id>`, `#/progress`,
`#/clip/<id>`, `#/cards/<id>`, `#/dict?q=…`, `#/session` (Wiederholung),
`#/placement` (Einstufung), `#/shadow/<id>` (Shadowing), `#/skills` (Fertigkeiten),
`#/writing/<id>` (Schreiben).

---

## The learning loop

Lessons teach; the loop is what makes them stick. It runs on your own machine and
stores only what you produce — how well you know a word and when you should see it
again. Nothing leaves the computer.

- **A deck built from the lessons.** Every glossary word and every spoken line
  becomes a card. A new lesson or a reworded line joins the deck on its own; the
  deck is never a second copy of the content.
- **Spaced repetition.** Each answer is graded on a four-step scale (*Nochmal,
  Schwer, Okay, Einfach*). The classic SM-2 algorithm decides when the card
  returns: a day, then six days, then further out — and a wrong answer comes back
  the same day.
- **Dictation.** A card that plays a line and asks you to write it down. Your
  sentence is compared with the original; "München" and "Muenchen" both count as
  understood, a different sentence does not.
- **Corpus cloze.** The 790 mined Easy German clips yield 860 fill-the-gap
  sentences (364 distinct gap words) at read time. The gap is always a
  dictionary-known, glossed word at position ≥ 1 whose capitalisation matches its
  part of speech (a noun gap is capitalised, a verb gap is not); a sentence needs
  at least 30 % known content words, and a banded gap word may sit at most one CEFR
  band above the card's level; at most six exercises share one gap word. Each card
  is labelled by the level of the playlist its clip was mined from, so the deck
  follows the corpus instead of a thin 552-word band map: B2-heavy, no C2 clip, so
  no C2 card. You type the missing word and the same
  umlaut-folding comparison scores it. The answer never reaches the client before
  the attempt. The clips have no local audio, so the bank is text-only and makes no
  network call.
- **A placement test.** `#/placement` asks 18 multiple-choice questions — three
  per CEFR level A1–C2 — drawn from the lessons' own glossaries, with answers
  graded server-side and never sent before submission. A level is passed at 2 of
  3; the recommended level is the first one not passed. The result is stored in
  `user/study.sqlite` and the daily plan starts at or above that level. It is a
  vocabulary-based estimate, not a certificate.
- **Shadowing.** `#/shadow/<id>` plays one lesson line at a time (rendered audio,
  or browser speech synthesis when a lesson is text-only), you repeat it aloud,
  and the browser's `SpeechRecognition` (de-DE) compares what it heard with the
  line using the same scoring as dictation. A mismatch can be sent deliberately to
  the error log (`kind: shadow`). When the browser has no speech recognition the
  screen says so and falls back to self-assessment. The app itself sends nothing;
  depending on the browser, its recognition service may run online.
- **A skill matrix.** `#/skills` shows practice and accuracy per skill
  (*Hören, Lesen, Schreiben, Sprechen*) and CEFR level, derived from your own
  recorded reviews and shadowing attempts. A dictation counts for listening and
  writing, a corpus cloze for reading and writing, recall cards for reading, and
  shadowing for speaking. Empty cells stay a dash — never a fabricated 0 %. Deck
  items carry their lesson level (corpus cards the level of the playlist their
  clip was mined from); an existing `user/study.sqlite` gains the `level` column
  on start-up.
- **A deeper dictionary.** Every entry shows its gender and plural, the standard
  definite-article case table for nouns (Nominativ/Akkusativ/Dativ/Genitiv,
  singular and plural), up to three real sentences from the lessons where the
  word occurs (linked to the lesson), and browser speech (de-DE) for the word and
  its example. The seed has no genitive or verb principal parts, so no noun
  declension or verb conjugation table is invented; verbs show lesson
  attestations instead. The app itself sends nothing.
- **Writing practice.** `#/writing/<id>` gives a short writing prompt for a lesson
  (its `can_do` line and glossary words) and checks your text with six
  deterministic local rules — length, sentence start, sentence end, noun
  capitalisation, spacing and lesson glossary — with no model and no network.
  Known nouns come from the dictionary seed; the result lists every rule with
  `erfüllt` or `offen`, never a made-up score. Your draft stays in the browser
  under `v6.writing.<lessonId>`. Linked from the lesson page.
- **Offline clip transcripts.** The video on `#/clip/<id>` is a YouTube embed and
  needs internet; it is never cached or re-hosted. The clip's transcript is local,
  so the screen always shows it (with a `Vorlesen` button using browser de-DE
  speech) and, when the browser is offline, replaces the embed with that transcript
  instead of a dead frame.
- **An error log.** Every answer you marked wrong is written down, with the
  expected answer beside it, and comes back in the next session.
- **A daily session.** `#/session` mixes what is due with what is new and asks you
  to grade each answer. The home page shows the plan: how many are due, how many
  are new, how many errors are waiting.

The machine schedules. You judge every answer.

---

## Package

```bash
make dist-core             # dist/mannschaft-core.zip   (CI builds this; ≤20 MB)
make dist-full             # dist/mannschaft-full.zip   (local only)
make dist-check            # unzip into an empty dir, run help/validate/pytest/health
```

`dist-check` is the release gate: it proves the archive works outside this tree.

---

## Regenerate derived content

All derived JSON is generated, checked in, and never hand-edited:

```bash
python -m v5.media.select       # content/lesson_media.json
python -m v5.cards.build        # content/cards/<lesson>.json
python -m v5.dictionary.seed    # content/dictionary/seed.json
```

Each has `--check` to fail when the checked-in file is stale. Manual media
corrections go in `content/lesson_media.overrides.json`, which the selector
merges last.

---

## Architecture

```
src/v5/contract     Lesson Script v1 models + validator   (frozen)
src/v5/render       segment renderer, cache, ffmpeg assembler (frozen)
src/v5/adapters     longform + SRT (frozen)
src/v5/corpus       stages A–C, scoring, suggest (frozen)
src/v5/server       FastAPI app, catalogue, progress, jobs (frozen except app.py)
src/v5/client       vanilla ES modules, PWA, 16 screens
src/v5/media        V6 clip selector + manifest contract
src/v5/cards        V6 card generator + contract
src/v5/dictionary   V6 seed + local lookup + outbound links + forms + lesson attestations
src/v5/events       V6 card_graded / clip_opened event store
```

V6 deliberately keeps the frozen modules byte-identical. New schemas live next
to their generators, not in `contract/`, so the legacy hash snapshot stays
empty. See `tools/hash_legacy.py`.

---

## Brand

**Mannschaft** is the platform name. The mark is the founder company's helix
geometry engraving, supplied as `brand/helix_codex_inevitable_engraving.pdf`
and rendered to web assets by `tools/make_logo.py`:

```bash
make logo
```

- `src/v5/client/assets/logo-mark.png` — white ink on transparency; the light
  theme inverts it in CSS.
- `src/v5/client/assets/logo-badge.png` — dark square used by the READMEs.
- `src/v5/client/icons/` — PWA icons, Apple touch icon and favicon, regenerated
  from the same mark.

The mark sits in both persistent chromes (sidebar and topbar), so it is visible
on every route and every screen. It breathes slowly, and a conic sweep masked
by the engraving travels across the lines; `prefers-reduced-motion` disables
both. The asset is precached, so the brand survives offline.

---

## Content and provenance

- Lessons are **re-authored** from Easy German material, never transcribed
  verbatim into the product. Clips are embedded from `youtube-nocookie.com`
  with start/end; nothing is downloaded or re-hosted.
- Dictionary entries come only from the lessons' own glossaries. DWDS,
  Wiktionary, Cambridge and Collins are **links**, not copied content.
- VoiceStudio weights and Easy German material are not redistributed. The
  release zip contains code and authored lessons only.

---

## Layout

```
content/lessons/       18 authored lessons
content/audio/         rendered MP3s + timeline + SRT + per-line clips (not in git)
content/cards/         generated card decks
content/dictionary/    generated seed
content/corpus/        clips.jsonl (committed) + sqlite/cache (ignored)
config/                voices.toml, levels.toml, corpus.toml
tools/                 hash guard, packaging, dist check, serve scripts, logo + icons
tests/                 340 tests: contract, render, server, client, V6, study
```

See `STATUS.md` for the milestone log and the current next action.
