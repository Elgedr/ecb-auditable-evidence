"""Span verification (codebook §2.5): the same verify() for the hand coding and the model.

The document is its stored coding text (protocol D13), and its text is the
sentences joined by single spaces. A claim over several sentences is matched as
one joined and normalised text, so only the last full stop is removed.
"""

from __future__ import annotations

import re
import unicodedata
from dataclasses import dataclass

SINGLE_QUOTES = "‘’‚‛"
DOUBLE_QUOTES = "“”„‟«»"
DASHES = "‐‑‒–—―−"
ZERO_WIDTH = "​‌‍⁠﻿­"
_TABLE = str.maketrans({**{c: "'" for c in SINGLE_QUOTES}, **{c: '"' for c in DOUBLE_QUOTES},
                        **{c: "-" for c in DASHES}, **{c: None for c in ZERO_WIDTH}})
_SPACES = re.compile(r"\s+")


def normalise(text: str) -> str:
    """Steps 1-7 of §2.5, in that order. Nothing else changes."""
    text = unicodedata.normalize("NFKC", text)        # 1
    text = text.translate(_TABLE)                      # 2-5
    text = _SPACES.sub(" ", text).strip()              # 6
    return text[:-1] if text.endswith(".") else text   # 7


@dataclass(frozen=True)
class Result:
    span_verified: bool
    span_matches: int
    span_start: int | None     # in document_text(), from 0
    span_end: int | None       # exclusive
    first: int | None          # the first matching sentence number, from 1
    last: int | None


def document_text(sentences: list[str]) -> str:
    return " ".join(sentences)


def verify(span: str, sentences: list[str]) -> Result:
    """Match a span against the document's sentences (in order). Whole
    sentences only: one sentence, or consecutive sentences joined by a
    single space. The first match is used; span_matches counts them all."""
    target = normalise(span)
    starts, pos = [], 0
    for s in sentences:
        starts.append(pos)
        pos += len(s) + 1
    matches = []
    if target:
        for i in range(len(sentences)):
            for j in range(i, len(sentences)):
                run = normalise(" ".join(sentences[i:j + 1]))
                if len(run) > len(target):
                    break
                if run == target:
                    matches.append((i, j))
    if not matches:
        return Result(False, 0, None, None, None, None)
    i, j = matches[0]
    return Result(True, len(matches), starts[i], starts[j] + len(sentences[j]), i + 1, j + 1)
