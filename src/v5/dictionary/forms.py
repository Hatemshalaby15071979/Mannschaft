"""Grammatical forms the dictionary can show without inventing content.

The seed carries the article (der/die/das) and plural for most nouns, but no
genitive form and no verb principal parts. So the only declension table shown is
the standard definite-article paradigm for the noun's gender — grammar, not a
claim about an unattested word form. Verbs get no invented conjugation table;
the dictionary shows real lesson sentences (attestations) instead.
"""

from __future__ import annotations

CASES = ("Nominativ", "Akkusativ", "Dativ", "Genitiv")

# The definite article by gender and case, singular and plural.
_ARTICLE_TABLE: dict[str, dict[str, dict[str, str]]] = {
    "der": {
        "singular": {"Nominativ": "der", "Akkusativ": "den", "Dativ": "dem", "Genitiv": "des"},
        "plural": {"Nominativ": "die", "Akkusativ": "die", "Dativ": "den", "Genitiv": "der"},
    },
    "die": {
        "singular": {"Nominativ": "die", "Akkusativ": "die", "Dativ": "der", "Genitiv": "der"},
        "plural": {"Nominativ": "die", "Akkusativ": "die", "Dativ": "den", "Genitiv": "der"},
    },
    "das": {
        "singular": {"Nominativ": "das", "Akkusativ": "das", "Dativ": "dem", "Genitiv": "des"},
        "plural": {"Nominativ": "die", "Akkusativ": "die", "Dativ": "den", "Genitiv": "der"},
    },
}

_GENDER_LABEL = {"der": "maskulin", "die": "feminin", "das": "neutrum"}


def article_paradigm(article: str | None) -> dict | None:
    """The definite-article case table for ``der``/``die``/``das``, else None."""
    key = str(article or "").strip().lower()
    table = _ARTICLE_TABLE.get(key)
    if table is None:
        return None
    return {
        "article": key,
        "gender": _GENDER_LABEL[key],
        "rows": [
            {
                "case": case,
                "singular": table["singular"][case],
                "plural": table["plural"][case],
            }
            for case in CASES
        ],
    }
