"""Tests for the text-preparation rule (D20), links in particular. Run: pytest -q

The markup follows stored Reuters bodies (2026-10-29/30); every word, name,
address, story code and RIC in these fixtures is invented, so no licensed
text enters the repository.
"""

from registry.story_text import parse_story

OLD_ID = "urn:newsml:newsroom.refinitiv.com:20220609:nX1TEST0001"
REUTERS = "reuters://REALTIME/verb=Open/url=cpurl://apps.cp./Apps/news"


def text(html: str) -> str:
    return " ".join(parse_story(html)["body_words"])


def story_link(story_id: str, words: str) -> str:
    return (f'<a data-type="storyId" data-story-id="{story_id}" '
            f'href="{REUTERS}?story={story_id}" class="tr-pnac">{words}</a>')


# --- new markup: a story link wraps words of the sentence --------------------------

def test_story_link_prose_is_kept():
    html = ('<div><p class="tr-story-p1">The plan got a lift from last month\'s '
            + story_link("nX1TEST0002", "“Sample Act”")
            + ' draft rules, while '
            + story_link("nX1TEST0003", "the ministry is still reviewing")
            + ' the growing use of test tokens.</p></div>')
    t = text(html)
    assert "“Sample Act” draft rules" in t
    assert "while the ministry is still reviewing the growing use" in t
    assert parse_story(html)["link_words_dropped"] == 0


def test_url_link_prose_is_kept_and_bare_urls_go():
    html = ('<div><p>Asked why the <a data-type="url" class="tr-link" '
            'href="https://www.example.com/x">price jump</a> did not last, see '
            '<a data-type="url" class="tr-link" href="https://data.example.org/stats">'
            'https://data.example.org/stats</a> today.</p></div>')
    t = text(html)
    assert "the price jump did not last" in t and "https" not in t
    assert parse_story(html)["link_words_dropped"] == 1


# --- codes and contacts are dropped, in both forms ---------------------------------

def test_ric_link_is_dropped():
    html = (f'<div><p class="tr-story-p1">Example Bank SA <a data-type="ric" data-ric="EXBK.MC" '
            f'href="{REUTERS}">EXBK.MC</a> : COMPLETES SAMPLE REVIEW</p></div>')
    assert text(html) == "Example Bank SA : COMPLETES SAMPLE REVIEW"
    assert parse_story(html)["link_words_dropped"] == 1


def test_old_era_coverage_line_and_bracketed_codes_are_dropped():
    html = ('<div><div class="tr-npp-lead"><p>Sample Spa : SIGNS TEST AGREEMENT</p></div>'
            '<div class="tr-npp-body"><p>Further company coverage: [EXMP.MI]</p>'
            '<p>See the other calendars: Main events [M/DIARY]</p></div></div>')
    t = text(html)
    assert "EXMP.MI" not in t and "Further company coverage" not in t and "[M/DIARY]" not in t
    assert t.endswith("Main events")
    assert parse_story(html)["link_words_dropped"] == 5   # 3 + [EXMP.MI] + [M/DIARY]


def test_new_era_coverage_label_goes_with_its_ric_link():
    html = (f'<div><p>Further company coverage: <a data-type="ric" data-ric="EXCO.MC" '
            f'href="{REUTERS}">EXCO.MC</a></p><p>Body text here.</p></div>')
    assert text(html) == "Body text here."


def test_old_era_bare_story_code_is_dropped():
    html = ('<div><p>Early gains faded ( ' + story_link(OLD_ID, "nX1TEST0001")
            + ' ) Losses followed</p></div>')
    assert text(html) == "Early gains faded Losses followed"
    assert parse_story(html)["link_words_dropped"] == 1


def test_topic_code_mail_and_messaging_links_are_dropped():
    html = ('<div><p>Calendars: <a data-type="newsExpression" data-expression="M/DIARY" '
            f'href="{REUTERS}">M/DIARY</a> contact <a data-type="email" '
            'href="mailto:a.writer@example.com">a.writer@example.com</a> or '
            '<a data-type="url" class="tr-link" href="rm://a.writer.example.com@example.net">'
            'a.writer.example.com@example.net</a> please.</p></div>')
    assert text(html) == "Calendars: contact or please."
    assert parse_story(html)["link_words_dropped"] == 3


def test_email_address_as_text_is_dropped_in_both_eras():
    line = "This page is updated during the day. Send your views to us at desk.team@example.com."
    for html in (f'<div><div class="tr-npp-body"><p>{line}</p></div></div>',   # old markup
                 f'<div><p class="tr-story-p1">{line}</p></div>'):               # new markup
        s = parse_story(html)
        assert "@" not in " ".join(s["body_words"])
        assert " ".join(s["body_words"]).endswith("to us at .")
        assert s["link_words_dropped"] == 1


def test_column_credit_is_dropped_but_prose_in_brackets_is_kept():
    html = ('<div><p>Prices eased. (by Jane Writer, Twitter: @exampleJaneW. '
            'Charts by Sam Maker)</p><p>Yields rose (by contrast, stocks fell) '
            'and will (by 2026) settle.</p></div>')
    t = text(html)
    assert "Jane Writer" not in t and "@exampleJaneW" not in t
    assert "(by contrast, stocks fell)" in t and "(by 2026)" in t


def test_a_name_and_a_comma_without_a_credit_marker_is_prose():
    # Protocol D20: news prose has the same form as a credit.
    html = ('<div><p>Analysts said in a note (by Goldman Sachs, Morgan Stanley and UBS) '
            'that rates would fall.</p></div>')
    assert text(html) == ("Analysts said in a note (by Goldman Sachs, Morgan Stanley "
                          "and UBS) that rates would fall.")


def test_each_credit_marker_identifies_a_credit():
    for credit in ("(by Jane Writer, Twitter: exampleJaneW)",
                   "(by Jane Writer; @exampleJaneW)",
                   "(by Jane Writer. Charts by Sam Maker)",
                   "(by Jane Writer. Graphics by Sam Maker)",
                   "(by Jane Writer. Editing by Sam Maker)"):
        assert text(f"<div><p>Prices eased. {credit}</p></div>") == "Prices eased.", credit
    # A capitalised word alone is not a marker: "Graphics" without "by".
    assert text("<div><p>See the chart (by Reuters Graphics).</p></div>") \
        == "See the chart (by Reuters Graphics)."


# --- lead_route -------------------------------------------------------------------

def test_a_marked_lead_with_no_words_left_is_empty():
    # An old-era lead element holding only a short link: the marker is
    # there, but the cleaned text has no words, so the route is "empty" (D20).
    s = parse_story('<div lang="en"><div class="tr-npp-lead">'
                    '<p>https://example.net/abc123</p></div></div>')
    assert s["body_words"] == [] and s["lead_route"] == "empty"
    for html in ('<div><p class="tr-story-p1"></p></div>', ""):
        assert parse_story(html)["lead_route"] == "empty"


def test_a_marked_lead_with_words_keeps_its_marker():
    s = parse_story('<div><div class="tr-npp-lead"><p>Rates were left unchanged.</p></div></div>')
    assert s["lead_route"] == "tr-npp-lead"
    assert parse_story("<div><p>Rates were left unchanged.</p></div>")["lead_route"] \
        == "unmarked-text"


def test_poll_app_links_are_still_dropped():
    html = ('<div><ul class="tr-summaryinfo"><li class="tr-summaryitem"><a class="raceLink" '
            f'data-type="raceLink" href="{REUTERS}">Open</a> Sample rate forecasts</li></ul>'
            '<p>Body.</p></div>')
    assert text(html) == "Sample rate forecasts Body."


def test_paragraphs_hold_exactly_the_body_words():
    html = ('<div><div class="tr-npp-dateline"><p>FRANKFURT, March 20 (Reuters)</p></div>'
            '<div class="tr-npp-lead"><p>FRANKFURT, March 20 (Reuters) - Invented rates held.</p></div>'
            '<div class="tr-npp-body"><p>A second invented paragraph.</p><p>(Reporting by Jane Writer)</p></div></div>')
    s = parse_story(html)
    assert s["paragraphs"] == ["Invented rates held.", "A second invented paragraph."]
    assert " ".join(s["paragraphs"]).split() == s["body_words"]
