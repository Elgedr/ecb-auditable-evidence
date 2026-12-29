"""A mechanical language check (D1, C14).

It lists texts that may not be in English, by counting common function words in
the first 150 words, because LSEG's language tag is not always right. It
decides nothing: E1 stays a screening decision.
"""

from __future__ import annotations

import re

FUNCTION_WORDS = {
    "en": "the of and to in a is that for on with as by at from was are it has be have said "
          "will would its this which".split(),
    "it": "il lo la gli le di del della dei che e per con una un nel nella sono ha anche "
          "più non alla al si".split(),
    "de": "der die das und ist nicht mit den dem des ein eine sich auf für von zu im auch "
          "wird nach".split(),
    "fr": "le la les des et est une pour dans qui que du sur au aux pas plus par ont "
          "sont avec".split(),
    "es": "el la los las de del y que en un una por con para es se al su sus como más "
          "ha".split(),
}
_WORD = re.compile(r"[^\W\d_]+", re.UNICODE)
MIN_ENGLISH_SHARE = 0.10
MIN_WORDS = 20


def shares(text: str) -> dict[str, float]:
    words = [w.lower() for w in _WORD.findall(text or "")]
    if not words:
        return {lang: 0.0 for lang in FUNCTION_WORDS}
    return {lang: round(sum(w in set(fw) for w in words) / len(words), 3)
            for lang, fw in FUNCTION_WORDS.items()}


def possible_non_english(text: str) -> tuple[bool, str, dict[str, float]]:
    """(listed, most likely language, shares). Too short a text is not listed."""
    s = shares(text)
    if len(_WORD.findall(text or "")) < MIN_WORDS:
        return False, "en", s
    other = max((lang for lang in s if lang != "en"), key=lambda lang: s[lang])
    listed = s[other] > s["en"] or s["en"] < MIN_ENGLISH_SHARE
    return listed, (other if s[other] > s["en"] else "en"), s


def check(reg) -> list[dict]:
    """One row per candidate in a window whose screening text may not be English."""
    rows = []
    for c in reg.candidates:
        if c.meeting_id is None or not c.lead:
            continue
        listed, lang, s = possible_non_english(c.lead)
        if listed:
            rows.append({"candidate_id": c.candidate_id, "meeting_id": c.meeting_id.isoformat(),
                         "likely": lang, **{f"share_{k}": v for k, v in s.items()}})
    return rows
