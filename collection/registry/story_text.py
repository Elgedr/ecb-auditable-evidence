"""The body-prefix rule: one way to take a lead from any Reuters story.

Two fields are taken from the start of the story's cleaned body text, for
every story, whatever its markup:

* screening_text: the first SCREENING_WORDS (150) words, for D3. Policy
  relevance often arrives in the second or third paragraph; D3's "read the
  remainder when unclear" still applies;
* dedup_prefix: the first DEDUP_WORDS (30) words, for D6 test 3. Short on
  purpose: two versions of one story diverge after the opening. Not stored:
  candidates.lead holds screening_text, and ranking.lead_start() takes its
  first DEDUP_WORDS words, which are this prefix by construction. A stored
  copy could only ever disagree with it.

Lead markers are recorded as metadata only (lead_route), never used for
extraction, so the change of markup in August 2025 cannot change what is
extracted.

Reuters changed its story markup in August 2025 (checks/lead_markers_*.md).
The same content is marked differently in the two eras (checked on 48
stories of 12 types, 2026-10-29), so the cleaning works paragraph by
paragraph and handles both forms of each:

    content            to July 2025                     from August 2025
    dateline           tr-npp-dateline element AND      tr-dateline span
                       repeated as text in the story
    update note,       a paragraph in brackets:         p.tr-advisory
    opinion note       "(Adds quotes ...)"
    byline             a paragraph "By ..."             p.tr-by
    bullets            a paragraph "*", then the text   li.tr-summaryitem
    poll app links     "reuters://realtime/..." text    a.raceLink "Open"
    story links        a bare story code "nX1TEST0001"  a[data-type=storyId] around
                                                        words of the sentence
    RICs, topic codes  "[EXMP.MI]", "[M/DIARY]"         a[data-type=ric|newsExpression]
    contact line       "((name@thomsonreuters.com; ))"  tr-contactinfo

Body text = the text of the story in document order, whitespace collapsed,
leaving out:

* the dateline, in both forms; its city is kept as dateline_city (None when
  the dateline has no place, as in "June 14 (Reuters)");
* images, graphics and captions, related-link boxes, sign-off and contact
  lines, in both forms;
* links judged by their type, not by being links: the words of a story
  link or a web link are KEPT (in the new markup they are words of the
  sentence); a story link whose text is just its story code, RIC and
  topic-code links, poll app links, and mail and messaging links are left
  out. In text form, bare URLs, e-mail addresses, "[EXMP.MI]"-style codes
  and the label "Further company coverage:" are left out too. RICs must
  never reach a screener (§10). link_words_dropped counts all of these
  words;
* column credits written as text, "(by Jane Writer, Twitter: @x. Charts
  by ...)", like "(Reporting by ...)": "(by" and a capitalised name, plus a
  credit marker in the bracket ("Twitter", an @handle, "Charts by",
  "Graphics by" or "Editing by"), so prose in brackets such as "(by Bank A,
  Bank B and Bank C)" or "(by contrast, ...)" is kept;
* lone "*" bullet marks;
* anything inside <head>, <style> or <script>.

Update notes, opinion disclaimers and bylines are left out of the text by
default (strip_front_matter=True) and kept as fields instead: update_note,
has_opinion_disclaimer, byline. Two reasons:

* era: new-era notes and bylines are separate elements in front of the
  lead, old-era ones sit inside it. Kept in the text, they would make the
  two eras' prefixes differ for a reason that is only HTML;
* D6 test 3: versions of one story carry different notes ("Adds quotes",
  "Updates prices"), so with the notes in the first 30 words, genuine
  versions would fail the test and duplicates would stay in the corpus.

Old-era notes and bylines are plain paragraphs, recognised only at the
opening of the story. front_matter_words counts what was taken out;
front_matter_flag marks a story where that was more than
FRONT_MATTER_FLAG_WORDS words, or included a paragraph ending like a
sentence: either is a format not seen before, or a rule matching prose.

Summary bullets are kept (include_summary=True). In a BRIEF the bullets
can be the whole story; stripping them would push it under 100 words (E5),
a false exclusion. Bullets are recognised in both forms, so
has_summary_bullets and summary_word_count mean the same in both eras.
Where bullets come before the first paragraph, both fields start with them.

parse_story() also counts words before and after cleaning (raw_word_count,
body_word_count, kept_share): a story that keeps only a small share of its
words points to over-stripping.

A story whose cleaned text has no words has lead_route "empty", whatever
markers it carries: an E5 candidate if it is not text by nature (a graphic,
an alert), otherwise E7 (D4). A
fetch that failed is a different case (retry, not E7) and is recorded by
the caller, never here.

These choices are DRAFTS until registered in the protocol. Change them here
only, so the agreement check and the import use the same rule.
"""

from __future__ import annotations

import re
from html.parser import HTMLParser

SCREENING_WORDS = 150  # screening_text, for D3
DEDUP_WORDS = 30       # dedup_prefix, for D6 test 3; ranking.LEAD_WORDS is this constant
# The dedup prefix is read from screening_text, so it must fit inside it.
assert DEDUP_WORDS <= SCREENING_WORDS

DATELINE_CLASSES = frozenset({"tr-npp-dateline", "tr-dateline", "tr-dl-sep"})
EXCLUDED_CLASSES = DATELINE_CLASSES | frozenset({
    "tr-image", "tr-image-components", "tr-image-components-rtrs",
    "tr-graphic-static", "tr-resource-ref", "tr-sandwichbox",
    "tr-signoff", "tr-contactinfo",
})
SUMMARY_CLASSES = frozenset({"tr-summaryinfo", "tr-summaryitem"})
FRONT_MATTER_CLASSES = frozenset({"tr-advisory", "tr-by"})
LEAD_MARKERS = ("tr-npp-lead", "tr-story-p1")  # metadata only
# Links are judged by their type (the data-type attribute), not by being a
# link: a link to another Reuters story wraps ordinary words of the sentence
# in the new markup ("from last month's <a>Sample Act</a> rules"), and
# only its bare story code, as in the old markup ("nX1TEST0001"), is noise.
DROP_LINK_TYPES = frozenset({"ric", "newsExpression", "raceLink", "email"})  # codes, contacts
DROP_LINK_HREFS = ("rm:", "mailto:")         # messaging and mail addresses
APP_LINK_CLASSES = frozenset({"raceLink"})
APP_LINK_HREFS = ("reuters:", "cpurl:")      # untyped links: the earlier, address-based rule


def _drop_link(a: dict, classes: frozenset[str], text: str) -> bool:
    """Whether the text of a link is left out of the cleaned text."""
    kind, href = a.get("data-type"), a.get("href") or ""
    if kind in DROP_LINK_TYPES or classes & APP_LINK_CLASSES or href.startswith(DROP_LINK_HREFS):
        return True
    if kind == "storyId":
        # Prose is kept; the text is a code when it is the story's own ID.
        code = text.strip()
        return bool(code) and code in (a.get("data-story-id") or "")
    if kind:   # "url" and any other typed link: keep the words (bare URLs go later)
        return False
    return href.startswith(APP_LINK_HREFS)

_MONTH = (r"(?:Jan(?:uary)?|Feb(?:ruary)?|Mar(?:ch)?|Apr(?:il)?|May|June?|"
          r"July?|Aug(?:ust)?|Sept?(?:ember)?|Oct(?:ober)?|Nov(?:ember)?|"
          r"Dec(?:ember)?)")
# "FRANKFURT, June 9 (Reuters) -" or "June 14 (Reuters) -" at a paragraph start;
# also with places after the city (fixed 03.11.2026, D20): "ROANOKE, Va., June 3
# (Reuters) -", "WASHINGTON/JUPITER, Florida, April 5 (Reuters) -". city is the
# first place.
DATELINE_TEXT = re.compile(
    rf"^(?:(?P<city>[A-Z][A-Z .'/&-]*?)(?:,\s+[A-Z][A-Za-z.'-]*(?:\s[A-Z][A-Za-z.'-]*)*){{0,2}}"
    rf",?\s+)?{_MONTH}\.?\s+\d{{1,2}}\s*"
    r"\((?:Reuters|IFR|Breakingviews)[^)]*\)\s*[-–—]?\s*")
_MONTH_START = re.compile(rf"^{_MONTH}\b", re.IGNORECASE)

# A code in angle brackets, as the old markup writes RICs ("<.STOXX>",
# "<EURUSD=>"): no space inside (added 03.11.2026, D20; §11 checks it).
ANGLE_CODE = r"<[^<>\s]{1,40}>"

# Links and codes written as text: bare URLs (both eras), and the old-era
# forms of what the new markup puts in ric and newsExpression links. Words
# removed here count as link words (link_words_dropped).
_LINK_JUNK = [
    re.compile(r"(?<!\S)(?:https?://|reuters://|cpurl://|www\.)\S*"),   # bare URLs
    re.compile(r"(?<![\w.+-])[\w.+-]+@[\w-]+(?:\.[\w-]+)+"),              # e-mail as text
    re.compile(r"Further company coverage:"),                             # label of RIC links
    re.compile(r"\[[A-Z0-9][A-Z0-9.=^/_&-]*\]"),                          # [EXMP.MI], [M/DIARY]
    re.compile(ANGLE_CODE),                                               # <.EXMPI>, <EXMP.MI>
    # An address filling a whole bracket, "(https://...)" or "[https://...]"
    # (06.11.2026, §6 review); the empty bracket left goes with _EMPTY.
    re.compile(r"(?<=\()(?:https?://|www\.)[^\s()]+(?=\))"),
    re.compile(r"(?<=\[)\s*(?:https?://|www\.)[^\s\[\]]+\s*(?=\])"),
]
# Old-era equivalents of classed elements, as text.
_JUNK = [
    re.compile(r"\(\((?:[^()]|\([^()]*\))*\)\)"),                         # ((contact; +44 (0)20 ...))
    re.compile(r"\((?:[A-Z][\w.-]*\s){0,3}Newsroom\)"),                   # (Gdansk Newsroom)
    re.compile(r"\((?:Reporting|Additional reporting|Writing|Editing|"
               r"Compiled|Graphic)\b[^()]*(?:\([^)]*\)[^()]*)*\)"),       # (Reporting by ...)
    # A column credit, "(by Jane Writer, Twitter: @x. Charts by ...)": "(by" and
    # a capitalised name, AND a credit marker inside the same bracket. A name
    # and a comma alone are not enough: news prose has the same form ("a note
    # (by Bank A, Bank B and Bank C)") and would lose words mid-sentence. A
    # credit without a marker stays in the text; §11 lists it by its @handle.
    re.compile(r"\([Bb]y [A-Z][^()]*?(?:Twitter|@\w|Charts by|Graphics by|[Ee]diting by)[^()]*\)"),
    # A credit without "by": "(Jane Writer, Twitter:@janewriter)" (07.11.2026).
    re.compile(r"\([A-Z][\w'.-]+(?: [A-Z][\w'.-]+){1,3},?\s*(?:Twitter|X)\s*:\s*@\w+\)"),
    re.compile(r"(?<!\S)\*(?!\S)"),                                       # lone bullet mark
]
# Codes left after the credits (06.11.2026, §6 review), counted as link words:
# brackets holding only RIC-like codes, closed or open at the end ("(EXMP.MI)",
# "[EXMP.MI EXBK.MC]", "< EXMP.MI>", "... [EXMP.MI"), then bare RICs with an
# exchange suffix ("Invented Corp EXMP.O rose"). After the credits, because a
# code list cut off at the end can be followed by "(Reporting by ...)".
_RIC = r"[A-Z0-9]{2,10}\.[A-Z]{1,3}"
_EXCHANGES = ("O|OQ|N|A|K|P|L|MI|HK|PA|DE|VI|AS|BR|LS|MC|SW|ST|CO|HE|OL|T|AX|TO|SS|SZ|KS|SA|MX|"
              "IR|I|F|AT|WA|PR|BU|IS|JO|SI|TW|NS|BO|KQ|NZ|TA|DU|AD|QA|CA|S|V|Z|DY")
_LATE_CODES = [
    re.compile(rf"[\[(<]\s*{_RIC}(?:\s*[,;]?\s*{_RIC})*\s*(?:[\])>]|$)"),
    re.compile(rf"(?<![\w.@/:-])[A-Z0-9]{{2,10}}\.(?:{_EXCHANGES})(?![\w]|\.\w)"),
    # A Reuters story code left as plain text, "nL2N3VJ0WI" (06.11.2026).
    re.compile(r"(?<![\w/])n[A-Z][0-9]N[0-9][A-Z0-9]{5}(?!\w)"),
    # Broken address fragments: "://apps.cp./..." and ECB tails "~53e5bdd317.en.html" (07.11.2026).
    re.compile(r"(?<!\S)\S*(?:://apps\.cp\.|~[0-9a-f]{6,}\.en(?:\.html)?)\S*"),
]
_EMPTY = [
    re.compile(r"\[\s*\]"),                                               # square brackets left empty
    re.compile(r"\(\s*\)"),                                               # brackets left empty
]
# Link labels, pointers and contact lines written as text (06.11.2026).
_POINTERS = [
    re.compile(r"\(\s*Full Story\s*\)"),
    re.compile(r"\(Snapshots of the latest Reuters pol\w*[^()]*\)"),
    re.compile(r"For technical issues, please contact Thomson Reuters Customer Support "
               r"\(TRCS\) at\S*\.?"),
    re.compile(r"(?:^|(?<=[.!?:]\s))(?:For|To)\b[^.!?]{0,150}?\b[Cc]lick on\b:?\s*"
               r"(?:#[\w-]+|\[[^\]]*\]?)?\s*\.?\s*$"),
    # The same pointers ending a paragraph after anything (07.11.2026).
    re.compile(r"(?:(?<=\s)|^)(?:[Ff]or more|To read our latest FX news and analysis services,) "
               r"click on\s*$"),
]
# Whole paragraphs of boilerplate (06.11.2026): a chart-caption line opening
# with "<^^^^^^^^^^", LIVE MARKETS headings in other wordings, the diary link
# box, a "Source text" label with its debris, a columnist's "Follow @..." line.
_BOILERPLATE = re.compile(
    r"<\^{10,}.*"
    r"|(?:EARLIER ON|PREVIOUSLY ON|[A-Z]+'S OTHER) LIVE MARKETS(?: POSTS)?:?"
    r"|For other diaries, please see:|(?:Top|Emerging Markets) Economic Events"
    r"|Source text(?: for Eikon)?\s*[:,]?\s*(?:\[?ID:\]?\s*\[?\s*)?"
    r"|Follow @\w+(?:(?:,| and) @\w+)* on (?:X|Twitter)\.?"
    r"|FOR [A-Z]+'S (?:OTHER|OLDER) LIVE MARKETS? POSTS:?"
    r"|Click the links below (?:to|for) the latest Reuters news articles and poll data\. "
    r"Other stories will follow later\.")
# The titles of the DIARY link box, left after its heading (07.11.2026).
_DIARY_TITLE = re.compile(r"Government Debt Auctions|Political and General News|U\.S\. Federal Reserve"
                          r"|Today in Washington")
# The same title opening the first paragraph before a dashed rule, with the
# calendar in the same paragraph: only the title words go.
_DIARY_TITLE_PREFIX = re.compile(r"^(?:Government Debt Auctions|Political and General News"
                                 r"|U\.S\. Federal Reserve|Today in Washington)\s+(?=-{3,})")
# A columnist's disclaimer standing as its own paragraph, wherever it stands:
# removed, and it sets has_opinion_disclaimer; it is not front matter.
_CLOSING_DISCLAIMER = re.compile(r"\(?The opinions expressed (?:here )?are those of [^()]{1,80}?,? "
                                 r"a columnist for Reuters\.?\)?")
# LIVE MARKETS boilerplate (added 03.11.2026, D20). Written as text in the
# body, so matched as text; each rule is specific enough to apply to every story.
_LIVE_WELCOME = re.compile(
    rf"(?:{_MONTH}\.?\s+\d{{1,2}}\s*[-–—]\s*)?Welcome to the home for real-time coverage of"
    r".*?brought to you by Reuters[^.]*\.\s*(?:You can share your thoughts with us at\b\W*)?")
_LIVE_CONTACT = re.compile(r"You can share your thoughts with us at\b\W*")
# A separator line: only punctuation (asterisks, dashes, carets, ...).
_SEPARATOR_LINE = re.compile(r"^[^\w]+$")
# The market analyst's disclaimer of LIVE MARKETS posts. It marks the piece as
# analysis (D5), so it sets has_opinion_disclaimer when it is removed.
_ANALYST_DISCLAIMER = re.compile(
    r"\(?\s*[A-Z][\w'.-]*(?:\s[A-Z][\w'.-]*){0,3} is a Reuters market analyst\b\.?"
    r"(?:\s*The views expressed are (?:his|her|their) own\b\.?)?\s*\)?")
# The dateline marker, which only ever ends a dateline (D20, 03.11.2026).
_DATELINE_END = re.compile(r"\((?:Reuters|IFR|Breakingviews)[^)]*\)\s*[-–—]\s*")
DATELINE_MARKER_WORDS = 20
_CLICK_HERE = re.compile(r"(?:^|\s[-–—]\s|\s)CLICK HERE\W*$")
_EARLIER_POSTS = re.compile(r"^(?:FOR [A-Z]+'S (?:EARLIER )?|EARLIER )LIVE MARKETS?'? POSTS?\b")
_NAME_ONLY = re.compile(r"^\([A-Z][\w'.-]*(?: [A-Z][\w'.-]*){1,3}\)$")


def _all_caps(text: str) -> bool:
    letters = [ch for ch in text if ch.isalpha()]
    return len(letters) >= 2 and not any(ch.islower() for ch in letters)


def _live_markets_drop(texts: list[str]) -> list[bool]:
    """Which paragraphs are LIVE MARKETS boilerplate: separator lines,
    "CLICK HERE" lines, a paragraph that is only a bracketed name, and the
    earlier-posts block (its heading and the all-capital or "CLICK HERE"
    lines after it)."""
    drop, block = [], False
    for t in texts:
        if _EARLIER_POSTS.match(t):
            block = True
            drop.append(True)
            continue
        if block and (_all_caps(t) or _CLICK_HERE.search(t)):
            drop.append(True)
            continue
        block = False
        drop.append(bool(_SEPARATOR_LINE.match(t) or _CLICK_HERE.search(t) or _NAME_ONLY.match(t)))
    return drop


_NOTE = re.compile(r"^\(.*\)$")
_OPINION = re.compile(r"^\(?The opinions expressed here are those of the author")
_BYLINE = re.compile(r"^By [A-Z]")

_SKIP_TAGS = {"head", "style", "script"}
_VOID_TAGS = {"br", "img", "hr", "meta", "link", "input", "wbr", "source"}
_BLOCK_TAGS = {"p", "li", "pre", "h1", "h2", "h3", "h4", "h5", "h6", "td", "th",
               "blockquote", "figcaption", "dd", "dt"}


class _Block:
    __slots__ = ("words", "classes", "marked")

    def __init__(self, classes: frozenset[str], marked: bool):
        self.words: list[str] = []
        self.classes = classes   # classes of the block and everything around it
        self.marked = marked     # inside a lead marker


class _Story(HTMLParser):
    """Collects text per block (paragraph, list item, ...)."""

    def __init__(self):
        super().__init__()
        self.stack: list[tuple[str, frozenset[str], dict, int]] = []  # tag, classes, attrs, id
        self.blocks: dict[int, _Block] = {}
        self.order: list[int] = []
        self.raw = 0                     # every word, before cleaning
        self.link_dropped = 0            # words of links left out
        self.dateline: list[str] = []    # words of a dateline element
        self.marker: str | None = None   # first lead marker met
        self.classes: set[str] = set()   # every class in the story
        self._next = 0

    def handle_starttag(self, tag, attrs):
        a = dict(attrs)
        classes = frozenset((a.get("class") or "").split())
        self.classes |= classes
        if self.marker is None:
            self.marker = next((m for m in LEAD_MARKERS if m in classes), None)
        if tag not in _VOID_TAGS:
            self._next += 1
            self.stack.append((tag, classes, a, self._next))

    def handle_endtag(self, tag):
        # Pop to the matching tag; tolerates unclosed elements.
        for i in range(len(self.stack) - 1, -1, -1):
            if self.stack[i][0] == tag:
                del self.stack[i:]
                break

    def handle_data(self, data):
        words = data.split()
        if not words or any(t in _SKIP_TAGS for t, *_ in self.stack):
            return
        self.raw += len(words)
        path = frozenset().union(*(c for _, c, _, _ in self.stack)) if self.stack else frozenset()
        if path & {"tr-npp-dateline", "tr-dateline"}:
            self.dateline.extend(words)

        # The block owning these words: the innermost paragraph-like element.
        # Its classes are those of the block and its ancestors only, so an
        # inline element (a dateline <span>, a link) never decides the fate
        # of the whole paragraph around it.
        pos = next((k for k in range(len(self.stack) - 1, -1, -1)
                    if self.stack[k][0] in _BLOCK_TAGS), len(self.stack) - 1)
        owner = self.stack[pos][3] if self.stack else 0
        if owner not in self.blocks:
            block_classes = frozenset().union(*(c for _, c, _, _ in self.stack[:pos + 1])) \
                if self.stack else frozenset()
            self.blocks[owner] = _Block(block_classes, bool(block_classes & set(LEAD_MARKERS)))
            self.order.append(owner)

        # Words inside an inline element that is left out: a dateline span,
        # or a link whose type marks it as a code or a contact.
        inline = self.stack[pos + 1:]
        if any(c & EXCLUDED_CLASSES for _, c, _, _ in inline):
            return
        if any(t == "a" and _drop_link(a, c, data) for t, c, a, _ in self.stack):
            self.link_dropped += len(words)
            return
        self.blocks[owner].words.extend(words)


def _city(dateline: str) -> str | None:
    """The place of a dateline, or None if it starts with a date."""
    head, sep, _ = dateline.partition(",")
    head = head.strip()
    if not sep or not head or _MONTH_START.match(head):
        return None
    return head.upper()


FRONT_MATTER_FLAG_WORDS = 25  # observed 3-16 words per story; well above means look


def _front_kind(text: str, classes: frozenset[str] = frozenset()) -> str | None:
    """"byline", "opinion", "note" or None, for a paragraph's cleaned text."""
    if "tr-by" in classes:
        return "byline"
    if _OPINION.match(text):
        return "opinion"
    if "tr-advisory" in classes or _NOTE.match(text):
        return "note"
    if _BYLINE.match(text) and len(text.split()) <= 12:
        return "byline"
    return None


def parse_story(html: str, include_summary: bool = True,
                strip_front_matter: bool = True) -> dict:
    """screening_text, dedup_prefix and metadata of one story.

    lead_route is metadata: "tr-npp-lead" or "tr-story-p1" if marked,
    "unmarked-text" if not marked but with text, "empty" if the cleaned text
    has no words, marker or not (an E5 or E7 candidate). dateline_source is "element", "text" or None.
    summary_before_lead is True when the body starts with bullets and the
    marked lead follows them.
    """
    p = _Story()
    p.feed(html or "")
    p.close()

    # 1. Blocks in order, with old-era "*" bullets recognised.
    blocks: list[dict] = []
    star_next = False
    analyst_disclaimer = False
    link_words = p.link_dropped
    for bid in p.order:
        b = p.blocks[bid]
        text = " ".join(b.words)
        if b.classes & EXCLUDED_CLASSES:
            continue
        summary = bool(b.classes & SUMMARY_CLASSES)
        if text == "*":
            star_next = True
            continue
        if text.startswith("* "):
            summary, text = True, text[2:]
        elif star_next:
            summary = True
        star_next = False
        for pattern in _LINK_JUNK:
            # Counted per match: a removal can leave punctuation behind
            # ("...thomsonreuters.com." keeps its full stop), so comparing
            # word counts before and after would undercount.
            link_words += sum(len(m.group().split()) for m in pattern.finditer(text))
            text = pattern.sub(" ", text)
        for pattern in _JUNK:
            text = pattern.sub(" ", text)
        for pattern in _LATE_CODES:
            link_words += sum(len(m.group().split()) for m in pattern.finditer(text))
            text = pattern.sub(" ", text)
        for pattern in _EMPTY:
            text = pattern.sub(" ", text)
        text = _LIVE_CONTACT.sub(" ", _LIVE_WELCOME.sub(" ", text))
        for pattern in _POINTERS:
            text = pattern.sub(" ", text)
        text, n_disclaimers = _ANALYST_DISCLAIMER.subn(" ", text)
        analyst_disclaimer = analyst_disclaimer or n_disclaimers > 0
        text = " ".join(text.split())
        if text:
            # New-era notes and bylines are marked wherever they stand.
            kind = _front_kind(text, b.classes) if b.classes & FRONT_MATTER_CLASSES else None
            blocks.append({"text": text, "summary": summary, "marked": b.marked,
                           "front": kind})

    # 1b. LIVE MARKETS boilerplate paragraphs.
    blocks = [b for b, drop in zip(blocks, _live_markets_drop([b["text"] for b in blocks]))
              if not drop]
    analyst_disclaimer = analyst_disclaimer or any(
        _CLOSING_DISCLAIMER.fullmatch(b["text"]) for b in blocks)
    blocks = [b for b in blocks if not (_BOILERPLATE.fullmatch(b["text"])
                                        or _CLOSING_DISCLAIMER.fullmatch(b["text"]))]

    # 2. Old-era notes and bylines are plain paragraphs: recognised only at
    #    the opening (before the first paragraph that is neither a bullet nor
    #    front matter), so prose further down is never matched.
    opening = True
    for b in blocks:
        if b["front"] or b["summary"]:
            continue
        kind = _front_kind(b["text"]) if opening else None
        if kind:
            b["front"] = kind
        else:
            opening = False

    # Notes, bylines and opinion disclaimers become fields; with the switch
    # on (the default) they also leave the text.
    front = [b for b in blocks if b["front"]]
    bylines = [re.sub(r"^By\s+", "", b["text"]) for b in front if b["front"] == "byline"]
    notes = [b["text"].strip("() ") for b in front if b["front"] == "note"]
    front_words = sum(len(b["text"].split()) for b in front)
    # A removed paragraph ending like a sentence is prose, not a note or a
    # byline (the opinion disclaimer ends with a full stop by design).
    sentence_like = any(b["text"].rstrip(") ").endswith((".", "!", "?"))
                        for b in front if b["front"] != "opinion")
    if strip_front_matter:
        blocks = [b for b in blocks if not b["front"]]

    # Counted before the switch below, so the metadata records bullets either way.
    summary_words = sum(len(b["text"].split()) for b in blocks if b["summary"])
    if not include_summary:
        blocks = [b for b in blocks if not b["summary"]]

    # 3. The dateline as text, at the start of one of the first paragraphs.
    text_city, text_dateline = None, False
    for b in [b for b in blocks if not b["summary"]][:4]:
        m = DATELINE_TEXT.match(b["text"])
        if m:
            text_city, text_dateline = m.group("city"), True
            b["text"] = b["text"][m.end():].strip()
            break
    else:
        # Any other form: "(Reuters) -" within the first 20 words of the first
        # paragraph after the bullets ends a dateline; everything up to it goes
        # (Italian months, a lower-case city, a byline run into the dateline).
        first = next((b for b in blocks if not b["summary"]), None)
        m = _DATELINE_END.search(first["text"]) if first else None
        if m and len(first["text"][:m.start()].split()) <= DATELINE_MARKER_WORDS:
            text_dateline = True
            first["text"] = first["text"][m.end():].strip()
    blocks = [b for b in blocks if b["text"]]
    # The DIARY link-box titles, while they lead the text (07.11.2026).
    while blocks and _DIARY_TITLE.fullmatch(blocks[0]["text"]):
        blocks.pop(0)
    if blocks:
        blocks[0]["text"] = _DIARY_TITLE_PREFIX.sub("", blocks[0]["text"])

    # 4. Words, with per-word flags.
    body, flags, marked, offset = [], [], [], None
    for b in blocks:
        words = b["text"].split()
        if b["marked"]:
            if offset is None:
                offset = len(body)
            marked.extend(words)
        body.extend(words)
        flags.extend([b["summary"]] * len(words))

    if p.dateline:
        dateline_city, source = _city(" ".join(p.dateline)), "element"
    elif text_dateline:
        dateline_city, source = (text_city.upper() if text_city else None), "text"
    else:
        dateline_city, source = None, None

    # "empty" whenever the cleaned text has no words, even if a marker is
    # present: an old-era lead element can hold only a graphics link (D20).
    route = (p.marker or "unmarked-text") if body else "empty"
    return {
        "screening_text": " ".join(body[:SCREENING_WORDS]),
        "dedup_prefix": " ".join(body[:DEDUP_WORDS]),
        "body_words": body,
        # The same words by paragraph, for reading (the screening sheet's
        # text files); no field is computed from it.
        "paragraphs": [b["text"] for b in blocks],
        # For each paragraph, whether D20 recognised it as a summary bullet;
        # the coding text leaves bullets out (D13, registry/coding_text.py).
        "paragraph_is_bullet": [b["summary"] for b in blocks],
        "marked_words": marked,
        "lead_route": route,
        "lead_offset": offset,
        "summary_before_lead": bool(offset) and all(flags[:offset]),
        "has_summary_bullets": summary_words > 0,
        "summary_word_count": summary_words,
        "byline": " | ".join(bylines) or None,
        "update_note": " | ".join(notes) or None,
        "has_opinion_disclaimer": any(b["front"] == "opinion" for b in front) or analyst_disclaimer,
        "front_matter_words": front_words,
        "front_matter_flag": front_words > FRONT_MATTER_FLAG_WORDS or sentence_like,
        # Words of codes, contacts and URLs left out, in links or as text;
        # compared by era in §11.
        "link_words_dropped": link_words,
        "dateline_city": dateline_city,
        "dateline_source": source,
        "raw_word_count": p.raw,
        "body_word_count": len(body),
        "kept_share": round(len(body) / p.raw, 3) if p.raw else None,
        "classes": p.classes,
    }


def body_prefix(html: str, n: int = SCREENING_WORDS, include_summary: bool = True,
                strip_front_matter: bool = True) -> str:
    """The first n words of the cleaned body (screening_text when n = 150)."""
    return " ".join(parse_story(html, include_summary, strip_front_matter)["body_words"][:n])
