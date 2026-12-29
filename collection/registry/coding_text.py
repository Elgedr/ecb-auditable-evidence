"""The coding text (D13): the text both evidence arms read.

It is built once from the cleaned text (D20). Summary bullets are left out,
each paragraph is split into sentences with pySBD, headings are kept as
context, and a sentence broken across paragraphs is joined. The coding text is
stored with its SHA-256, and every later step (hand coding, extraction, span
verification, matching) uses its sentences. The headline is shown above the
text and never split.
"""

from __future__ import annotations

import hashlib
import json
import re
from dataclasses import dataclass

from . import story_text

PYSBD_VERSION = "0.3.4"


@dataclass(frozen=True)
class Sentence:
    paragraph: int      # index among the coding text's paragraphs, from 0
    text: str


TIME_ZONE = re.compile(r"^\(?(?:ET|EST|EDT|CT|CST|CDT|PT|PST|PDT|GMT|BST|UTC|CET|CEST|EET|EEST|"
                       r"JST|HKT|SGT|AEST|AEDT|IST)\b")
AM_PM_END = re.compile(r"\b[ap]\.m\.$")


_CLOSERS = " \"'”’)]"


def _all_caps(text: str) -> bool:
    letters = [ch for ch in text if ch.isalpha()]
    return len(letters) >= 2 and not any(ch.islower() for ch in letters)


def mostly_capitals(paragraphs: list[str]) -> bool:
    """Whether most letters of the text are capitals (a BRIEF in capitals)."""
    letters = [ch for p in paragraphs for ch in p if ch.isalpha()]
    return bool(letters) and sum(ch.isupper() for ch in letters) * 2 > len(letters)


def is_heading(paragraph: str) -> bool:
    """All letters capitals, and no full stop at the end (D13). Whether the
    text is mostly in capitals is checked by context_paragraphs."""
    return _all_caps(paragraph) and not paragraph.rstrip(_CLOSERS).endswith(".")


def _ends_sentence(paragraph: str) -> bool:
    return paragraph.rstrip(_CLOSERS).endswith((".", "!", "?", "…"))


def coded_units(paragraphs: list[str]) -> list[tuple[int, str]]:
    """The paragraphs that are coded, as (first paragraph number, text), a
    sentence broken across paragraphs joined back (D13)."""
    headings = {i for i, _ in context_paragraphs(paragraphs)}
    units: list[tuple[int, str]] = []
    joinable = False
    for i, para in enumerate(paragraphs):
        if i in headings:
            joinable = False
            continue
        if joinable and para[:1].islower():
            units[-1] = (units[-1][0], f"{units[-1][1]} {para}")
        else:
            units.append((i, para))
        joinable = not _ends_sentence(units[-1][1])
    return units


def coding_paragraphs(parsed: dict) -> list[str]:
    """The cleaned paragraphs without summary bullets, or all of them if
    only bullets remain (D13)."""
    kept = [p for p, bullet in zip(parsed["paragraphs"], parsed["paragraph_is_bullet"])
            if not bullet]
    return kept or list(parsed["paragraphs"])


def _segmenter():
    import pysbd  # only needed here; pinned, since a new version may split differently

    if pysbd.__version__ != PYSBD_VERSION:
        raise RuntimeError(f"pySBD {pysbd.__version__} is installed; the coding text "
                           f"requires {PYSBD_VERSION} (D13)")
    return pysbd.Segmenter(language="en", clean=False)


def split_sentences(paragraphs: list[str]) -> list[Sentence]:
    """The sentences of the coded paragraphs (coded_units); headings are
    skipped, and keep their place in the paragraph numbering."""
    seg = _segmenter()
    out = []
    for i, para in coded_units(paragraphs):
        parts: list[str] = []
        for s in seg.segment(para):
            s = s.strip()
            if not s:
                continue
            if parts and AM_PM_END.search(parts[-1]) and TIME_ZONE.match(s):
                parts[-1] = f"{parts[-1]} {s}"
            else:
                parts.append(s)
        out.extend(Sentence(i, s) for s in parts)
    return out


def context_paragraphs(paragraphs: list[str]) -> list[tuple[int, str]]:
    """The headings of the coding text, with their paragraph numbers; none
    in a text that is mostly in capitals."""
    if mostly_capitals(paragraphs):
        return []
    return [(i, p) for i, p in enumerate(paragraphs) if is_heading(p)]


def view_items(sentences: list[Sentence], headings: list[tuple[int, str]]) -> list[list]:
    """The coding text in reading order: [[paragraph, kind, text], ...], kind
    "sentence" or "heading", each heading in its paragraph's place."""
    items = [(s.paragraph, 1, "sentence", s.text) for s in sentences] \
        + [(i, 0, "heading", t) for i, t in headings]
    return [[p, kind, text] for p, _, kind, text in sorted(items, key=lambda x: (x[0], x[1]))]


def coding_text_sha256(headline: str, items: list[list]) -> str:
    """SHA-256 of the whole view (D13), as compact UTF-8 JSON
    [headline, [[paragraph, kind, text], ...]]. A change to the split, to
    which paragraphs are headings or to the headline changes it."""
    payload = json.dumps([headline, items], ensure_ascii=False, separators=(",", ":"))
    return hashlib.sha256(payload.encode("utf-8")).hexdigest()


def coding_text(html: str) -> tuple[list[Sentence], list[tuple[int, str]]]:
    """The coding text of one raw body: its sentences, and its headings with
    their paragraph numbers."""
    paragraphs = coding_paragraphs(story_text.parse_story(html))
    return split_sentences(paragraphs), context_paragraphs(paragraphs)


def document_record(document_id: str, headline: str, html: str,
                    cleaning_version: str, built_at: str) -> dict:
    """What is stored per document (THESIS_DATA/coding/{document_id}.json):
    the numbered sentences, the headings, the SHA-256 of the whole view and
    the versions that made them."""
    sentences, headings = coding_text(html)
    return {"document_id": document_id, "headline": headline,
            "sentences": [{"n": i, "paragraph": s.paragraph, "text": s.text}
                          for i, s in enumerate(sentences, start=1)],
            # Shown in place as context, like the headline, and not coded.
            "headings": [{"paragraph": i, "text": t} for i, t in headings],
            "sha256": coding_text_sha256(headline, view_items(sentences, headings)),
            "pysbd": PYSBD_VERSION, "cleaning_version": cleaning_version,
            "built_at": built_at}


def view(record: dict) -> str:
    """The view both arms read (D13): the headline as context, then the
    sentences, numbered S1..Sn, a blank line between paragraphs, with each
    heading in its place marked [context] and not numbered. Nothing else:
    no time, meeting, dateline, byline or update note."""
    lines = [f"Document {record['document_id']}", "",
             "Headline (context only; no claim is coded from it):", record["headline"], ""]
    items = [(s["paragraph"], 1, f"S{s['n']}  {s['text']}") for s in record["sentences"]]
    items += [(h["paragraph"], 0, f"[context] {h['text']}") for h in record["headings"]]
    previous = None
    for paragraph, _, line in sorted(items, key=lambda x: (x[0], x[1])):   # stable
        if previous is not None and paragraph != previous:
            lines.append("")
        lines.append(line)
        previous = paragraph
    return "\n".join(lines) + "\n"
