"""A trace of the D20 cleaning: every span story_text.py removes, with the
rule that removed it, and where the marked lead ends up. For the §6 review.

It follows parse_story step by step with story_text.py's own patterns and
parser, and changes nothing there (the cleaning version stays frozen).
trace() checks that its cleaned paragraphs equal parse_story's for every text.
"""

from __future__ import annotations

import re
from dataclasses import dataclass, field

from . import story_text as st

LINK_JUNK_NAMES = ["bare address", "e-mail written as text", "label 'Further company coverage:'",
                   "code in square brackets", "code in angle brackets",
                   "address filling round brackets", "address filling square brackets"]
JUNK_NAMES = ["contact in double brackets", "newsroom credit", "reporting or editing credit",
              "column credit", "credit without 'by'", "lone bullet mark"]
LATE_CODE_NAMES = ["RIC codes in brackets", "bare RIC", "story code", "address fragment"]
EMPTY_NAMES = ["square brackets left empty", "brackets left empty"]
POINTER_NAMES = ["link label '( Full Story )'", "poll snapshots pointer", "TRCS contact line",
                 "'click on' pointer", "'click on' pointer ending a paragraph"]
assert (len(LINK_JUNK_NAMES), len(JUNK_NAMES), len(LATE_CODE_NAMES), len(EMPTY_NAMES),
        len(POINTER_NAMES)) == (len(st._LINK_JUNK), len(st._JUNK), len(st._LATE_CODES),
                                len(st._EMPTY), len(st._POINTERS))


@dataclass
class Removal:
    rule: str
    text: str
    block: int          # position of the paragraph in the raw order
    marked: bool        # inside the lead marker


@dataclass
class Trace:
    paragraphs: list[str]
    removals: list[Removal] = field(default_factory=list)
    marker: str | None = None
    marked_blocks: int = 0          # paragraphs carrying the marker
    raw_lead: str = ""              # the raw text inside the marker
    lead_offset: int | None = None


class _TracingStory(st._Story):
    """story_text's parser, recording the words it leaves out inline."""

    def __init__(self):
        super().__init__()
        self.inline_drops: list[tuple[int, str, str]] = []   # owner, rule, text
        self.marked_raw: list[str] = []

    def handle_data(self, data):
        words = data.split()
        if not words or any(t in st._SKIP_TAGS for t, *_ in self.stack):
            return
        path = frozenset().union(*(c for _, c, _, _ in self.stack)) if self.stack else frozenset()
        if path & set(st.LEAD_MARKERS):
            self.marked_raw.extend(words)
        before = {k: len(b.words) for k, b in self.blocks.items()}
        dropped_links = self.link_dropped
        super().handle_data(data)
        pos = next((k for k in range(len(self.stack) - 1, -1, -1)
                    if self.stack[k][0] in st._BLOCK_TAGS), len(self.stack) - 1)
        owner = self.stack[pos][3] if self.stack else 0
        if len(self.blocks[owner].words) == before.get(owner, 0):
            inline = self.stack[pos + 1:]
            hit = next((c for _, c, _, _ in inline if c & st.EXCLUDED_CLASSES), None)
            if hit:
                rule = f"inline element left out ({', '.join(sorted(hit & st.EXCLUDED_CLASSES))})"
            elif self.link_dropped > dropped_links:
                a = next(a for t, c, a, _ in self.stack if t == "a" and st._drop_link(a, c, data))
                rule = f"link left out ({a.get('data-type') or (a.get('href') or '')[:12]})"
            else:
                rule = "left out"
            self.inline_drops.append((owner, rule, " ".join(words)))


def trace(html: str) -> Trace:
    p = _TracingStory()
    p.feed(html or "")
    p.close()
    order = {bid: i for i, bid in enumerate(p.order)}
    out = Trace([], marker=p.marker, raw_lead=" ".join(p.marked_raw))
    out.marked_blocks = sum(p.blocks[b].marked for b in p.order)
    for owner, rule, text in p.inline_drops:
        out.removals.append(Removal(rule, text, order.get(owner, -1), p.blocks[owner].marked))

    def removed(rule, text, b):
        if text.strip():
            out.removals.append(Removal(rule, " ".join(text.split()), b["i"], b["marked"]))

    # 1. Blocks, as parse_story.
    blocks: list[dict] = []
    star_next = False
    for bid in p.order:
        b = p.blocks[bid]
        i, text = order[bid], " ".join(b.words)
        cur = {"i": i, "marked": b.marked}
        if b.classes & st.EXCLUDED_CLASSES:
            removed(f"element left out ({', '.join(sorted(b.classes & st.EXCLUDED_CLASSES))})",
                    text, cur)
            continue
        summary = bool(b.classes & st.SUMMARY_CLASSES)
        if text == "*":
            star_next = True
            removed("old-era bullet mark", text, cur)
            continue
        if text.startswith("* "):
            summary, text = True, text[2:]
        elif star_next:
            summary = True
        star_next = False
        for name, pattern in zip(LINK_JUNK_NAMES, st._LINK_JUNK):
            for m in pattern.finditer(text):
                removed(name, m.group(), cur)
            text = pattern.sub(" ", text)
        for names, patterns in ((JUNK_NAMES, st._JUNK), (LATE_CODE_NAMES, st._LATE_CODES),
                                (EMPTY_NAMES, st._EMPTY)):
            for name, pattern in zip(names, patterns):
                for m in pattern.finditer(text):
                    removed(name, m.group(), cur)
                text = pattern.sub(" ", text)
        for name, pattern in (("LIVE MARKETS welcome line", st._LIVE_WELCOME),
                              ("LIVE MARKETS contact line", st._LIVE_CONTACT),
                              *zip(POINTER_NAMES, st._POINTERS),
                              ("market-analyst disclaimer", st._ANALYST_DISCLAIMER)):
            for m in pattern.finditer(text):
                removed(name, m.group(), cur)
            text = pattern.sub(" ", text)
        text = " ".join(text.split())
        if not text:
            continue
        kind = st._front_kind(text, b.classes) if b.classes & st.FRONT_MATTER_CLASSES else None
        blocks.append({"text": text, "summary": summary, "marked": b.marked, "front": kind, "i": i})

    # 1b. LIVE MARKETS boilerplate paragraphs.
    drops = st._live_markets_drop([b["text"] for b in blocks])
    kept = []
    for b, drop in zip(blocks, drops):
        if drop:
            t = b["text"]
            rule = ("separator line" if st._SEPARATOR_LINE.match(t) else
                    "bracketed name" if st._NAME_ONLY.match(t) else
                    "CLICK HERE line" if st._CLICK_HERE.search(t) else "earlier-posts block")
            removed(f"LIVE MARKETS boilerplate: {rule}", t, b)
        else:
            kept.append(b)
    blocks = []
    for b in kept:
        t = b["text"]
        if st._CLOSING_DISCLAIMER.fullmatch(t):
            removed("closing opinion disclaimer", t, b)
        elif st._BOILERPLATE.fullmatch(t):
            removed("boilerplate: " + ("chart-caption line" if t.startswith("<^") else
                                       "Follow @ line" if t.startswith("Follow @") else
                                       "Source text label" if t.startswith("Source text") else
                                       "diary link box" if "iaries" in t or "Events" in t else
                                       "POLL link pointer" if t.startswith("Click the links") else
                                       "LIVE MARKETS heading"), t, b)
        else:
            blocks.append(b)

    # 2. Old-era front matter at the opening.
    opening = True
    for b in blocks:
        if b["front"] or b["summary"]:
            continue
        kind = st._front_kind(b["text"]) if opening else None
        if kind:
            b["front"] = kind
        else:
            opening = False
    for b in blocks:
        if b["front"]:
            removed(f"front matter ({b['front']})", b["text"], b)
    blocks = [b for b in blocks if not b["front"]]

    # 3. The dateline as text.
    for b in [b for b in blocks if not b["summary"]][:4]:
        m = st.DATELINE_TEXT.match(b["text"])
        if m:
            removed("dateline", m.group(), b)
            b["text"] = b["text"][m.end():].strip()
            break
    else:
        first = next((b for b in blocks if not b["summary"]), None)
        m = st._DATELINE_END.search(first["text"]) if first else None
        if m and len(first["text"][:m.start()].split()) <= st.DATELINE_MARKER_WORDS:
            removed("dateline (text up to '(Reuters) -')", first["text"][:m.end()], first)
            first["text"] = first["text"][m.end():].strip()
    blocks = [b for b in blocks if b["text"]]
    while blocks and st._DIARY_TITLE.fullmatch(blocks[0]["text"]):
        removed("DIARY link-box title", blocks[0]["text"], blocks[0])
        blocks.pop(0)
    if blocks:
        m = st._DIARY_TITLE_PREFIX.match(blocks[0]["text"])
        if m:
            removed("DIARY link-box title", m.group(), blocks[0])
            blocks[0]["text"] = blocks[0]["text"][m.end():]

    # 4. Paragraphs and the lead's place.
    words = 0
    for b in blocks:
        if b["marked"] and out.lead_offset is None:
            out.lead_offset = words
        words += len(b["text"].split())
    out.paragraphs = [b["text"] for b in blocks]

    parsed = st.parse_story(html)
    if out.paragraphs != parsed["paragraphs"] or out.lead_offset != parsed["lead_offset"]:
        raise AssertionError("the trace differs from story_text.parse_story")
    return out


_TOKEN = re.compile(r"[^\W_]+", re.UNICODE)


def lead_words_elsewhere(t: Trace) -> float | None:
    """Share of the raw lead's words (as a multiset, lower case) found in the
    cleaned text; None if the marker holds no words."""
    lead = [w.lower() for w in _TOKEN.findall(t.raw_lead)]
    if not lead:
        return None
    body: dict[str, int] = {}
    for w in _TOKEN.findall(" ".join(t.paragraphs)):
        body[w.lower()] = body.get(w.lower(), 0) + 1
    hit = 0
    for w in lead:
        if body.get(w, 0) > 0:
            body[w] -= 1
            hit += 1
    return hit / len(lead)
