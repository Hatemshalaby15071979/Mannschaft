"""The corpus comprehension bank: cloze exercises derived from the mined clips.

The 790 real clips in `content/corpus/clips.jsonl` are the one source of authentic
German the app has beyond the authored lessons. This module turns their transcripts
into fill-the-gap sentences at read time — never a second copy of the content — so
the deck follows the corpus the same way it follows the lessons.

The policy is measured, not guessed (2026-12-16 measurements over the real corpus):

* a sentence must be clean German (6–18 words, sentence case, terminal punctuation,
  no quotes or brackets, no space-before-punctuation, no adjacent duplicate token,
  no repeated adjacent bigram, no English token, no filler opener);
* the gap must be a dictionary-known, glossed content word at position ≥ 1, so the
  answer is determinate and the English hint is real;
* the gap's surface must agree in case with the entry's part of speech — a noun is
  capitalised mid-sentence, a verb/adjective/adverb is not — so "die Macht" can never
  gloss a finite verb `macht` with "the power";
* at least 30 % of the sentence's content words must be known to the band map or the
  dictionary, so an exercise is never mostly noise;
* each item carries a `level`: the source clip's mined `level_est` — the playlist level
  the clip was mined from — falling back to the sentence's highest band-map content
  band, then to the gap's band;
* a banded gap word may sit at most one band above the card's level, so a card never
  asks for a word far harder than the material that carries it;
* at most 6 exercises per distinct gap word, so one word cannot flood the deck.

Two 2026-12-16 corrections to the earlier policy. The level used to be the sentence's
band-map ceiling, which inverted the deck: `config/de_bands.json` is a 552-word
glossary-first-appearance map, so the advanced vocabulary of a B2 clip simply was not
in it, the ceiling of a B2 sentence came out A1/B1, and the deck measured A1 62 / A2 76
/ B1 82 / B2 3 / C1 0 / C2 3 while 455 of the 790 clips are B2. And the gap used to
require a banded word, which limited the whole bank to the 163 words that are both
dictionary heads and band-mapped — 62 of them ever appeared. The clip's own level is
the honest reading load, and a word an authored lesson already teaches is a legal
answer whether or not the thin band map knows it.

Measured at these constants: 860 exercises, 364 distinct gap words, band spread
A1 7 / A2 165 / B1 207 / B2 473 / C1 8 / C2 0. The spread follows the corpus, not the
levels: the 790 clips hold 3 A1 and 12 C1 clips, 455 are B2, and none are C2 — so the
corpus bank cannot produce C2 material, and C2 practice comes from the authored
lessons. Nothing is invented to fill a gap in the source.
"""

from __future__ import annotations

import hashlib
import json
import re
from collections import Counter
from pathlib import Path

from .score import LEVELS, tokens, word_bands

# The shipped policy. Changing any of these changes the measured figures above.
COVERAGE_FLOOR = 0.3
GAP_BAND_TOLERANCE = 1
REPEAT_CAP = 6
MIN_WORDS = 6
MAX_WORDS = 18
MIN_TOKENS = 5

# Parts of speech whose surface is capitalised mid-sentence in German.
_NOUN_POS = frozenset({"noun", "name"})

_ORDER = {level: index for index, level in enumerate(LEVELS)}
# Hyphenated compounds stay one token ("Schlittschuh-Laufen").
_COMPOUND_RE = re.compile(r"[A-Za-zÄÖÜäöüß]+(?:-[A-Za-zÄÖÜäöüß]+)*")
_SENTENCE_RE = re.compile(r"(?<=[.!?])\s+")
_SPACE_BEFORE_PUNCT_RE = re.compile(r"\s[,.!?;:]")

# Function words are grammar, not vocabulary. A gap filled with one tests nothing.
_CLOSED = set(
    """aber alle allem allen aller alles als also am an ander andere anderem anderen anderer
    anderes auch auf aus bei beim bin bis bist da dabei dadurch dafür dagegen daher dahin
    damit danach daneben dann daran darauf daraus darf darin darüber darum das dass dasselbe
    davon dazu dein deine deinem deinen deiner deises dem den denen denn der deren derer
    derselbe des dessen deshalb dich die dies diese dieselbe diesem diesen dieser dieses dir
    doch dort du durch ein eine einem einen einer jedes einige einigen einiger einiges einmal
    er es etwas euch euer eure eurem euren eurer eures für gegen gewesen gibt hab habe haben
    hat hatte hatten hier hin hinter ich ihm ihn ihnen ihr ihre ihrem ihren ihrer ihres im
    immer in indem ins ist ja jede jedem jeden jeder jedes jener jetzt kann kein keine keinem
    keinen keiner keises können könnte machen man manche manchem manchen mancher manches mein
    meine meinem meinen meiner meises mich mir mit muss musste nach nicht nichts noch nun nur
    ob oder ohne schon sehr sein seine seinem seinen seiner seines seit selbst sich sie sind so
    solche solchem solchen solcher solches soll sollte sondern sonst über um und uns unse unser
    unsere unserem unseren unserer unses unter viel vom von vor war waren warum was weg weil
    weiter welche welchem welchen welcher welches wenn werde werden wie wieder will wir wird
    wirst wo wollen wollte würde würden zu zum zur zwar zwischen sein werden können müssen soll
    dürfen mögen ja nein doch eben wohl gar kaum womit woran wozu weshalb wieso wer wessen wem
    wen wohin woher wie viele was für""".split()  # noqa: SIM905
)

# Real words, but too vague to be a fair gap — they flood the bank and test nothing.
_DISCOURSE = set(
    """vielleicht halt mehr bitte danke eben wirklich eigentlich gerade natürlich
    wahrscheinlich bestimmt tatsächlich trotzdem bald schon noch nur immer nie manchmal oft
    wieder sonst wohl gar kaum ziemlich etliche""".split()  # noqa: SIM905
)

_FILLERS = set(
    "äh ähm öh öhm halt also na ja quasi irgendwie eigentlich".split()  # noqa: SIM905
)

# Words that are English and unknown to both German oracles. Ordinary German words that
# happen to look English ("in", "so", "was", "also", "will") are deliberately absent.
_ENGLISH = set(
    """the and of to are you your they them their there here what when where who how why
    very really just more most some any all thing things going know think want need good bad
    great big small new old nice cool pretty much way lot lots okay yes maybe probably actually
    basically non existent live about from with that this have has had were not but can will
    would could should for these those being been""".split()  # noqa: SIM905
)


def head_word(entry: dict) -> str | None:
    """The one word a dictionary entry teaches.

    A noun's head is its last token ("das Anliegen" → "anliegen"), a verb's head is
    its first ("abhängen von" → "abhängen"), a multi-word phrase has none. Assigning
    a phrase's gloss to every token is wrong ("der Abend" would give "der" the
    meaning "the evening").
    """
    de = str(entry.get("de") or "").strip()
    pos = str(entry.get("pos") or "").strip()
    parts = [token.lower() for token in tokens(de)]
    if not parts:
        return None
    if pos == "phrase" and len(parts) > 1:
        return None
    if pos == "noun":
        return parts[-1]
    if pos == "verb":
        return parts[0]
    return parts[-1]


def gloss_map(entries: list[dict]) -> tuple[dict[str, str], set[str]]:
    """Return (head word → English gloss, set of head words) for a seed."""
    gloss: dict[str, str] = {}
    heads: set[str] = set()
    for entry in entries:
        head = head_word(entry)
        if not head:
            continue
        heads.add(head)
        meaning = str(entry.get("en") or "").strip()
        if meaning and head not in gloss:
            gloss[head] = meaning
    return gloss, heads


def pos_map(entries: list[dict]) -> dict[str, str]:
    """Return head word → part of speech, first entry winning (like `gloss_map`)."""
    out: dict[str, str] = {}
    for entry in entries:
        head = head_word(entry)
        if not head or head in out:
            continue
        part = str(entry.get("pos") or "").strip().lower()
        if part:
            out[head] = part
    return out


def surface_matches_pos(surface: str, part: str) -> bool:
    """Whether the capitalisation of a mid-sentence token fits its part of speech.

    German capitalises nouns only (and names), so a lowercase `macht` is never the
    noun "die Macht" and a capitalised `Wichtig` is never the adjective `wichtig`.
    An entry without a recorded part of speech is allowed — it cannot be contradicted.
    """
    if not surface or not part:
        return True
    return surface[0].isupper() if part in _NOUN_POS else not surface[0].isupper()


def load_entries(path: Path) -> list[dict]:
    """Read the dictionary seed entries, or none if the file is absent."""
    try:
        payload = json.loads(Path(path).read_text(encoding="utf-8"))
    except (OSError, json.JSONDecodeError):
        return []
    entries = payload.get("entries") if isinstance(payload, dict) else None
    return entries if isinstance(entries, list) else []


def load_clips(path: Path) -> list[dict]:
    """Read the mined clips, skipping malformed lines."""
    clips: list[dict] = []
    try:
        lines = Path(path).read_text(encoding="utf-8").splitlines()
    except OSError:
        return clips
    for line in lines:
        if not line.strip():
            continue
        try:
            clip = json.loads(line)
        except json.JSONDecodeError:
            continue
        if isinstance(clip, dict):
            clips.append(clip)
    return clips


_transcripts_cache: dict[str, tuple[float, dict[str, str]]] = {}


def clip_transcripts(path: Path) -> dict[str, str]:
    """Map clip_id to the clip's transcript (``text_de``), cached by mtime.

    Used by the clip screen's offline fallback: the video itself needs the
    internet, the transcript is already local.
    """
    try:
        mtime = Path(path).stat().st_mtime
    except OSError:
        return {}
    cached = _transcripts_cache.get(str(path))
    if cached is not None and cached[0] == mtime:
        return cached[1]
    out: dict[str, str] = {}
    for clip in load_clips(path):
        clip_id = str(clip.get("clip_id") or "").strip()
        text = str(clip.get("text_de") or "").strip()
        if clip_id and text:
            out[clip_id] = text
    _transcripts_cache[str(path)] = (mtime, out)
    return out


def split_sentences(text: str) -> list[str]:
    """Split a transcript into candidate sentences."""
    out: list[str] = []
    normalised = re.sub(r"\s+", " ", str(text or "").replace("…", "...")).strip()
    for raw in _SENTENCE_RE.split(normalised):
        sentence = raw.strip()
        if not sentence:
            continue
        for part in re.split(r"\s{2,}", sentence):
            if part.strip():
                out.append(part.strip())
    return out


def is_clean(sentence: str, *, no_repeated_bigram: bool = True) -> bool:
    """Whether a caption sentence is clean enough to be an exercise."""
    words = sentence.split()
    if not (MIN_WORDS <= len(words) <= MAX_WORDS):
        return False
    if not sentence[0].isupper() or sentence[-1] not in ".!?":
        return False
    if any(char in sentence for char in "\"'()[]{}…*"):
        return False
    if _SPACE_BEFORE_PUNCT_RE.search(sentence) or re.search(r"\s{2,}", sentence):
        return False
    found = _COMPOUND_RE.findall(sentence)
    if len(found) < MIN_TOKENS:
        return False
    low = [token.lower() for token in found]
    if any(low[i] == low[i + 1] for i in range(len(low) - 1)):
        return False
    if no_repeated_bigram:
        bigrams = [(low[i], low[i + 1]) for i in range(len(low) - 1)]
        if len(bigrams) != len(set(bigrams)):
            return False
    if low[0] in _FILLERS:
        return False
    return not any(token in _ENGLISH for token in low)


def build_corpus_items(
    clips_path: Path,
    dictionary_path: Path,
    *,
    bands: dict[str, str] | None = None,
    entries: list[dict] | None = None,
    cap: int = REPEAT_CAP,
    floor: float = COVERAGE_FLOOR,
    tolerance: int = GAP_BAND_TOLERANCE,
) -> list[dict]:
    """Derive the cloze deck from the corpus, bands and dictionary seed.

    Deterministic: the same files always yield the same items in the same order, so
    an item keeps the scheduling it earned across restarts.
    """
    band_map = bands if bands is not None else word_bands()
    seed_entries = entries if entries is not None else load_entries(dictionary_path)
    gloss, heads = gloss_map(seed_entries)
    parts = pos_map(seed_entries)
    rows: list[tuple[dict, str, dict]] = []
    seen_sentences: set[str] = set()

    for clip in load_clips(clips_path):
        clip_level = str(clip.get("level_est") or "").strip()
        if clip_level not in _ORDER:
            clip_level = ""
        for sentence in split_sentences(clip.get("text_de") or ""):
            if not is_clean(sentence):
                continue
            key = sentence.lower()
            if key in seen_sentences:
                continue
            seen_sentences.add(key)

            matches = list(_COMPOUND_RE.finditer(sentence))
            surfaces = [match.group(0) for match in matches]
            low = [token.lower() for token in surfaces]

            content = [
                band_map[token]
                for index, token in enumerate(low)
                if token in band_map and token not in _CLOSED and token not in _DISCOURSE
                and len(token) >= 3
            ]
            ceiling = None
            for band in content:
                if ceiling is None or _ORDER[band] > _ORDER[ceiling]:
                    ceiling = band

            content_words = [
                token for token in low if token not in _CLOSED and token not in _DISCOURSE
            ]
            known = [
                token for token in content_words if token in band_map or token in heads
            ]
            coverage = len(known) / len(content_words) if content_words else 0.0
            if coverage < floor:
                continue

            # The card's level is the source clip's own level: that is the playlist the
            # clip was mined from, the only signal that survives the thin band map.
            level = clip_level or ceiling

            candidates: list[dict] = []
            for index, (surface, token) in enumerate(zip(surfaces, low, strict=True)):
                if index == 0 or token in _CLOSED or token in _DISCOURSE or len(token) < 3:
                    continue
                if token not in heads or not gloss.get(token):
                    continue
                if not surface_matches_pos(surface, parts.get(token, "")):
                    continue
                band = band_map.get(token)
                if level and band is not None and _ORDER[band] - _ORDER[level] > tolerance:
                    continue
                candidates.append(
                    {
                        "index": index,
                        "surface": surface,
                        "low": token,
                        "band": band,
                        "gloss": gloss[token],
                    }
                )
            if not candidates:
                continue

            # Prefer the hardest known answer; unbanded words rank below banded ones,
            # and a longer surface wins a tie (a compound is a better exercise).
            best = max(
                candidates,
                key=lambda c: (_ORDER[c["band"]] if c["band"] else -1, len(c["surface"])),
            )
            rows.append((clip, sentence, best, level))

    repeats: Counter[str] = Counter()
    items: list[dict] = []
    for clip, sentence, gap, level in rows:
        if repeats[gap["low"]] >= cap:
            continue
        repeats[gap["low"]] += 1
        matches = list(_COMPOUND_RE.finditer(sentence))
        match = matches[gap["index"]]
        gapped = sentence[: match.start()] + "___" + sentence[match.end() :]
        clip_id = str(clip.get("clip_id") or clip.get("video_id") or "clip")
        digest = hashlib.sha1(sentence.encode("utf-8")).hexdigest()[:8]
        items.append(
            {
                "item_id": f"corpus:{clip_id}:{gap['low']}:{gap['index']}:{digest}",
                "kind": "corpus",
                "lesson_id": None,
                "segment_id": None,
                # The card is labelled by the reading load of the clip it came from.
                "level": level or gap["band"],
                # The gloss is the hint; the answer itself stays in `back` and is
                # never sent to the client before the attempt.
                "front": f"{gapped}\n{gap['gloss']}",
                "back": gap["surface"],
                "has_audio": 0,
            }
        )
    return items
