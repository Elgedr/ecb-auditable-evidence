"""Counts behind the text-cleaning fixes of 3 November 2026 (D20 and D13), taken
before the protocol was frozen, so that the protocol can record them.

Over every stored text, with the cleaning code as it was before the fixes, the
script counts leftover datelines, angle-bracket codes, LIVE MARKETS
boilerplate, split time stamps and all-capital paragraphs. Over the 944 texts
of the two pilot meetings, it breaks down the short and lower-case sentences of
the §4 format check.

    python3 checks/d20_fix_counts.py

Counts and document IDs only; no text is written.
"""

from __future__ import annotations

import json
import os
import re
import sys
import time
from collections import Counter
from datetime import datetime, timezone
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent.parent / "collection"))

from registry import coding_text, format_check, story_text  # noqa: E402
from registry.schema import document_id_for  # noqa: E402
from registry.store import Registry  # noqa: E402

DATELINE_LEFT = re.compile(r"\((?:Reuters|IFR|Breakingviews)[^)]*\)\s*[-–—]")
ANGLE = re.compile(r"<[^<>\s]{1,40}>")
WELCOME = re.compile(r"^Welcome to the home for real-time coverage", re.IGNORECASE)
CONTACT = re.compile(r"^You can share your thoughts with us", re.IGNORECASE)
ASTERISKS = re.compile(r"^\*{2,}$")
EARLIER = re.compile(r"\bEARLIER\b.*\bPOSTS?\b:?\s*$")
CLICK = re.compile(r"CLICK HERE\W*$")
NAME_ONLY = re.compile(r"^\([A-Z][\w'.-]*(?: [A-Z][\w'.-]*){1,3}\)$")
TZ = r"(?:ET|EST|EDT|CT|CST|CDT|PT|PST|PDT|GMT|BST|UTC|CET|CEST|EET|EEST|JST|HKT|SGT|AEST|AEDT|IST)"
TIME_ZONE_START = re.compile(rf"^\(?{TZ}\b")
AM_PM_END = re.compile(r"\b[ap]\.m\.$")
TZ_IN_TEXT = re.compile(rf"\b[ap]\.m\.\s+\(?{TZ}\b")


def all_caps(p: str) -> bool:
    letters = [ch for ch in p if ch.isalpha()]
    return len(letters) >= 2 and not any(ch.islower() for ch in letters)


def main() -> None:
    root = Path(os.environ.get("THESIS_DATA", "~/thesis-data")).expanduser()
    reg = Registry.load(root)
    by_story = {c.story_id: c for c in reg.candidates}
    raw = root / "corpus" / "raw"
    files = sorted(p for p in raw.glob("*.html") if p.stat().st_size)
    doc_story = {document_id_for(s): s for s in by_story}
    t0 = time.monotonic()

    n = Counter()
    lm = Counter()
    other = Counter()
    after_header_not_click = 0
    for path in files:
        html = path.read_text(encoding="utf-8")
        parsed = story_text.parse_story(html)
        paras = parsed["paragraphs"]
        coding = coding_text.coding_paragraphs(parsed)
        sid = doc_story.get(path.stem)
        headline = by_story[sid].headline if sid else ""
        live = "LIVE MARKETS" in format_check.prefix_chain(headline)
        n["texts"] += 1
        n["live_markets_texts"] += live
        if any(DATELINE_LEFT.search(p) for p in paras):
            n["dateline_left"] += 1
            n["dateline_left_at_paragraph_start"] += any(
                DATELINE_LEFT.search(p) and DATELINE_LEFT.search(p).start() < 80 for p in paras)
        hits = sum(len(ANGLE.findall(p)) for p in paras)
        n["angle_code_texts"] += hits > 0
        n["angle_codes"] += hits
        target = lm if live else other
        feats = {"welcome": any(WELCOME.search(p) for p in paras),
                 "contact": any(CONTACT.search(p) for p in paras),
                 "asterisk_paragraph": any(ASTERISKS.match(p) for p in paras),
                 "earlier_posts_heading": any(EARLIER.search(p) and all_caps(p) for p in paras),
                 "click_here_paragraph": any(CLICK.search(p) for p in paras),
                 "bracketed_name_paragraph": any(NAME_ONLY.match(p) for p in paras)}
        for k, v in feats.items():
            target[k] += v
        target["click_here_paragraphs"] += sum(bool(CLICK.search(p)) for p in paras)
        for i, p in enumerate(paras):
            if EARLIER.search(p) and all_caps(p):
                after_header_not_click += sum(not CLICK.search(q) for q in paras[i + 1:])
                break
        n["analyst_disclaimer_texts"] += bool(parsed["has_opinion_disclaimer"])
        n["separator_paragraphs_left"] += sum(bool(re.match(r"^[^\w]+$", p)) for p in paras)
        heads = coding_text.context_paragraphs(coding)
        n["headings"] += len(heads)
        n["heading_texts"] += bool(heads)
        n["mostly_capitals_texts"] += coding_text.mostly_capitals(coding)
        units = coding_text.coded_units(coding)
        joined = len(coding) - len(heads) - len(units)
        n["joined_paragraphs"] += joined
        n["joined_texts"] += joined > 0
        caps = [p for p in coding if all_caps(p)]
        n["all_caps_paragraphs"] += len(caps)
        n["all_caps_texts"] += bool(caps)
        n["all_caps_texts_live_markets"] += bool(caps) and live
        # 4: only paragraphs where the pattern can occur are split.
        cand = [p for p in coding if TZ_IN_TEXT.search(p)]
        if cand:
            sents = coding_text.split_sentences(cand)
            pairs = sum(1 for a, b in zip(sents, sents[1:]) if a.paragraph == b.paragraph
                        and AM_PM_END.search(a.text) and TIME_ZONE_START.match(b.text))
            n["am_pm_split_pairs"] += pairs
            n["am_pm_split_texts"] += pairs > 0

    pilot = pilot_breakdown(reg, raw)
    result = {"written_at": datetime.now(timezone.utc).strftime("%Y-%m-%dT%H:%M:%SZ"),
              "story_text_version": story_text_version(), "seconds": round(time.monotonic() - t0),
              "counts": dict(n), "live_markets": dict(lm), "other_texts": dict(other),
              "paragraphs_after_earlier_posts_heading_not_click_here": after_header_not_click,
              "pilot": pilot}
    out = root / "reports" / f"d20_fix_counts_{datetime.now(timezone.utc):%Y%m%dT%H%M%SZ}.json"
    out.parent.mkdir(exist_ok=True)
    out.write_text(json.dumps(result, indent=2) + "\n")
    reg.log_event("d20_fix_counts", {"report": out.name, "texts": n["texts"],
                                     "approved": "user, 03.11.2026, before the v1.0 freeze"})
    print(json.dumps(result, indent=2))


def story_text_version() -> str:
    from registry.store import cleaning_version
    return cleaning_version()


def pilot_breakdown(reg, raw: Path) -> dict:
    """The a_short and b_lower sentences of the §4 check, by pattern."""
    short, lower = Counter(), Counter()
    for c in reg.candidates:
        if c.meeting_id is None or c.meeting_id.isoformat() not in format_check.PILOT_MEETINGS:
            continue
        path = raw / f"{document_id_for(c.story_id)}.html"
        if not path.exists() or not path.stat().st_size:
            continue
        sents, _ = coding_text.coding_text(path.read_text(encoding="utf-8"))
        paras: dict[int, list[str]] = {}
        for s in sents:
            paras.setdefault(s.paragraph, []).append(s.text)
        for i, s in enumerate(sents):
            f = format_check.flags(s.text)
            prev = sents[i - 1].text if i and sents[i - 1].paragraph == s.paragraph else ""
            para = " ".join(paras[s.paragraph])
            if f["a_short"]:
                short[_pattern(s.text, prev, para)] += 1
            if f["b_lower"]:
                lower[_pattern(s.text, prev, para)] += 1
    return {"a_short": dict(short.most_common()), "b_lower": dict(lower.most_common())}


def _pattern(text: str, prev: str, para: str) -> str:
    if AM_PM_END.search(prev) and TIME_ZONE_START.match(text) or AM_PM_END.search(text):
        return "a.m./p.m. split"
    if ASTERISKS.match(text):
        return "asterisks"
    if CLICK.search(text) or text.strip() == "CLICK HERE":
        return "CLICK HERE"
    if NAME_ONLY.match(text):
        return "bracketed name"
    if ANGLE.search(text) or "<" in text or text.startswith(">"):
        return "angle-bracket code"
    if WELCOME.search(text) or CONTACT.search(text):
        return "LIVE MARKETS welcome or contact"
    if all_caps(para):
        return "all-capital paragraph"
    if prev and re.search(r"\b\w{1,4}\.$", prev):
        return "after another abbreviation"
    return "other"


if __name__ == "__main__":
    main()
