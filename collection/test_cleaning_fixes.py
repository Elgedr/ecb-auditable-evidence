"""Tests for the D20 and D13 fixes of 03.11.2026: datelines with more than
one place, angle-bracket codes, LIVE MARKETS boilerplate, "a.m. ET" splits
and capital-letter headings. Run: pytest -q

Every text is invented.
"""

import pytest

from registry import coding_text, story_text
from registry.section11 import CODE_PATTERNS


def paras(html):
    return story_text.parse_story(html)["paragraphs"]


@pytest.mark.parametrize("dateline, city", [
    ("ROANOKE, Va., June 3 (Reuters) - ", "ROANOKE"),
    ("WASHINGTON/JUPITER, Florida, April 5 (Reuters) - ", "WASHINGTON/JUPITER"),
    ("NEW YORK, Oct 3 (Reuters) - ", "NEW YORK"),
    ("SAN FRANCISCO, Calif., Jan. 9 (Reuters) - ", "SAN FRANCISCO"),
    ("June 14 (Reuters) - ", None),
    ("NEW YORK/LONDON Jan 12 (Reuters) - ", "NEW YORK/LONDON"),
    ("LIMASSOL, Cyprus Oct 3 (Reuters) - ", "LIMASSOL"),
])
def test_datelines_with_more_than_one_place_are_removed(dateline, city):
    s = story_text.parse_story(f"<div><p>{dateline}Invented officials met today.</p></div>")
    assert s["paragraphs"] == ["Invented officials met today."]
    assert s["dateline_city"] == city and s["dateline_source"] == "text"


def test_the_dateline_after_the_bullets_is_removed():
    html = ('<div><ul class="tr-summaryinfo"><li class="tr-summaryitem">Invented point one</li>'
            '<li class="tr-summaryitem">Invented point two</li></ul>'
            "<p>ROANOKE, Va., June 3 (Reuters) - Invented officials met today.</p></div>")
    assert paras(html)[-1] == "Invented officials met today."


def test_a_place_name_in_prose_is_not_taken_for_a_dateline():
    text = "Invented officials in Roanoke, Va., said on June 3 that rates hold."
    assert paras(f"<div><p>{text}</p></div>") == [text]


def test_angle_bracket_codes_are_removed_like_square_ones():
    html = ("<div><p>The invented index &lt;.EXMPI&gt; fell, and the euro &lt;EURUSD=&gt; "
            "rose [EXMP.MI] while 3 &lt; 5 stays.</p></div>")
    s = story_text.parse_story(html)
    assert s["paragraphs"] == ["The invented index fell, and the euro rose while 3 < 5 stays."]
    assert s["link_words_dropped"] == 3
    assert CODE_PATTERNS["angle_code"].search("left <.EXMPI> here")


def test_live_markets_boilerplate_is_removed():
    html = "".join(f"<p>{p}</p>" for p in [
        "July 9 - Welcome to the home for real-time coverage of U.S. markets brought to you "
        "by Reuters reporters. You can share your thoughts with us at invented@example.com",
        "INVENTED HEADING ON BONDS",
        "Invented market comment that stays.",
        "(Invented Writer)",
        "*****",
        "FOR TUESDAY'S LIVE MARKETS' POSTS PRIOR TO 0930 EDT/1330 GMT - CLICK HERE:",
        "FOR WEDNESDAY'S EARLIER LIVE MARKETS POSTS:",
        "EARLIER LIVE MARKET POST:",
        "INVENTED EARLIER POST - CLICK HERE",
        "INVENTED POST WITHOUT ITS LINK",
        "CLICK HERE",
        "Invented prose after the block stays.",
    ])
    assert paras(f"<div>{html}</div>") == [
        "INVENTED HEADING ON BONDS", "Invented market comment that stays.",
        "Invented prose after the block stays."]


def test_ordinary_text_keeps_its_brackets_and_click_words():
    kept = ["Invented officials (Invented Central Bank) met.",
            "To read more, readers may click here: invented."]
    assert paras("<div>" + "".join(f"<p>{p}</p>" for p in kept) + "</div>") == kept


def test_a_time_zone_after_am_is_joined_to_its_sentence():
    sents = coding_text.split_sentences([
        "Invented trading opens at 9:30 a.m. ET on Monday. Officials speak at 2 p.m. GMT.",
        "Invented markets closed at 4 p.m. Traders left."])
    assert [s.text for s in sents] == [
        "Invented trading opens at 9:30 a.m. ET on Monday.", "Officials speak at 2 p.m. GMT.",
        "Invented markets closed at 4 p.m.", "Traders left."]


def test_a_capital_letter_paragraph_is_context_not_coded():
    html = ("<div><p>INVENTED HEADING, BANK SAYS</p><p>Invented first sentence of the text. "
            "A second one.</p><p>U.S. 10-YEAR YIELD AT 4.2%</p><p>Invented last words.</p></div>")
    sents, _ = coding_text.coding_text(html)
    assert [(s.paragraph, s.text) for s in sents] == [
        (1, "Invented first sentence of the text."), (1, "A second one."),
        (3, "Invented last words.")]
    record = coding_text.document_record("doc_0000000001", "Invented headline", html, "x", "y")
    assert [h["paragraph"] for h in record["headings"]] == [0, 2]
    assert record["sha256"] == coding_text.coding_text_sha256(
        "Invented headline", coding_text.view_items(sents, [(0, "INVENTED HEADING, BANK SAYS"),
                                                            (2, "U.S. 10-YEAR YIELD AT 4.2%")]))
    view = coding_text.view(record)
    assert view.index("[context] INVENTED HEADING") < view.index("S1  Invented first")
    assert view.index("S2  A second one.") < view.index("[context] U.S. 10-YEAR") < \
        view.index("S3  Invented last")


def test_separator_lines_of_any_punctuation_are_removed():
    html = "".join(f"<p>{p}</p>" for p in ["Invented one.", "-----", "^^^^^^^^&gt;", "* * *",
                                             "Invented two."])
    assert paras(f"<div>{html}</div>") == ["Invented one.", "Invented two."]


def test_the_analyst_disclaimer_is_removed_and_recorded():
    html = ("<div><p>Invented chart reading on the index.</p><p>^^^^^^^^^^^^&gt; (Invented "
            "Writer is a Reuters market analyst. The views expressed are his own)</p></div>")
    s = story_text.parse_story(html)
    assert s["paragraphs"] == ["Invented chart reading on the index."]
    assert s["has_opinion_disclaimer"] is True
    assert story_text.parse_story("<div><p>Invented.</p></div>")["has_opinion_disclaimer"] is False


@pytest.mark.parametrize("opening", [
    "FRANCOFORTE, 5 ottobre (Reuters) - ",
    "Paris, March 3 (Reuters) - ",
    "By Invented Writer FRANKFURT, Dec 5 (Reuters) - ",
    "(Reuters) - ",
])
def test_any_dateline_ending_in_the_reuters_marker_is_removed(opening):
    text = "Invented officials said on Thursday that the invented rate path would hold for now."
    s = story_text.parse_story(f"<div><p>{opening}{text}</p></div>")
    assert s["paragraphs"] == [text] and s["dateline_source"] == "text"


def test_the_marker_far_into_a_paragraph_is_left():
    text = ("Invented officials " * 12) + "quoted a report (Reuters) - which is invented."
    assert paras(f"<div><p>{text}</p></div>") == [" ".join(text.split())]


def test_a_brief_in_capitals_and_a_quoted_statement_are_coded():
    brief = ("<div><p>INVENTED BANK SAYS TOOK PART IN THE STRESS TEST</p>"
             "<p>INVENTED BANK SAYS CAPITAL RATIO FALLS 2 POINTS UNDER ADVERSE SCENARIO</p>"
             "<p>Source text for Eikon.</p></div>")
    assert len(coding_text.coding_text(brief)[0]) == 3                  # mostly capitals: all coded
    quoted = ("<div><p>The invented minister posted on social media:</p>"
              "<p>RATES MUST COME DOWN NOW.</p><p>Invented analysts doubted it would happen "
              "soon, given the invented data of the past months.</p></div>")
    texts = [s.text for s in coding_text.coding_text(quoted)[0]]
    assert "RATES MUST COME DOWN NOW." in texts                          # ends in a full stop
    question = "<div><p>WILL THE INVENTED BANK CUT?</p><p>Invented text follows here now.</p></div>"
    assert [s.text for s in coding_text.coding_text(question)[0]] == ["Invented text follows here now."]


def test_a_sentence_broken_across_paragraphs_is_joined():
    sents = coding_text.split_sentences([
        "Japan's invented currency, meanwhile, has", "weakened", "to a near low. Traders shrugged.",
        "INVENTED HEADING", "lower-case text after a heading is not joined to it.",
        "Invented closing line without a stop", "Another paragraph starting with a capital."])
    assert [(s.paragraph, s.text) for s in sents] == [
        (0, "Japan's invented currency, meanwhile, has weakened to a near low."),
        (0, "Traders shrugged."),
        (4, "lower-case text after a heading is not joined to it."),
        (5, "Invented closing line without a stop"),
        (6, "Another paragraph starting with a capital.")]


def test_the_language_check_lists_an_italian_text_and_not_an_english_one():
    from registry import language
    italian = ("La Banca centrale europea ha deciso di lasciare invariati i tassi di interesse, "
               "e la presidente ha detto che il consiglio non ha fretta di cambiare la politica "
               "monetaria per la zona euro nei prossimi mesi.")
    english = ("The invented central bank left its rates unchanged on Thursday and said it was "
               "in no hurry to change its policy for the euro zone in the coming months.")
    assert language.possible_non_english(italian)[:2] == (True, "it")
    assert language.possible_non_english(english)[0] is False
    assert language.possible_non_english("Too short")[0] is False


# --- fixes of 06.11.2026 (§6 review, second check) ------------------------------------------

@pytest.mark.parametrize("raw, kept", [
    ("Invented Corp (EXMP.MI) rose and Other Inc OTHR.O, too.", "Invented Corp rose and Other Inc , too."),
    ("Invented list [EXMP.MI EXBK.MC] here.", "Invented list here."),
    ("Invented list < EXMP.MI> here.", "Invented list here."),
    ("Invented text, then codes [EXMP.MI (Reporting by Jane Writer)", "Invented text, then codes"),
    ("As reported (https://example.net/3Ab) - officials said.", "As reported - officials said."),
    ("Invented source: [https://example.net/abc] noted.", "Invented source: noted."),
    ("Invented end. (By Jane Writer; Editing by John Editor)", "Invented end."),
    ("Invented end. (( ; +44 (0)20 0000 0000; Reuters Messaging: X @janewriter))", "Invented end."),
    ("Invented table ( Full Story )", "Invented table"),
    ("Invented items (Snapshots of the latest Reuters polls news stories: )", "Invented items"),
    ("Invented data rose. For more click on", "Invented data rose."),
    ("Invented data rose. For the invented release, click on: #section", "Invented data rose."),
])
def test_codes_addresses_credits_contacts_and_pointers_are_removed(raw, kept):
    assert paras(f"<div><p>{raw}</p></div>") == [kept]


def test_codes_and_addresses_count_as_link_words_and_contacts_do_not():
    s = story_text.parse_story("<div><p>Invented Corp (EXMP.MI) rose (https://example.net/3Ab) "
                               "today.</p></div>")
    assert s["link_words_dropped"] == 2
    s = story_text.parse_story("<div><p>Invented end. (By Jane Writer; Editing by John Editor)</p></div>")
    assert s["link_words_dropped"] == 0


@pytest.mark.parametrize("para", [
    "&lt;^^^^^^^^^^^^^^^^^^^^ Invented chart title Another invented chart",
    "EARLIER ON LIVE MARKETS:", "MONDAY'S OTHER LIVE MARKETS POSTS:",
    "For other diaries, please see:", "Top Economic Events", "Emerging Markets Economic Events",
    "Source text for Eikon: ID:] [", "Source text:", "Follow @invented on X",
    "Follow @invented and @other on Twitter",
])
def test_boilerplate_paragraphs_are_dropped(para):
    assert paras(f"<div><p>Invented text stays.</p><p>{para}</p></div>") == ["Invented text stays."]


def test_the_trcs_contact_sentence_goes_and_the_rest_of_its_paragraph_stays():
    html = ("<div><p>We will file a story on the invented event. For technical issues, please contact "
            "Thomson Reuters Customer Support (TRCS) at</p></div>")
    assert paras(html) == ["We will file a story on the invented event."]


def test_a_closing_disclaimer_sets_the_flag_and_is_not_front_matter():
    html = ("<div><p>Invented column text that runs on.</p><p>(The opinions expressed here are those "
            "of the author, a columnist for Reuters.)</p></div>")
    s = story_text.parse_story(html)
    assert s["paragraphs"] == ["Invented column text that runs on."]
    assert s["has_opinion_disclaimer"] is True and s["front_matter_words"] == 0


def test_prose_with_the_same_words_is_kept():
    kept = ["Invented officials said they would follow @invented on X closely for news.",
            "The invented chart ^^^ is not a caption line.",
            "To find out more, readers can click on the invented link and then read the full report.",
            "By contrast (by Bank A, Bank B) the invented rates held."]
    assert paras("<div>" + "".join(f"<p>{k}</p>" for k in kept) + "</div>") == kept


def test_a_story_code_left_as_text_is_removed_and_counted_and_words_like_it_stay():
    s = story_text.parse_story("<div><p>Invented report, see nL2N3AB0CD for more.</p></div>")
    assert s["paragraphs"] == ["Invented report, see for more."] and s["link_words_dropped"] == 1
    kept = "Invented nominal NATO nL2N3AB0CDx path/nL2N3AB0CD stays."
    assert paras(f"<div><p>{kept}</p></div>") == [kept]


# --- fixes of 07.11.2026 (last round) ---------------------------------------------------------

@pytest.mark.parametrize("raw, kept", [
    ("Invented end. (by Jane Writer; editing by John Editor)", "Invented end."),
    ("Invented end. (Jane Writer, Twitter:@janewriter)", "Invented end."),
    ("Invented strikes close For more click on", "Invented strikes close"),
    ("Chart: & To read our latest FX news and analysis services, click on", "Chart: &"),
    ("Invented release ://apps.cp./Apps/invented?RIC=EXMP here.", "Invented release here."),
    ("Invented text ~53e5bdd317.en.html here.", "Invented text here."),
])
def test_last_round_forms_are_removed(raw, kept):
    assert paras(f"<div><p>{raw}</p></div>") == [kept]


def test_diary_titles_go_only_while_they_lead_the_text():
    titles = ["Government Debt Auctions", "Political and General News", "U.S. Federal Reserve",
              "Today in Washington"]
    html = "<div>" + "".join(f"<p>{t}</p>" for t in titles) + "<p>Invented event listing.</p>" \
           "<p>U.S. Federal Reserve</p></div>"
    assert paras(html) == ["Invented event listing.", "U.S. Federal Reserve"]
    assert paras("<div><p>FOR MONDAY'S OTHER LIVE MARKET POSTS:</p><p>Invented post.</p></div>") == ["Invented post."]


def test_a_leading_title_before_a_dashed_rule_goes_and_the_calendar_stays():
    html = ("<div><p>Today in Washington -------- This Diary is filed daily. -------- MONDAY, "
            "OCTOBER 13 Invented event listing.</p></div>")
    assert paras(html) == ["-------- This Diary is filed daily. -------- MONDAY, OCTOBER 13 Invented event listing."]
    later = "<div><p>Invented first line.</p><p>Today in Washington -------- more</p></div>"
    assert paras(later)[1] == "Today in Washington -------- more"


def test_the_poll_link_pointer_paragraph_goes():
    html = ("<div><p>Invented poll story.</p><p>Click the links below to the latest Reuters news "
            "articles and poll data. Other stories will follow later.</p></div>")
    assert paras(html) == ["Invented poll story."]
