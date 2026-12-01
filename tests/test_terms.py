"""The term for a purchase or a sale of an ETF's shares is trade, from 1 December 2026. The word order stays where it is
part of a dated record: rules/RULES.md, mandate/MANDATE.md, the cycle reports and the monthly notes, which the dashboard
shows as written. It also stays in file names, in the code, and where it means a sequence, as in rank order. The guide
says that a trade is also referred to as an order."""

import html
import re

from portfolio import config

ORDER = re.compile(r"\b[Oo]rders?\b")
# The uses that are not the term: a sequence, a file name, the guide's line on other names, and a dated note's quote.
KEPT = re.compile(r"\b(?:rank|page) order\b|\bin (?:the|its|their)(?: own)? order\b|\bshows the order\b|orders\.csv"
                  r"|\bas an order\b|\ba trade as an order\b|The order was fixed before the funds were compared")
# The records the dashboard shows as written: the rules, the monthly notes and the cycle reports.
RECORDS = re.compile(r'<article class="card wide (?:rules|notebody|report)"[^>]*>.*?</article>', re.S)


def _left(text: str) -> list:
    """The uses of order or orders in a text that are not among the kept ones, each with the words around it."""
    text = KEPT.sub(" ", text)
    return [text[max(0, m.start() - 60):m.end() + 30] for m in ORDER.finditer(text)]


def test_the_readme_and_the_guide_say_trade():
    for name in ("README.md", "guide/source.md", "guide/terms.md"):
        assert _left((config.ROOT / name).read_text(encoding="utf-8")) == [], name


def test_the_dashboard_says_trade_outside_the_records_it_shows_as_written():
    page = (config.ROOT / "index.html").read_text(encoding="utf-8")
    page = RECORDS.sub(" ", re.sub(r"<style.*?</style>", " ", page, flags=re.S))
    assert _left(html.unescape(page)) == []
