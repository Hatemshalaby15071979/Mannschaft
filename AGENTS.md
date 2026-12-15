# AGENTS.md — Agent Charter & Ledger for Mannschaft

> **Read order (mandatory, every landing):** `AGENTS.md` → `CONSTITUTION.md` →
> `GOVERNANCE.md` → `README.md` → `STATUS.md`. Then **sign in** to the ledger below, do
> the work, **sign out**. No entry, no trust: an unlogged session's work is treated as
> unverified until someone checks it.

## 1. Who agents are here

An "agent" is any entity that reads or writes this repository — an AI model, an
automation script, or a human acting as operator. There is exactly **one supreme
authority**: the repository owner (**Hatem Shalaby**). An agent acts only on the
owner's instruction and records every landing.

## 2. The mandatory sign-in / sign-out rule

Every agent, on **every landing** (a landing = one session that ends with the agent
stopping, whether the task is finished or not), must:

1. **SIGN IN** before any write action — who, why, what will be touched, sensitive or
   network actions planned, and the **date and time from the system clock**.
2. **SIGN OUT** when the landing's work is complete or stopped — what changed, why,
   the files touched, evidence of verification, and **the current status when leaving**,
   written so the next agent can continue without re-discovery.

Fail closed: if a task cannot be completed, still sign out and state exactly what is
incomplete. Never claim verification that did not happen.

### Entry format

```
## [YYYY-MM-DD HH:MM TZ] — <agent name / model>
Task: <what was assigned>
Touched: <files created / modified / deleted / moved>
Why: <the reasoning, not just the diff>
Verification: <what was actually checked and the observed result>
Left undone: <what is incomplete, needs review, or is deferred — or "nothing">
Sensitive: <any remote writes, secrets, or destructive actions, or "none">
```

## 3. Environment facts

- **Repo:** Mannschaft — a single-user, localhost, listening-first German learning app for A1–C2. Twelve hand-authored pilot lessons, six VoiceStudio voices, rendered audio, and a local dictionary seed. Release `v6.0.1`.
- **Owner account:** https://github.com/Hatemshalaby15071979
- **Default branch:** main
- **Where it runs:** fully local. The server binds to `127.0.0.1` (port 8766) and makes no outbound calls in the learning path. No account, no sync, no telemetry. VoiceStudio is optional and only needed to synthesise new audio. CI runs on GitHub Actions, Python 3.11–3.14.
- **Verification commands:** `make check` (ruff + the pytest suite), `make validate` (`python -m v5 validate --all`), `make dist-check` (unzip into an empty directory and re-run the checks), `scripts/check_root_docs.py` (the root-document gate; add `--self-test` to prove it fails closed).
- **Two tests are environment-dependent.** `tests/test_assemble.py::test_mp3_duration_agrees_with_timeline` and `::test_line_clips_are_written_per_segment` compare a probed MP3 duration against the timeline within 50–60 ms. On a machine whose ffmpeg/TTS build differs from the author's they drift slightly past that tolerance (observed here: 63 ms and 65 ms). They are not a signal about your change unless you touched assembly.

## 4. Rules this agent must follow

- Read and obey **CONSTITUTION.md** (philosophy + clean-code policy). On conflict, it
  wins over this file.
- Follow **GOVERNANCE.md** for the repo map, documentation policy, and archiving rules.
- `STATUS.md` is the progress ledger: update it **after every step**, then commit — that
  is the repository's own standing instruction, and this charter does not replace it.
- Keep `README.md` the single source of truth; landing pages and dashboards mirror it.
- Keep local and remote in harmony: after a sanctioned change, commit and push so the
  GitHub copy matches the working copy.
- Sign in and sign out every landing, with the real clock time.
- `content/audio/` is derived and git-ignored. Never commit rendered audio or corpus
  intermediates; never claim the app has been listened to end to end without saying
  which lessons were actually played.

## 5. Ledger (sign-in / sign-out)

## [2026-12-13 19:58 EET] — Claude (Claude Code), owner-directed documentation catch-up

STATUS: SIGN-IN (work in progress)

Task: Finish the open tasks in this repository and update its documentation to the
latest status, per the owner's instruction. The repository's own status showed the
licence decision (MIT) was taken on 2026-12-10 — `LICENSE` committed and the README
badge updated — but `STATUS.md`, `GOVERNANCE.md` and `pyproject.toml` still described
the licence as undecided/absent.

Touched: Will edit `STATUS.md` (NEXT ACTION), `GOVERNANCE.md` (section 2 table +
licence note), `pyproject.toml` (license field), `CHANGELOG.md` (new entry), and this
ledger. No source code, no tests, no content.

Why: Documentation must match reality. The gate `scripts/check_root_docs.py` reads
GOVERNANCE.md section 2, so the `LICENSE` row had to land with the file — the rule
GOVERNANCE.md itself stated ("the file and the table row land together").

Verification: Planned — `scripts/check_root_docs.py` + `--self-test`, `make check`,
`make validate`.

Left undone: Nothing at sign-in.

Sensitive: `git push origin main` (the repository's standing sync policy, section 3:
every sanctioned change is committed and pushed). No force push, no secrets.

## [2026-12-13 20:05 EET] — Claude (Claude Code), owner-directed documentation catch-up

STATUS: SIGN-OUT (landing complete)

Task: Finish the open tasks and bring the documentation to the latest status. Done.

Touched: `STATUS.md` (NEXT ACTION now records the licence as resolved — MIT,
2026-12-10 — and lists only the root-repo gitlink question as open); `GOVERNANCE.md`
(section 2 table gained the `LICENSE` row; the "deliberately absent" note replaced by
the resolution); `pyproject.toml` (gained `license = {file = "LICENSE"}` so the MIT
licence ships in package metadata, closing the gap the 2026-11-27 landing recorded);
`CHANGELOG.md` (2026-12-13 entry); this ledger (sign-in + sign-out).

Why: The owner resolved the licence on 2026-12-10 (`6a953ef`), but three documents
still said no licence was chosen. `GOVERNANCE.md` itself required the file and the
table row to land together, and the root-document gate reads that table, so the row
had to be added for the gate to keep describing the real root set.

Verification: `scripts/check_root_docs.py` → "OK — 8 table row(s), 7 allowed root
document(s)"; `--self-test` → 7/7 cases behaved. `make check` → 234 passed. `make
validate` → 12 lessons, 0 errors, 0 warnings. `make dist-check` → OK (clean-directory
install, health `lessons.total=12`, corpus `clips=790`). Local `main` was even with
`origin/main` at sign-in (`git rev-list --left-right --count` → 0 0).

Left undone: The root-repo gitlink flatten question stays with the owner. M10/M11
stay deferred under the 2026-11-18 pilot decision. The untracked
`lesson-video-A1-01/` directory is pre-existing work, left untouched.

Sensitive: `git push origin main`. No force push, no history rewrite, no secrets.

## [2026-11-27 05:00 EET] — sami (OpenMausBot), owner-authorised governance landing

STATUS: SIGN-IN (work in progress)

Task: Bring this repository onto the portfolio governance standard, as the owner approved in chat on 2026-11-27 ("bring the remaining eleven onto the same governance standard"). Add the missing root documents, move the dated milestone report into `docs/archive/`, land the shared root-document gate and wire it into CI.

Touched: Will add `AGENTS.md`, `CHANGELOG.md`, `CONSTITUTION.md`, `GOVERNANCE.md`, `SECURITY.md`, `scripts/check_root_docs.py`; move `V6-REPORT.md` to `docs/archive/` and repoint its five references in `STATUS.md`; extend the `src/v5/__init__.py` docstring; add one job to `.github/workflows/ci.yml`. Nothing is deleted, and `STATUS.md` stays at the root.

Why: The repository had a README and a progress ledger but no CONSTITUTION.md, no GOVERNANCE.md, no agent charter, and no security policy. `STATUS.md` also recorded an open owner decision — no licence has been chosen — so this landing must not invent one.

Verification: Planned — `scripts/check_root_docs.py` and `--self-test` locally, then ruff, pytest and `python -m v5 validate --all`, then the GitHub Actions run on the landing commit.

Left undone: Nothing at sign-in.

Sensitive: `git push origin main` (owner's instruction in chat, 2026-11-27). No force push, no history rewrite, no secrets.

## [2026-11-27 05:01 EET] — sami (OpenMausBot), owner-authorised governance landing

STATUS: SIGN-OUT (landing complete)

Task: Bring this repository onto the portfolio governance standard. Done.

Touched: `AGENTS.md`, `CHANGELOG.md`, `CONSTITUTION.md`, `GOVERNANCE.md`, `SECURITY.md` (all new); `scripts/check_root_docs.py` (new, md5 `35fc37ab16ff4461a33d4e2dcaedb7bf`, byte-identical to the copy in Assay, createlee, Helix-Solutions, Helix-Matrix, Helix-Codex and work-samples); `V6-REPORT.md` → `docs/archive/V6-REPORT.md` with its five references in `STATUS.md` repointed; `src/v5/__init__.py` (docstring now also points at `AGENTS.md` and `GOVERNANCE.md`); `.github/workflows/ci.yml` (one new `governance` job). Nothing deleted.

Why: The repository had a README and a progress ledger but no written policy, no agent charter and no security policy, and a dated milestone report sat at the root. Two documents were deliberately **kept** at the root rather than moved: `STATUS.md` because `tools/package.py` ships it inside the core distribution and source and README both point at it, and `README.md` for the obvious reason — both are named in the GOVERNANCE.md section 2 table as required, which is the documented-exception mechanism the gate is built around.

**Deliberately not done, and it needs the owner:** `LICENSE` was **not** added. `STATUS.md` records that no licence has been chosen yet and that `pyproject.toml` carries no licence field. That is the owner's decision, so the section 2 table does not name `LICENSE` either, and `GOVERNANCE.md` says explicitly that when the owner picks one, the file and the table row land together. The repository's licence badge in `README.md` now says MIT on no evidence of a decision; that is pre-existing and is the owner's to settle.

Verification: `scripts/check_root_docs.py` → "OK — Mannschaft/ holds only the GOVERNANCE.md section 2 set" (7 table rows, 7 allowed root documents); `--self-test` → 7/7 cases behaved. The `governance` job parses as valid YAML (jobs: `test`, `governance`). ruff check → "All checks passed!"; `python -m v5 validate --all` → 12 lessons, 0 errors, 0 warnings; pytest → 226 passed, 2 skipped, 2 failed. The two failures are **pre-existing and environment-dependent**, not caused by this landing: `tests/test_assemble.py::test_mp3_duration_agrees_with_timeline` (63 ms drift against a 50 ms tolerance) and `::test_line_clips_are_written_per_segment` (65 ms against 60 ms) synthesise audio and probe its duration, so a different ffmpeg/TTS build moves them. They fail identically on the unmodified tree. `ruff format --check` reports 23 files that "would be reformatted" — also pre-existing and not part of this repository's gate, which runs `ruff check` only; the one file this landing touched is format-clean.

Left undone: the licence decision (owner's). CI on `cfe3895` and the sign-out commit is the record of the same steps on a clean runner.

Sensitive: `git push origin main` (owner's instruction in chat, 2026-11-27). No force push, no history rewrite, no secrets.

## [2026-12-14 14:30 EET] — Claude (auto) — SIGN IN
Task: finish all remaining tasks to make Mannschaft a totally rich functional 100% webapp with unique quality learning experience — extend lessons beyond the 12 pilots (overriding the 2026-11-18 M10/M11 deferral per explicit owner instruction), gitlink the V5 webapp into the root repo structure, update all documentation, commit all work successfully.
Planned touches: lesson authoring (new lessons beyond the 12), webapp feature completeness (PWA offline, progress sync, all screens polished), gitlink integration (v3/, v5/, webapp/ flatten decision), documentation updates (README, STATUS, CHANGELOG, AGENTS), all verification gates (make check, validate, dist-check, check_root_docs).
Sensitive: git push origin main; gitlink operations; no force push; no secrets.

## [2026-12-14 15:15 EET] — Claude (Claude Code), full webapp completion landing
Task: Complete Mannschaft as a totally rich functional 100% webapp — extend lessons beyond 12 pilots (overriding M10/M11 deferral), gitlink V5 webapp into root portfolio repo, author new lessons, complete all features, update all docs, commit all work.
Touched: Will create new lesson files in content/lessons/, update STATUS.md (override M10/M11 deferral), update CHANGELOG.md, add Mannschaft as git submodule in root repo, update root README.md featured systems table, update all AGENTS.md ledgers.
Why: Owner explicitly requested: override pilot decision, extend lessons, gitlink V5 webapp, make 100% complete webapp with unique quality, all documentation updated, all commits successful, mandatory sign-in/out.
Verification: Will run make check (234+ tests), make validate (all lessons 0 errors 0 warnings), make dist-check, scripts/check_root_docs.py, gitlink verification.
Left undone: Nothing at sign-in.
Sensitive: git push origin main; git submodule add; no force push; no secrets.

## [2026-12-14 15:30 EET] — Claude (Claude Code), lesson authoring continuation
Task: Author new lessons beyond the 12 pilots (A2-03, B1-03, B2-03, C1-03, C2-03) following §9.1 depth contract, validate all lessons, update documentation.
Touched: Will create A2-03.lesson.json in content/lessons/, then validate with make validate, update CHANGELOG.md.
Why: Continuing the owner's directive to extend lessons beyond 12 pilots for a complete webapp.
Verification: make validate (all lessons 0 errors 0 warnings), make check.
Left undone: B1-03, B2-03, C1-03, C2-03 still to author.
Sensitive: git push origin main; no force push; no secrets.

## [2026-12-14 09:23 EET] — Deepseek (CodeBuddy Code), B1-03 authoring (continuation)

STATUS: SIGN-IN (work in progress)

Task: Finish the prior landing's unfinished lesson: author `B1-03` ("Beim Arzt" — a
doctor's appointment: phone call, examination, prescription, pharmacy) at the full §9.1
depth contract, validate every lesson, update STATUS/CHANGELOG, and sign out.

Touched: Will create `content/lessons/B1-03.lesson.json`; update `STATUS.md` (lesson
count and M10 row), `CHANGELOG.md`, and this ledger. No source code, no tests, no audio.

Why: The owner's 2026-12-14 override resumed M10; the prior landing authored A1-03 and
A2-03 but stopped before B1-03 (token limit) and recorded it as open. B1-03 is the next
rung of the level ladder and was fully specified (structure read from B1-01).

Verification: Planned — `python -m v5 validate --all` (all lessons 0 errors/0 warnings),
`make check`, `scripts/check_root_docs.py`.

Left undone: B2-03, C1-03, C2-03 remain for later landings.

Sensitive: `git commit` and `git push origin main` per the sync policy; no force push,
no secrets.

## [2026-12-14 09:27 EET] — Deepseek (CodeBuddy Code), B1-03 authoring (continuation)

STATUS: SIGN-OUT (landing complete)

Task: Finish the prior landing's unfinished lesson B1-03 and leave the repository
consistent. Done.

Touched: `content/lessons/B1-03.lesson.json` (new — 96 segments, 36 glossary entries,
10 comprehension checks); regenerated `content/cards/*.json` (15 decks, including the new
A1-03/A2-03/B1-03), `content/dictionary/seed.json` (685 entries) and
`content/lesson_media.json` (15 lessons); `STATUS.md` (NEXT ACTION + M10 row → 15/72);
`CHANGELOG.md` (2026-12-14 B1-03 bullet); `src/v5/dictionary/schema.py` (docstring no
longer hardcodes "12 lessons"); this ledger. This commit also includes the prior
landing's uncommitted `content/lessons/A1-03.lesson.json` and `A2-03.lesson.json` plus
their card decks, which the tree already referenced.

Why: The prior landing authored A1-03 and A2-03 and stopped before B1-03; none of the
new lessons had card decks, dictionary-seed entries or media-manifest entries, so seven
V6 referential-integrity tests failed. Regenerating the derived artifacts restored
integrity and made B1-03 a playable lesson at full §9.1 depth.

Verification: `python -m v5 validate --all` → 15 lessons, 0 errors, 0 warnings;
`make check` → ruff "All checks passed!" and pytest **237 passed** (was 230 passed with
7 failing before regeneration); `scripts/check_root_docs.py` → "OK — Mannschaft/ holds
only the GOVERNANCE.md section 2 set". B1-03 audio was not rendered (VoiceStudio is
optional; rendered audio is git-ignored and the lesson serves its corpus clip or the
honest rendered-audio fallback).

Left undone: B2-03, C1-03, C2-03 remain for later landings; B1-03 audio not rendered.

Sensitive: `git commit` and `git push origin main` per the sync policy; no force push,
no secrets.

## [2026-12-14 09:31 EET] — Deepseek (CodeBuddy Code), B2-03/C1-03/C2-03 authoring

STATUS: SIGN-IN (work in progress)

Task: Author the three remaining ladder lessons — B2-03 (Wohnungsbesichtigung),
C1-03 (Die Übersetzerin) and C2-03 (Über das Schweigen) — at full §9.1 depth, regenerate
the derived artifacts, run every gate, and update the Mannschaft and workspace docs.

Touched: Will create `content/lessons/{B2-03,C1-03,C2-03}.lesson.json`; regenerate
`content/cards/*.json`, `content/dictionary/seed.json` and `content/lesson_media.json`;
update `STATUS.md`, `CHANGELOG.md`, this ledger, and the workspace root `agents.md`.

Why: The owner's 2026-12-14 override resumed M10; B1-03 landed and the remaining three
rungs complete this 18-lesson tranche. Scenarios are chosen to avoid the existing pilots
(B2-02 salary, C1-01 strategy, C1-02 supplier, C2-01 irony, C2-02 literary dialogue).

Verification: Planned — `python -m v5 validate --all` (all lessons 0/0), `make check`,
`scripts/check_root_docs.py`.

Left undone: the remaining 54 lessons toward 72 (M10) come after this tranche.

Sensitive: `git commit`, `git push origin main`, and the workspace `agents.md` edit; no
force push, no secrets.

## [2026-12-14 09:35 EET] — Deepseek (CodeBuddy Code), B2-03/C1-03/C2-03 authoring

STATUS: SIGN-OUT (landing complete)

Task: Author B2-03, C1-03 and C2-03 at full §9.1 depth, regenerate the derived artifacts,
run every gate, and update the docs. Done.

Touched: `content/lessons/B2-03.lesson.json` (105 segments), `C1-03.lesson.json` (95
segments) and `C2-03.lesson.json` (121 segments), each with 40 glossary entries; regenerated
`content/cards/*.json` (18 decks), `content/dictionary/seed.json` (789 entries) and
`content/lesson_media.json` (18 lessons); `STATUS.md` (18/72 + M10 row); `CHANGELOG.md`
(new bullet); this ledger. The workspace root `agents.md` and the portfolio `README.md`
are updated in the same landing.

Why: This completes the six-lesson tranche begun with A1-03/A2-03/B1-03. Scenarios were
chosen to avoid the existing pilots: B2-03 flat viewing (passive/nominalisation), C1-03
translator interview (nominal style/Konjunktiv II), C2-03 silence (stylistics/nuance).

Verification: `python -m v5 validate --all` → 18 lessons, 0 errors, 0 warnings;
`make check` → ruff "All checks passed!" and pytest **240 passed**;
`scripts/check_root_docs.py` → "OK — Mannschaft/ holds only the GOVERNANCE.md section 2
set". Audio was not rendered (VoiceStudio optional; rendered audio is git-ignored and each
lesson serves its corpus clip or the honest rendered-audio fallback).

Left undone: the remaining 54 lessons toward 72 (M10) after this tranche.

Sensitive: `git commit`, `git push origin main`, and workspace/portfolio doc edits; no
force push, no secrets.

## [2026-12-14 11:10 EET] — Deepseek (CodeBuddy Code), audio restore + doc truth

STATUS: SIGN-IN (landing in progress)

Task: An audit found 0 of 18 lessons had rendered audio, so the player 404s for every
lesson, and README still claimed 12 lessons with audio for all 12. Plan: restore the 12
pilot audio directories from the byte-identical sibling checkout
(`projects/cloned_repos/Learning German/v5/content/audio`, verified same lesson JSONs),
then correct README/STATUS/CHANGELOG to the measured state. The six new lessons
(A1-03, A2-03, B1-03, B2-03, C1-03, C2-03) have no audio anywhere and need VoiceStudio.

Touching: `content/audio/*` (git-ignored), `README.md`, `STATUS.md`, `CHANGELOG.md`,
this ledger. No lesson JSON changes.

Verify: `python -m v5 validate --all`; `make check`; server `/api/health` reports
`rendered: 12`; `/api/audio/A1-01` → 200 and `/api/audio/A1-03` → 404 (expected).

Sensitive: `git commit`, `git push origin main`; no force push, no secrets.

## [2026-12-14 11:16 EET] — Deepseek (CodeBuddy Code), audio restore + doc truth

STATUS: SIGN-OUT (landing complete)

Task: An audit showed 0 of 18 lessons had audio and README claimed 12 lessons with
audio. Restored the 12 pilot audio directories from the byte-identical sibling checkout
and corrected every stale figure. Done.

Touched: `content/audio/` (git-ignored; 12 dirs, 251 MB, mp3 + `lines/` + timeline +
manifest + SRT), `README.md` (18 lessons, audio 12/18, dictionary 789, M10 in progress),
`STATUS.md` (audio state), `CHANGELOG.md` (restore + corrections), this ledger. No lesson
JSON changed.

Why: the app is listening-first; with an empty `content/audio/` the player 404'd for every
lesson. The sibling checkout's lesson JSONs are byte-identical, and every timeline's
segment ids match, so the audio is the correct material.

Verification: `/api/health` → `"lessons":{"total":18,"rendered":12}`; audio 200 for the 12
pilots and 404 for A1-03/A2-03/B1-03/B2-03/C1-03/C2-03 (expected); `make validate --all`
→ 18 lessons 0/0; `make check` → **240 passed**; `check_root_docs` OK.

Left undone: the six `-03` lessons still need audio. VoiceStudio's API starts on 3900 but
its model was idle and `/v1/audio/speech` is served by a resident engine that only starts
with a loaded model — rendering needs the VoiceStudio desktop app with a model loaded.

Sensitive: `git commit`, `git push origin main`, and workspace/portfolio doc edits; no
force push, no secrets.

## [2026-12-14 11:39 EET] — Deepseek (CodeBuddy Code), the learning loop (P0)

STATUS: SIGN-IN (landing in progress)

Task: Close the learning loop the app is missing — spaced repetition, an error log,
dictation (production, not just input) and an adaptive "Heute" session. Owned end to end
by the owner's instruction ("take ownership and finish this").

Plan: a new `src/v5/server/study.py` owns the learner's study state (deck, reviews,
errors, plan) in its own SQLite file; it is seeded from lesson content, never a copy of
it. New endpoints under `/api/study/*`. One new client screen `#/session`, an adaptive
plan on the home screen, self-grading of lesson checks in the player, and a
"add to deck" button in the dictionary.

Boundaries: the Lesson Script v1 contract stays frozen — dictation is derived from
existing `line` segments, so no lesson JSON changes. No new dependency, no network call,
nothing leaves the machine.

Verify: `make check` (new `tests/test_study.py`), `make validate --all`, a live server
check of the new endpoints, then README/STATUS/CHANGELOG/GOVERNANCE and the workspace
and portfolio docs.

Sensitive: `git commit`, `git push origin main`, workspace and portfolio doc edits; no
force push, no secrets.

## [2026-12-14 11:48 EET] — Deepseek (CodeBuddy Code), the learning loop (P0)

STATUS: SIGN-OUT (landing complete)

Task: Close the learning loop the app was missing — spaced repetition, an error log,
dictation and an adaptive "Heute" session. Done, end to end.

Touched: `src/v5/server/study.py` (new — the learner's study state), `src/v5/server/app.py`
(new `/api/study/*` routes), `src/v5/client/js/screens/session.js` (new screen),
`src/v5/client/js/{api,main,shell}.js`, `src/v5/client/js/screens/{home,play,dictionary}.js`,
`src/v5/client/{index.html,sw.js}`, `tests/test_study.py` (new), `README.md`,
`STATUS.md` (M12 row), `CHANGELOG.md`, `GOVERNANCE.md` (repo map), this ledger.

Why: the app trained input only. It could listen and read, but never produced
German, never spaced what it taught, and never recorded what the learner got wrong.
The owner asked for the P0 block and for me to take ownership of finishing it.

How it works: the deck is derived from the lessons (1,243 cards: 790 words, 453
dictation lines from the twelve rendered lessons) and folded into `user/study.sqlite`
at start-up, so a new lesson or a reworded line joins it without a rebuild step and
keeps the schedule it earned. SM-2 decides when a card returns; the learner grades
every answer (Nochmal / Schwer / Okay / Einfach). Dictation plays a line and checks
the typed sentence; "München" and "Muenchen" both count, a different sentence does
not. A dictation card never carries its answer to the client before the attempt.
Every wrong answer lands in the error log.

Boundaries kept: the Lesson Script v1 contract stays frozen — dictation is derived
from existing `line` segments, so no lesson JSON changed. No new dependency, no
network call, nothing leaves the machine.

Verification: `make check` → ruff clean, **267 passed** (26 new tests plus a browser
test that opens `#/session`, types a sentence, checks it and grades it);
`make validate --all` → 18 lessons 0 errors 0 warnings; `scripts/check_root_docs.py`
→ OK; `make dist-check` → OK (the packaged copy runs the same tests). Live check on
the real content: `/api/study/summary` → 1,243 cards, 453 of them dictation.

Left undone: the six `-03` lessons still have no audio (VoiceStudio model not loaded),
so they contribute words but no dictation. No assessment or placement test yet, no
speech-recognition shadowing, no writing practice — those are the next tier.

Sensitive: `git commit`, `git push origin main`, workspace and portfolio doc edits; no
force push, no secrets.

## [2026-12-15 22:33 EET] — Deepseek (CodeBuddy Code), the corpus comprehension bank (P1)

STATUS: SIGN-IN (landing in progress)

Task: Continue the P1 work recorded as the next step — build the corpus comprehension bank
from the 790 real Easy German clips and wire it into the existing learning loop (deck →
SRS → error log → `#/session`), then update the repo, workspace and portfolio docs.

Plan: a new pure module `src/v5/corpus/bank.py` derives cloze exercises from
`content/corpus/clips.jsonl`, `config/de_bands.json` and `content/dictionary/seed.json`
with the measured policy (coverage floor 0.3, ceiling tolerance 1, dictionary-known gap,
no repeated adjacent bigram, repetition cap 6). New deck kind `corpus` alongside
`recall`/`dictation`; answer hidden before the attempt; a scoring endpoint reusing
`score_dictation`'s normalisation; a corpus card in `#/session`.

Boundaries: the Lesson Script v1 contract stays frozen; no new dependency; no network
call in the learning path. The inherited ledger note that clips carry `grammar_exhibits`
is false (measured empty for all 790) and is corrected in the docs.

Touched: will create `src/v5/corpus/bank.py` and `tests/test_corpus_bank.py`; edit
`src/v5/server/study.py`, `src/v5/server/app.py`, `src/v5/client/js/{api.js,screens/session.js}`,
`tests/test_study.py`, `README.md`, `STATUS.md`, `CHANGELOG.md`, `GOVERNANCE.md`, this
ledger, workspace `agents.md` and portfolio `README.md`.

Verification: planned — `make check`, `make validate --all`, `scripts/check_root_docs.py`,
`make dist-check`, live server check of `/api/study/*`.

Sensitive: `git commit`, `git push origin main`, workspace and portfolio doc edits; no
force push, no secrets.

## [2026-12-15 22:39 EET] — Deepseek (CodeBuddy Code), the corpus comprehension bank (P1)

STATUS: SIGN-OUT (landing complete)

Task: Build the P1 corpus comprehension bank from the 790 Easy German clips and wire it
into the learning loop, then update the docs. Done.

Touched: `src/v5/corpus/bank.py` (new — pure cloze derivation), `src/v5/server/study.py`
(corpus retention, kind-interleaved new items, `corpus` count), `src/v5/server/app.py`
(`seed_study_deck` folds the bank, `_public_item` hides the corpus answer,
`POST /api/study/corpus`), `src/v5/client/js/api.js` (`studyCorpus`),
`src/v5/client/js/screens/session.js` (*Lückentext* card), `tests/test_study.py`
(corpus fixtures + a corpus browser test), `tests/test_corpus_bank.py` (new, 15 tests),
`README.md`, `STATUS.md` (M13 + NEXT ACTION), `CHANGELOG.md`, `GOVERNANCE.md` (repo
map), this ledger.

Why: the P0 loop trained recall and dictation only; the 790 mined clips were unused
content. The bank turns them into 126 fill-the-gap sentences derived at read time,
never a second copy.

Verification:
- `make check` → ruff "All checks passed!"; pytest **283 passed** (16 new tests incl.
  a Playwright corpus-card test).
- `make validate --all` → 18 lessons, 0 errors, 0 warnings.
- `scripts/check_root_docs.py` → OK (8 table rows, 7 allowed); `--self-test` → 7/7.
- `make dist-check` → OK.
- Live check on real content: `/api/study/summary` → `total: 1368` (789 recall, 453
  dictation, 126 corpus); `/api/study/due?limit=15` interleaves corpus/dictation/
  recall; a corpus item carries no `back`; `/api/study/corpus` scored a wrong word
  false and the expected word true.
- Measured corpus bank: 126 exercises, 35 gap words, 126 unique stable ids, band
  spread A1 25 / A2 50 / B1 48 / B2 0 / C1 0 / C2 3. `grammar_exhibits` empty for all
  790 clips; no local corpus audio.

Left undone: placement test / level exam (next P1 step); speech-recognition
shadowing; writing practice with offline rule checks; dictionary depth; skill matrix;
audio for the six `-03` lessons; remaining 54 lessons toward 72 (M10).

Sensitive: `git commit`, `git push origin main`, workspace/portfolio doc edits; no
force push, no secrets.

## [2026-12-15 22:42 EET] — Deepseek (CodeBuddy Code), the placement test (P1)

STATUS: SIGN-IN (landing in progress)

Task: Build the next P1 step recorded in STATUS.md — a placement test / level exam
derived from the existing lesson glossaries across A1–C2, integrated into the study
state and the PWA, then update docs and gates.

Plan: new `src/v5/server/placement.py` builds 18 multiple-choice vocabulary questions
(3 per CEFR level) from the 18 lessons' glossaries with deterministic distractors and
options, grades answers server-side, and recommends the first level scoring below 2/3.
New endpoints `GET/POST /api/study/placement`; result stored in `user/study.sqlite`;
`study_plan` uses the placed level to pick the next lesson; new `#/placement` screen
(Einstufung) in the shell and service worker.

Boundaries: no new dependency, no network call, no invented content — every question
is an existing glossary entry; the result is an honest estimate, not a certificate.

Touched: will create `src/v5/server/placement.py`, `src/v5/client/js/screens/placement.js`,
`tests/test_placement.py`; edit `src/v5/server/study.py`, `src/v5/server/app.py`,
`src/v5/client/js/{api.js,main.js,shell.js}`, `src/v5/client/{index.html,sw.js}`,
`tests/test_client_assets.py`, `README.md`, `STATUS.md`, `CHANGELOG.md`,
`GOVERNANCE.md`, this ledger, workspace `agents.md`, portfolio `README.md`.

Verification: planned — `make check`, `make validate --all`, `scripts/check_root_docs.py`,
`make dist-check`, live server check of the placement endpoints.

Sensitive: `git commit`, `git push origin main`, workspace/portfolio doc edits; no
force push, no secrets.

## [2026-12-15 22:46 EET] — Deepseek (CodeBuddy Code), the placement test (P1)

STATUS: SIGN-OUT (landing complete)

Task: Build the next P1 step — a placement test / level exam derived from the lessons'
glossaries, stored in the study state, used by the plan, and shown in the PWA. Done.

Touched: `src/v5/server/placement.py` (new — deterministic 18-question builder, public
view without answers, grading, first-unpassed-level recommendation),
`src/v5/server/study.py` (`placement_result` table, `save_placement`,
`latest_placement`), `src/v5/server/app.py` (`GET/POST /api/study/placement`, plan
picks the next unstarted lesson at/above the placed level, `placement` in the plan
payload), `src/v5/client/js/screens/placement.js` (new Einstufung screen),
`src/v5/client/js/api.js` (`studyPlacement`, `studyPlacementSubmit`),
`src/v5/client/js/{main.js,shell.js}`, `src/v5/client/index.html` (sidebar link),
`src/v5/client/sw.js` (precache + `VERSION = 'v11'`), `tests/test_placement.py` (new,
12 tests incl. a browser test), `tests/test_client_assets.py`, `README.md`,
`STATUS.md` (M14 + NEXT ACTION), `CHANGELOG.md`, `GOVERNANCE.md` (repo map), this
ledger; workspace `agents.md` and portfolio `README.md`.

Why: the app could measure practice (SRS, error log) but never told a learner where to
start. The placement test uses existing glossary content across all six levels — no
invented content, no new dependency, no network call — and its stored level steers the
daily plan.

Verification:
- `make check` → ruff "All checks passed!"; pytest **295 passed** (12 new placement
  tests incl. a Playwright run of `#/placement`).
- `make validate --all` → 18 lessons, 0 errors, 0 warnings.
- `scripts/check_root_docs.py` → OK (8 table rows, 7 allowed); `make dist-check` → OK.
- Live check on real content: `GET /api/study/placement` → 18 questions, 3 per level,
  no `answer` key; all-correct submission → `level: C2`, 18/18, plan next `C2-01`;
  passing A1/A2/B1 and failing B2 → `level: B2`, plan next `B2-01`.
- Result persisted in `placement_result` (`taken_at`, `score`, `total`, `level`,
  `per_level`, `details`).

Left undone: shadowing with Web Speech API (de-DE); P2 tier — dictionary depth, skill
matrix, writing practice with offline rule checks, offline corpus clips; audio for the
six `-03` lessons; remaining 54 lessons toward 72 (M10).

Sensitive: `git commit`, `git push origin main`, workspace/portfolio doc edits; no
force push, no secrets.

## [2026-12-15 22:47 EET] — Deepseek (CodeBuddy Code), shadowing (P1)

STATUS: SIGN-IN (landing in progress)

Task: Build the next P1 step recorded in STATUS.md — shadowing with the browser's
Web Speech API (de-DE): listen to a lesson line, repeat it aloud, get browser
recognition feedback scored by the existing dictation endpoint, with an honest
self-assessment fallback when recognition is unavailable.

Plan: new client screen `src/v5/client/js/screens/shadow.js` at `#/shadow/<lesson_id>`,
linked from the lesson page; prefers rendered line audio, falls back to
`speechSynthesis` (de-DE); uses `SpeechRecognition`/`webkitSpeechRecognition` when
present and `POST /api/study/dictation` for scoring; "Nochmal" logs a `shadow` error;
clean fallback to self-assessment with a note that browser recognition may use the
network (the app itself makes no network call).

Boundaries: no new dependency, no server network call, no new content, Lesson Script
v1 stays frozen.

Touched: will create `src/v5/client/js/screens/shadow.js`, `tests/test_shadow.py`;
edit `src/v5/client/js/screens/lesson.js`, `src/v5/client/js/main.js`,
`src/v5/client/js/shell.js`, `src/v5/client/sw.js` (precache, cache `v12`),
`tests/test_client_assets.py`, `README.md`, `STATUS.md`, `CHANGELOG.md`,
`GOVERNANCE.md` (if needed), this ledger, workspace `agents.md`, portfolio `README.md`.

Verification: planned — `make check`, `make validate --all`, `scripts/check_root_docs.py`,
`make dist-check`, browser check with mocked recognition and fallback.

Sensitive: `git commit`, `git push origin main`, workspace/portfolio doc edits; no
force push, no secrets.

## [2026-12-15 22:50 EET] — Deepseek (CodeBuddy Code), shadowing (P1)

STATUS: SIGN-OUT (landing complete)

Task: Build the next P1 step — shadowing with the browser's Web Speech API (de-DE).
Done.

Touched: `src/v5/client/js/screens/shadow.js` (new — `#/shadow/<lesson_id>`, line
list, plays rendered line audio or `speechSynthesis` de-DE, `SpeechRecognition` /
`webkitSpeechRecognition` de-DE, scores via `POST /api/study/dictation`, logs
`kind: 'shadow'` errors on request, honest self-assessment fallback when recognition
is unavailable), `src/v5/client/js/screens/lesson.js` (Shadowing link),
`src/v5/client/js/main.js` (route), `src/v5/client/js/shell.js` (nav mapping),
`src/v5/client/sw.js` (precache + `VERSION = 'v12'`), `tests/test_shadow.py` (new,
3 Playwright tests), `tests/test_client_assets.py`, `README.md`, `STATUS.md` (M15 +
NEXT ACTION), `CHANGELOG.md`, this ledger; workspace `agents.md` and portfolio
`README.md`.

Why: the loop could test listening, recall and spelling but never speaking. Shadowing
reuses existing lesson lines and the existing dictation scoring endpoint — no new
dependency, no new content, no server network call (browser recognition is a browser
feature and is documented as such in the UI).

Verification:
- `ruff check --no-cache src tests` → "All checks passed!".
- `make check` → **298 passed** (3 new shadowing tests incl. mocked recognition
  match/mismatch + error log, and the no-recognition fallback).
- `make validate --all` → 18 lessons, 0 errors, 0 warnings.
- `scripts/check_root_docs.py` → OK; `make dist-check` → OK; `git diff --check` clean.

Left undone: P2 tier — dictionary depth (gender/case, declension/conjugation tables,
per-word TTS), skill matrix (listen/read/speak/write × CEFR), writing practice with
offline rule checks, offline corpus clips; audio for the six `-03` lessons; remaining
54 lessons toward 72 (M10); M11 release tag.

Sensitive: `git commit`, `git push origin main`, workspace/portfolio doc edits; no
force push, no secrets.

Next for any agent: read this entry; start the P2 tier next (dictionary depth or skill
matrix); do not rescan shadowing measurements.

## [2026-12-15 22:52 EET] — Deepseek (CodeBuddy Code), skill matrix (P2)

STATUS: SIGN-IN (landing in progress)

Task: Build the first P2 step — a skill matrix (Hören, Lesen, Schreiben, Sprechen ×
CEFR A1–C2) derived from the learner's own recorded reviews and shadowing attempts.

Plan: add `level` to study items (lesson level for recall/dictation, sentence ceiling
band for corpus cloze) with an `ALTER TABLE` migration for existing databases; record
every shadowing attempt in a new `skill_event` table via `POST /api/study/shadow`
(the endpoint scores like dictation and stores correct/close); new pure module
`src/v5/server/skills.py` maps deck kinds and shadow events to the four skills and
builds the level × skill matrix (empty cells stay `None`, never a fake 0 %);
`GET /api/study/skills`; new screen `#/skills` (Fertigkeiten) in the sidebar, shell
nav and service worker (cache `v13`).

Boundaries: no new dependency, no server network call, no invented content or
statistics, Lesson Script v1 stays frozen.

Touched: will create `src/v5/server/skills.py`, `src/v5/client/js/screens/skills.js`,
`tests/test_skills.py`; edit `src/v5/server/study.py`, `src/v5/server/app.py`,
`src/v5/corpus/bank.py`, `src/v5/client/js/{api.js,main.js,shell.js}`,
`src/v5/client/index.html`, `src/v5/client/sw.js`, `src/v5/client/js/screens/shadow.js`,
`tests/test_client_assets.py`, `tests/test_corpus_bank.py`, `tests/test_shadow.py`,
`README.md`, `STATUS.md`, `CHANGELOG.md`, `GOVERNANCE.md` (if needed), this ledger,
workspace `agents.md`, portfolio `README.md`.

Verification: planned — `make check`, `make validate --all`, `scripts/check_root_docs.py`,
`make dist-check`, live server check of the skills matrix and shadow endpoint.

Sensitive: `git commit`, `git push origin main`, workspace/portfolio doc edits; no
force push, no secrets.

## [2026-12-15 23:07 EET] — Deepseek (CodeBuddy Code), skill matrix (P2)

STATUS: SIGN-OUT (landing complete)

Task: Build the first P2 step — a skill matrix (Hören, Lesen, Schreiben, Sprechen ×
CEFR A1–C2) from recorded reviews and shadowing attempts. Done.

Touched: `src/v5/server/skills.py` (new — `build_matrix`, `LEVELS`, `SKILLS`,
`KIND_SKILLS`: dictation → listening + writing, corpus → reading + writing, recall/word
→ reading, shadow skill events → speaking; empty cells `None`), `src/v5/server/study.py`
(`study_item.level` column + `ALTER TABLE` migration, `skill_event` table,
`record_skill_event`, `review_events`, `skill_events`, deck items carry lesson level),
`src/v5/corpus/bank.py` (corpus item `level` = sentence ceiling band),
`src/v5/server/app.py` (`GET /api/study/skills`, `POST /api/study/shadow` scoring +
recording), `src/v5/client/js/screens/skills.js` (new Fertigkeiten screen),
`src/v5/client/js/screens/shadow.js` (calls `studyShadow`),
`src/v5/client/js/api.js` (`studyShadow`, `studySkills`),
`src/v5/client/js/{main.js,shell.js}`, `src/v5/client/index.html` (sidebar link),
`src/v5/client/css/v6.css` (`.skill-matrix`), `src/v5/client/sw.js` (precache +
`VERSION = 'v13'`), `tests/test_skills.py` (new, 13 tests incl. browser),
`tests/test_client_assets.py`, `tests/test_corpus_bank.py`, `README.md`, `STATUS.md`
(M16 + NEXT ACTION), `CHANGELOG.md`, `GOVERNANCE.md`, this ledger; workspace
`agents.md` and portfolio `README.md`.

Why: the loop recorded answers per item but never showed which skills and levels the
learner had actually practised. The matrix is derived from recorded reviews and
shadowing attempts only — empty cells stay a dash, never a fabricated 0 %; no new
dependency, no network call, no invented content.

Verification:
- `ruff check --no-cache src tests` → "All checks passed!".
- `make check` → **311 passed** (13 new tests: pure matrix mapping/totals/ignored rows,
  old-DB migration, API per kind, shadow endpoint scoring/404s, browser test of
  `#/skills` empty → filled).
- `make validate` → 18 lessons, 0 errors, 0 warnings.
- `scripts/check_root_docs.py` → OK; `make dist-check` → OK; `git diff --check` clean.
- Live check on real content: `GET /api/study/skills` empty (0 attempts, 6 levels,
  4 skills); graded a dictation, a corpus card and a matching shadow attempt on A1-01
  → Hören 1/1, Lesen 0/1, Schreiben 1/2, Sprechen 1/1; deck 1,368 cards. Corpus item
  level spread pinned: A1 22 / A2 41 / B1 60 / C2 3 (gap-band spread unchanged:
  A1 25 / A2 50 / B1 48 / C2 3).

Left undone: P2 — dictionary depth (gender/case, declension/conjugation tables,
per-word TTS), writing practice with offline rule checks, offline corpus clips; audio
for six `-03` lessons; remaining 54 lessons toward 72 (M10); M11 release tag.

Sensitive: `git commit`, `git push origin main`, workspace/portfolio doc edits; no
force push, no secrets.

Next for any agent: read this entry; build the next P2 step (dictionary depth or
writing practice); do not rescan skill-matrix measurements.

## [2026-12-15 23:09 EET] — Deepseek (CodeBuddy Code), dictionary depth (P2)

STATUS: SIGN-IN (landing in progress)

Task: Build the next P2 step — dictionary depth: gender/case display, the
definite-article case table for nouns, per-word browser speech (de-DE), and real
lesson attestations for each entry.

Plan: new `src/v5/dictionary/forms.py` (`article_paradigm`: standard definite-article
declension for der/die/das, singular + plural, no invented noun/verb forms because the
seed has no genitive or principal parts); new `src/v5/dictionary/attest.py` (real
sentences from lesson segments and glossary examples containing the entry's head word,
cached by lesson mtimes, cap 3); enrich `/api/dict` entries with `forms` and
`attestations`; dictionary screen shows gender, plural, case table, lesson evidence
links, and `Wort hören` / `Beispiel hören` via `speechSynthesis` de-DE (client-only,
app sends nothing).

Boundaries: no new dependency, no server network call, no invented content or grammar
tables beyond the standard article paradigm, Lesson Script v1 stays frozen.

Touched: will create `src/v5/dictionary/forms.py`, `src/v5/dictionary/attest.py`,
`tests/test_dictionary_depth.py`; edit `src/v5/server/app.py`,
`src/v5/client/js/screens/dictionary.js`, `src/v5/client/css/v6.css`, `src/v5/client/sw.js`
(cache `v14`), `README.md`, `STATUS.md`, `CHANGELOG.md`, `GOVERNANCE.md`, this ledger,
workspace `agents.md`, portfolio `README.md`.

Verification: planned — `make check`, `make validate`, `scripts/check_root_docs.py`,
`make dist-check`, live server check of `/api/dict`.

Sensitive: `git commit`, `git push origin main`, workspace/portfolio doc edits; no
force push, no secrets.

## [2026-12-15 23:14 EET] — Deepseek (CodeBuddy Code), dictionary depth (P2)

STATUS: SIGN-OUT (landing complete)

Task: Build the next P2 step — dictionary depth: gender/case display, the
definite-article case table for nouns, per-word browser speech (de-DE), and real
lesson attestations. Done.

Touched: `src/v5/dictionary/forms.py` (new — `article_paradigm`, standard
definite-article table for der/die/das × Nominativ/Akkusativ/Dativ/Genitiv, singular
+ plural), `src/v5/dictionary/attest.py` (new — `search_term`, `attestations` over
lesson segments + glossary examples, whole-word/phrase case-insensitive, cached by
lesson mtimes, cap 3, skips the entry's own example), `src/v5/server/app.py`
(`GET /api/dict` enriches local entries with `forms` and `attestations`),
`src/v5/client/js/screens/dictionary.js` (gender + `Plural:` badges, collapsible
`Fälle` table, `In den Lektionen` links, `Wort hören` / `Beispiel hören` via
`speechSynthesis` de-DE, privacy note), `src/v5/client/css/v6.css` (`.dict-forms`,
`.dict-attest`), `src/v5/client/sw.js` (cache `v14`), `tests/test_dictionary_depth.py`
(new, 10 tests incl. a browser test with mocked speech), `README.md`, `STATUS.md`
(M17 + NEXT ACTION), `CHANGELOG.md`, `GOVERNANCE.md`, this ledger; workspace
`agents.md` and portfolio `README.md`.

Why: the dictionary only listed meaning and example; the seed already holds article
and plural but no genitive or verb principal parts, so the landing adds only what is
honest — the standard article paradigm, real lesson sentences containing the head
word, and client-side speech — with no new dependency, no server network call and no
invented grammar forms.

Verification:
- `ruff check --no-cache src tests` → "All checks passed!".
- `make check` → **321 passed** (10 new tests: paradigm, search terms, whole-word and
  phrase attestations, API enrichment, browser card + mocked de-DE speech).
- `make validate` → 18 lessons, 0 errors, 0 warnings.
- `scripts/check_root_docs.py` → OK; `make dist-check` → OK; `git diff --check` clean.
- Live check on real content: `der Zug` → maskulin, 3 attestations (first from the
  lessons, ~15 ms); `abhängen von` → `forms: null`, 3 attestations; `die Anmeldung`
  → feminin, 3 attestations; `hallo` → 3 attestations; unknown word → no local
  entries, 4 outbound links.

Left undone: P2 — writing practice with offline rule checks, offline corpus clips;
audio for six `-03` lessons; remaining 54 lessons toward 72 (M10); M11 release tag.

Sensitive: `git commit`, `git push origin main`, workspace/portfolio doc edits; no
force push, no secrets.

Next for any agent: read this entry; build the next P2 step (writing practice with
offline rule checks, then offline corpus clips); do not rescan dictionary-depth
measurements.

## [2026-12-15 23:17 EET] — Deepseek (CodeBuddy Code), writing practice (P2)

STATUS: SIGN-IN (landing in progress)

Task: Build the next P2 step — writing practice with offline rule checks: a
`#/writing/<lesson_id>` screen with a lesson prompt and a deterministic local
checker (no model, no network).

Plan: new pure module `src/v5/server/writing.py` (`split_sentences`, `noun_heads`
from the dictionary seed excluding noun/other-POS collisions, `check_text` returning
six checks: length, sentence start, sentence end, known-noun capitalisation, spacing,
and at least two lesson glossary words); `POST /api/writing/check` using the lesson
detail and the dictionary seed; new screen `src/v5/client/js/screens/writing.js`
with lesson selector, prompt (can-do + glossary chips), textarea with localStorage
draft, Prüfen and per-rule results; sidebar link, lesson-page link, service worker
cache `v15`.

Boundaries: no new dependency, no server network call, no model, no invented content
or fake scores; Lesson Script v1 stays frozen.

Touched: will create `src/v5/server/writing.py`,
`src/v5/client/js/screens/writing.js`, `tests/test_writing.py`; edit
`src/v5/server/app.py`, `src/v5/client/js/{api.js,main.js,shell.js}`,
`src/v5/client/index.html`, `src/v5/client/js/screens/lesson.js`,
`src/v5/client/css/v6.css`, `src/v5/client/sw.js`, `tests/test_client_assets.py`,
`README.md`, `STATUS.md`, `CHANGELOG.md`, `GOVERNANCE.md`, this ledger, workspace
`agents.md`, portfolio `README.md`.

Verification: planned — `make check`, `make validate`, `scripts/check_root_docs.py`,
`make dist-check`, live server check of `/api/writing/check`.

Sensitive: `git commit`, `git push origin main`, workspace/portfolio doc edits; no
force push, no secrets.

## [2026-12-15 23:25 EET] — Deepseek (CodeBuddy Code), writing practice (P2)

STATUS: SIGN-OUT (landing complete)

Task: Build the next P2 step — writing practice with offline rule checks: a
`#/writing/<lesson_id>` screen with a lesson prompt and a deterministic local
checker. Done.

Touched: `src/v5/server/writing.py` (new — `split_sentences`, `words`, `noun_heads`
from the dictionary seed excluding noun/other-POS collisions, `check_text` with six
deterministic checks: length, sentence_start, sentence_end, noun_caps, spacing,
glossary), `src/v5/server/app.py` (`POST /api/writing/check`, 404 on unknown lesson;
import block sorted), `src/v5/client/js/screens/writing.js` (new — `#/writing/<id>`
with lesson select, prompt + glossary chips, localStorage draft
`v6.writing.<lessonId>`, `Prüfen` and per-rule result), `src/v5/client/js/api.js`
(`writingCheck`), `src/v5/client/js/main.js` (import + `/writing` route),
`src/v5/client/js/shell.js` (`NAV_FOR_PATH`), `src/v5/client/index.html` (sidebar
Schreiben link), `src/v5/client/js/screens/lesson.js` (Schreiben link),
`src/v5/client/css/v6.css` (`.writing-*`), `src/v5/client/sw.js` (cache `v15`,
precache `writing.js`), `tests/test_client_assets.py` (writing in REQUIRED_FILES +
SCREENS), `tests/test_writing.py` (new, 14 tests incl. a browser test),
`README.md`, `STATUS.md` (M18 + NEXT ACTION), `CHANGELOG.md`, `GOVERNANCE.md`, this
ledger; workspace `agents.md` and portfolio `README.md`.

Why: the learning loop had no productive writing practice; a deterministic local
checker (seed noun heads minus noun/other-POS collisions, lesson glossary) gives
honest rule feedback with no model, no network, no new dependency and no invented
score.

Verification: `ruff check --no-cache src tests` → "All checks passed!"; `make check`
→ **335 passed**; `make validate` → 18 lessons 0/0; `check_root_docs` OK;
`make dist-check` OK; `git diff --check` clean; live `/api/writing/check` on real
A1-01 → 200 with 6 checks (sentence_start false for a lowercase start, the rest
true).

Left undone: P2 — offline corpus clips; audio for six `-03` lessons; remaining 54
lessons toward 72 (M10); M11 release tag.

Next for any agent: read this entry; build offline corpus clips next (last P2
item); do not rescan writing-practice measurements.

Sensitive: `git commit`, `git push origin main`, workspace/portfolio doc edits; no
force push, no secrets.

## [2026-12-15 23:27 EET] — Deepseek (CodeBuddy Code), offline corpus clips (P2)

STATUS: SIGN-IN (landing in progress)

Task: Build the last P2 step — offline corpus clips: the video clip feature needs
internet today, so give the clip screen an honest offline fallback from the local
corpus (clip transcript + browser de-DE speech) without downloading or re-hosting
YouTube content.

Plan: `src/v5/corpus/bank.py` gains `clip_transcripts(path)` (clip_id → text_de,
cached by mtime); `GET /api/media/{lesson_id}` returns `transcripts` for the primary
and alternate picks; `src/v5/client/js/screens/clip.js` keeps the YouTube embed
online, shows the selected clip's local transcript with a `Vorlesen` button
(`speechSynthesis` de-DE), and when the browser is offline swaps the iframe for an
explicit offline card (video needs internet; transcript stays readable/spoken),
reacting to online/offline events; CSS; service-worker cache `v16`;
`tests/test_offline_clips.py` (API + browser online/offline); docs updated.

Boundaries: no new dependency, no server network call, no downloaded or re-hosted
YouTube media, no invented content; Lesson Script v1 stays frozen.

Touched: will edit `src/v5/corpus/bank.py`, `src/v5/server/app.py`,
`src/v5/client/js/screens/clip.js`, `src/v5/client/css/v6.css`,
`src/v5/client/sw.js`; create `tests/test_offline_clips.py`; update `README.md`,
`STATUS.md`, `CHANGELOG.md`, `GOVERNANCE.md`, this ledger, workspace `agents.md`,
portfolio `README.md`.

Verification: planned — `make check`, `make validate`,
`scripts/check_root_docs.py`, `make dist-check`, live `/api/media/A1-01`.

Sensitive: `git commit`, `git push origin main`, workspace/portfolio doc edits; no
force push, no secrets.

## [2026-12-15 23:31 EET] — Deepseek (CodeBuddy Code), offline corpus clips (P2)

STATUS: SIGN-OUT (landing complete)

Task: Build the last P2 step — offline corpus clips. Done.

Touched: `src/v5/corpus/bank.py` (new `clip_transcripts(path)`: clip_id → `text_de`,
cached by mtime, skips malformed/empty lines), `src/v5/server/app.py`
(`GET /api/media/{lesson_id}` now returns `transcripts` for the primary and
alternate picks), `src/v5/client/js/screens/clip.js` (online keeps the
privacy-enhanced YouTube iframe; always shows the selected clip's local transcript
with a `Vorlesen` button using `speechSynthesis` de-DE; when offline swaps the
iframe for an explicit offline card; reacts to `online`/`offline` events and
cleans up listeners/speech), `src/v5/client/css/v6.css` (`.clip-frame.is-offline`,
`.clip-offline`, `.clip-transcript*`), `src/v5/client/sw.js` (cache `v16`),
`tests/test_offline_clips.py` (new, 5 tests incl. 2 browser tests), `README.md`,
`STATUS.md` (M19 + NEXT ACTION), `CHANGELOG.md`, `GOVERNANCE.md`, this ledger;
workspace `agents.md` and portfolio `README.md`.

Why: the original P2 item was "Offline corpus clips — the video feature needs
internet today". Downloading or re-hosting YouTube media is forbidden by the
project's provenance rules, and the corpus clips have no local audio; the honest
offline fallback is the already-local transcript plus browser de-DE speech, with an
explicit offline card instead of a dead iframe.

Verification: `ruff check --no-cache src tests` → "All checks passed!"; `make check`
→ **340 passed**; `make validate` → 18 lessons 0/0; `check_root_docs` OK;
`make dist-check` OK; `git diff --check` clean; live `/api/media/{A1-01,B1-02,C2-02}`
→ 3 picks and 3 transcripts each (primary 588 / 1014 / 926 chars).

Left undone: audio for six `-03` lessons (needs VoiceStudio with a loaded model);
remaining 54 lessons toward 72 (M10); M11 release tag. P2 tier is complete.

Next for any agent: read this entry; no P2 items remain — pick up audio for the
`-03` lessons when VoiceStudio is available or continue lesson authoring (M10); do
not rescan offline-clip measurements.

Sensitive: `git commit`, `git push origin main`, workspace/portfolio doc edits; no
force push, no secrets.

## [2026-12-15 23:36 EET] — Deepseek (CodeBuddy Code), render the six `-03` lessons

STATUS: SIGN-IN (landing in progress)

Task: VoiceStudio is running; render audio for the six text-only `-03` lessons
(A1-03, A2-03, B1-03, B2-03, C1-03, C2-03 — 527 segments total) so all 18 lessons
have audio, then verify and record it.

Plan: run `make render ID=<lesson>` sequentially for the six lessons with the
existing pipeline (VoiceStudio `http://127.0.0.1:3900`, six design profiles present,
all six voice profile ids confirmed in `/v1/audio/voices`); verify each manifest
`script_hash`, timeline, per-segment lines, SRT and ffprobe duration; update docs
(README audio 12→18, STATUS, CHANGELOG, portfolio README) and run the gates.

Boundaries: no new dependency, no Lesson Script v1 changes, `content/audio/` stays
git-ignored and is never committed.

Touched: will create `content/audio/{A1-03,A2-03,B1-03,B2-03,C1-03,C2-03}/`
(derived, ignored); update `README.md`, `STATUS.md`, `CHANGELOG.md`, this ledger,
workspace `agents.md`, portfolio `README.md`.

Verification: planned — `make render` per lesson, `make validate`, `make check`,
`scripts/check_root_docs.py`, `make dist-check`, `/api/health` rendered 18/18 and
`/api/audio/<id>` for each new lesson.

Sensitive: local audio writes (git-ignored), `git commit`, `git push origin main`,
workspace/portfolio doc edits; no force push, no secrets.

## [2026-12-16 00:00 EET] — Deepseek (CodeBuddy Code), render the six `-03` lessons

STATUS: SIGN-OUT (landing complete)

Task: VoiceStudio is running; render audio for the six text-only `-03` lessons
(A1-03, A2-03, B1-03, B2-03, C1-03, C2-03 — 527 segments total) so all 18 lessons
have audio, then verify and record it. Done.

Touched: `content/audio/{A1-03,A2-03,B1-03,B2-03,C1-03,C2-03}/` (derived,
git-ignored: `lesson.mp3`, `lesson.srt`, `timeline.json`, `manifest.json`,
`lines/*.wav`; 372 MB total audio; `dist/mannschaft-full.zip` built locally,
git-ignored, 304.19 MiB), `README.md` (Audio 18/18, Voices, full zip size/text),
`STATUS.md` (NEXT ACTION audio 18/18, M20 row, log row), `CHANGELOG.md` (audio
bullet), this ledger; workspace `agents.md` and portfolio `README.md` (all 18 with
rendered audio, full 304 MB).

Why: the six `-03` lessons were the only lessons without audio, and the owner
confirmed VoiceStudio was running (127.0.0.1:3900, `/health` ok, rocm, omnivoice
0.5.8; all six design profile ids present in `/v1/audio/voices`).

Verification: `make render` per lesson → A1-03 61 segs 286.2 s −16.22 LUFS −6 ms,
A2-03 49 segs 246.4 s −16.71 LUFS +1 ms, B1-03 96 segs 353.2 s −16.87 LUFS +1 ms,
B2-03 105 segs 404.2 s −16.51 LUFS +1 ms, C1-03 95 segs 388.2 s −16.80 LUFS
−2 ms, C2-03 121 segs 556.9 s −17.17 LUFS −3 ms; every manifest `script_hash`
matches its current lesson JSON, timeline ids equal segment ids, line count equals
segment count, SRT cues present, ffprobe vs manifest drift −6…+3 ms. `/api/health`
→ `lessons: {total: 18, rendered: 18}`; `/api/audio/<id>` 200 and Range 206 for all
six; `/api/lessons/<id>` summary `rendered: true`. `make check` → **340 passed**;
`make validate` → 18 lessons 0/0; `check_root_docs` OK; `make dist-check` OK;
`git diff --check` clean.

Left undone: remaining 54 lessons toward 72 (M10); M11 release tag.

Next for any agent: read this entry; continue lesson authoring toward 72 (M10) or
prepare M11 release; do not re-render the 18 lessons — all are current.

Sensitive: local audio writes (git-ignored), `git commit`, `git push origin main`,
workspace/portfolio doc edits; no force push, no secrets.
