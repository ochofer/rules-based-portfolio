"""Step 4 of the pipeline: the public outputs to the dashboard, index.html at the repository root.

The page is built from the committed files only (outputs/, method/, mandate/ and rules/RULES.md), so
every figure on it can be traced to a file. Each figure is formatted once by formatting.py and passed to
the page as a string; the page's script maps colour roles to the palette (site/palette.json) and draws
each chart with Plotly. A chart that names a colour by anything other than a role stops the build.
"""

from __future__ import annotations

import html
import json
import re
from pathlib import Path

import pandas as pd

from . import comparisons as comparisons_module
from . import config, references, rule_11, trading_days
from . import risk as risk_module
from . import formatting as fmt
from . import guide as guide_module
from . import notes as notes_module
from . import quarterly as quarterly_module

SITE_URL = "https://www.carlohofer.com/"
PROJECTS_URL = SITE_URL + "projects/"
PROJECT_PAGE_URL = PROJECTS_URL + "rules-based-portfolio/"
FAVICON_URL = SITE_URL + "images/favicon.svg"
WRAP_FIRST_ABOVE = 28  # characters: a longer label in a table's first column wraps on a phone
PLOTLY = "https://cdn.plot.ly/plotly-cartesian-2.35.2.min.js"  # the smallest bundle with the heatmap
PLOTLY_INTEGRITY = "sha384-gKF7EaMDoWW1zLWkouldmVWF5jqEKrAswAciW73iNzqlomabVVPO60XkJvL5q/Ie"
VIEWS = [
    ("overview", "Overview"),
    ("performance", "Performance"),
    ("portfolio", "Portfolio"),
    ("risk", "Risk"),
    ("method", "Method"),
]
# The parts of the page in page order, each with its view and the title of its heading. A part's anchor is its
# name, so that a link to #costs or #lookthrough opens the view that holds the part, at the part. A part without a
# title opens its view, or carries its own heading.
PARTS = [
    ("overview", "overview", None),
    ("growth", "performance", None),
    ("comparisons", "performance", "Comparisons"),
    ("contributions", "performance", "Contributions"),
    ("costs", "performance", "Costs"),
    ("rebalancing", "portfolio", "Rebalancing"),
    ("lookthrough", "portfolio", "Look-through"),
    ("factors", "portfolio", "Factor exposures"),
    ("risk", "risk", None),
    ("simulations", "risk", "Simulations"),
    ("method", "method", None),
    ("glossary", "method", "Terms"),
    ("log", "method", "Log"),
]
VIEW_OF = {part: view for part, view, _ in PARTS}
FACTOR_ROLE = {f: f"@factor_{i}" for i, f in enumerate(config.FACTORS, start=1)}
SHORT_FUND = {
    "IE00B44Z5B48": "SPDR MSCI ACWI",
    "IE00B6R52259": "iShares MSCI ACWI",
    "IE00BK5BQT80": "Vanguard FTSE All-World",
    "IE00B3YLTY66": "SPDR MSCI ACWI IMI",
    "IE000716YHJ7": "Invesco FTSE All-World",
    "IE00BH04GL39": "Vanguard EUR Eurozone Govt",
    "LU2089238898": "Amundi Prime Euro Govt",
    "IE00BMYHQM42": "SPDR Bloomberg Euro Govt",
    "LU0290355717": "Xtrackers Eurozone Govt",
    "IE00066KZ5B5": "HSBC Euro Govt",
    "IE0008U15456": "iShares Core EUR Govt",
    "LU0969639474": "UBS Core EUR Gov 1-10",
}
HEX = re.compile(r"#[0-9a-fA-F]{3,8}\b")
YEAR_SYMBOL = {2023: "circle", 2024: "square", 2025: "diamond"}
NUMBER_WORD = {1: "One", 2: "Two", 3: "Three", 4: "Four", 5: "Five", 6: "Six", 7: "Seven", 8: "Eight", 9: "Nine"}


class Page:
    """Collects the charts of each part of the page and their HTML. views() then sets the parts into their views."""

    def __init__(self):
        self.charts = []
        self.sections = {part: [] for part, _, _ in PARTS}
        self.heads = {}  # markup that sits in a part's heading, under its lead

    def add(self, part, html_block, chart=None):
        self.sections[part].append(html_block)
        if chart:
            chart["view"] = part
            self.charts.append(chart)

    def views(self, leads: dict) -> None:
        """Each view's parts in page order, a part with a title under a heading that carries its lead, and every
        chart drawn with the view that holds it."""
        views = {v: [] for v, _ in VIEWS}
        for part, view, title in PARTS:
            if title:
                views[view].append(_group(title, part, leads.get(part, ""), self.heads.get(part, "")))
            elif part in leads:
                views[view].append(f'<p class="wide partlead">{leads[part]}</p>')
            views[view] += self.sections[part]
        for chart in self.charts:
            chart["view"] = VIEW_OF.get(chart["view"], chart["view"])
        self.sections = views


def _read(name: str, folder: Path = None) -> pd.DataFrame:
    path = (folder or config.OUTPUTS_DIR) / name
    return pd.read_csv(path) if path.exists() else pd.DataFrame()


def _esc(text) -> str:
    return html.escape(str(text), quote=True)


ROUNDING = "Due to rounding, the parts may not sum to 100 per cent."


def _table(columns, rows, numeric=(), prose=False, wrap_first=None, rounding=False, wrap_head=False) -> str:
    head = "".join(f'<th class="num">{_esc(c)}</th>' if c in numeric else f"<th>{_esc(c)}</th>" for c in columns)
    body = []
    for r in rows:
        cells = "".join(
            f'<td class="num">{_esc(v)}</td>' if c in numeric else f"<td>{_esc(v)}</td>" for c, v in zip(columns, r)
        )
        body.append(f"<tr>{cells}</tr>")
    # The first column stays in place while the table scrolls sideways. Long labels wrap on a phone, so that
    # the column never covers the columns that scroll behind it.
    longest = max((len(str(r[0])) for r in rows), default=0)
    wrap_first = longest > WRAP_FIRST_ABOVE if wrap_first is None else wrap_first
    classes = (["wrapfirst"] if wrap_first else []) + (["prose"] if prose else []) + (["headwrap"] if wrap_head else [])
    wrap = f' class="{" ".join(classes)}"' if classes else ""
    note = f'<p class="rounding">{ROUNDING}</p>' if rounding else ""
    return (f'<div class="tw"><div class="tablewrap"><table{wrap}><thead><tr>{head}</tr></thead>'
            f'<tbody>{"".join(body)}</tbody></table></div></div>{note}')


def _files(source) -> str:
    """The files of a source line, in the body's type."""
    return ", ".join(_esc(s) for s in ([source] if isinstance(source, str) else source))


def _card(cid, title, asof, source, plot=True, table=None, note=None, wide=False, height=300, empty=None,
          anchor=None, kind=None, extra=None) -> str:  # fmt: skip
    """A card. A chart card is a figure and a card that is a table on its own is a table (kind), each numbered by
    the build in page order. A card of text takes kind="text" and no number. A note may be one paragraph or a tuple of them,
    and extra is markup placed under them."""
    kind = kind or ("figure" if plot else "text")
    target = f' id="{anchor}"' if anchor else ""
    heading = f'<h3 data-exhibit="{cid}" data-kind="{kind}">' if kind in ("figure", "table") else "<h3>"
    parts = [f'<article class="card{" wide" if wide else ""}"{target}>', f"{heading}{_esc(title)}</h3>"]
    if asof:
        parts.append(f'<p class="asof">{_esc(asof)}</p>')
    if empty:
        parts.append(f'<div class="empty">{_esc(empty)}</div>')
    elif plot:
        parts.append(f'<div class="plot" id="{cid}" style="height:{height}px" role="img" aria-label="{_esc(title)}"></div>')
    for paragraph in [note] if isinstance(note, str) else (note or []):
        parts.append(f'<p class="note">{_esc(paragraph)}</p>')
    if extra:
        parts.append(extra)
    if source:
        parts.append(_source_line(cid, source))
    if table:
        parts.append(f'<details class="twin"><summary>Table</summary>{table}</details>')
    parts.append("</article>")
    return "".join(parts)


def _ref(cid: str) -> str:
    """A reference in the text to an exhibit, written as Figure N or Table N, with a link, once the build has
    numbered the page."""
    return f"\u27e6{cid}\u27e7"


EXHIBIT = re.compile(r'<h3 data-exhibit="([^"]+)" data-kind="(figure|table)">')
REFERENCE = re.compile("\u27e6([^\u27e7]+)\u27e7")
NOTE_MARK = re.compile("\u2e28note:([a-z0-9_]+)\u2e29")
NOTE_LIST = "\u2e28notes\u2e29"


def _note(key: str) -> str:
    """A footnote mark for one of CITATIONS, numbered by the build in order of first mention on the page."""
    return f"\u2e28note:{key}\u2e29"


def _note_text(text: str, url: str, title: str = None) -> str:
    """A note of the Notes list. A paper or a dataset with a DOI is followed by the DOI's address. A web page without
    a DOI carries its link on its title, given as title, and its address is not written out."""
    if title is None:
        return f'{_esc(text)} <a href="{_esc(url)}">{_esc(url)}</a>'
    if text.count(title) != 1:
        raise ValueError(f"the note does not name its title once: {title}")
    before, after = text.split(title)
    return f'{_esc(before)}<a href="{_esc(url)}">{_esc(title)}</a>{_esc(after)}'


def _number_notes(sections: dict) -> list:
    """Number the notes in order of first mention across the views, write each mark as a link to its note and the
    Notes list in its place. A mark without a note, or marks on a page without the Notes list, stop the build."""
    order = []
    for v, _ in VIEWS:
        for html in sections[v]:
            for key in NOTE_MARK.findall(html):
                if key not in CITATIONS:
                    raise ValueError(f"the text cites {key}, which has no note")
                if key not in order:
                    order.append(key)
    if order and sum(html.count(NOTE_LIST) for v, _ in VIEWS for html in sections[v]) != 1:
        raise ValueError("the page cites notes and does not carry the Notes list once")
    number = {key: i for i, key in enumerate(order, start=1)}
    seen = set()

    def mark(m):
        n = number[m.group(1)]
        first = n not in seen
        seen.add(n)
        return _fn(n) if first else f'<sup class="fn"><a href="#note-{n}">{n}</a></sup>'

    items = "".join(f'<li id="note-{number[k]}">{_note_text(*CITATIONS[k])}</li>' for k in order)
    for v, _ in VIEWS:
        sections[v] = [NOTE_MARK.sub(mark, html).replace(NOTE_LIST, items) for html in sections[v]]
    return order


def _number(sections: dict) -> dict:
    """Number the figures and the tables in page order across the views, and write every reference in the
    text from the exhibit it points to. A reference to an exhibit that is not on the page stops the build."""
    numbers, counts = {}, {"figure": 0, "table": 0}

    def heading(m):
        cid, kind = m.group(1), m.group(2)
        if cid in numbers:
            raise ValueError(f"exhibit {cid} appears twice on the page")
        counts[kind] += 1
        numbers[cid] = (kind, counts[kind])
        return f'<h3 id="{kind}-{counts[kind]}">{kind.capitalize()} {counts[kind]} | '

    for v, _ in VIEWS:
        sections[v] = [EXHIBIT.sub(heading, html) for html in sections[v]]

    def reference(m):
        if m.group(1) not in numbers:
            raise ValueError(f"the text refers to {m.group(1)}, which is not on the page")
        kind, n = numbers[m.group(1)]
        return f'<a href="#{kind}-{n}">{kind.capitalize()} {n}</a>'

    for v, _ in VIEWS:
        sections[v] = [REFERENCE.sub(reference, html) for html in sections[v]]
    return numbers


def _hover(texts) -> dict:
    return {"customdata": list(texts), "hovertemplate": "%{customdata}<extra></extra>"}


def _hline(y, role="@axis", dash=None, label=None, xref="paper", width=1):
    shape = {"type": "line", "xref": xref, "x0": 0, "x1": 1, "yref": "y", "y0": y, "y1": y,
             "line": {"color": role, "width": width}}  # fmt: skip
    if dash:
        shape["line"]["dash"] = dash
    return shape


def _vline(x, role="@axis"):
    return {"type": "line", "yref": "paper", "y0": 0, "y1": 1, "xref": "x", "x0": x, "x1": x,
            "line": {"color": role, "width": 1}}  # fmt: skip


def _label(x, y, text, xref="x", yref="y", anchor="left", role="@ink2", xshift=6, yshift=0):
    return {"x": x, "y": y, "xref": xref, "yref": yref, "text": _esc(text), "showarrow": False,
            "xanchor": anchor, "xshift": xshift, "yshift": yshift, "font": {"color": role, "size": 12.5}}  # fmt: skip


# The mandate's two limits on a chart of falls: the full label at width, a short one on a phone. A limit is a
# dashed line with its label at the end.
LIMIT_LABELS = ((35, "Risk limit of the mandate, 35%", "Risk limit, 35%"), (40, "Outer bound, 40%", "Outer bound, 40%"))
FALL_AXIS_ROOM = 1.08  # the axis runs a little past its deepest tick, so the tick's label clears the dates


def _limit_lines(deepest: float, x: float = 1, anchor: str = "right", levels=(35, 40)) -> tuple:
    """The limit lines within the range, and their labels at width and on a phone."""
    shapes, wide, narrow = [], [], []
    for level, long_text, short_text in LIMIT_LABELS:
        if level <= deepest and level in levels:
            shapes.append(_hline(level, "@ink2", dash="dash", width=1.5))
            wide.append({**_label(x, level, long_text, xref="paper", anchor=anchor, yshift=2, xshift=0), "yanchor": "bottom"})
            narrow.append({**_label(x, level, short_text, xref="paper", anchor=anchor, yshift=2, xshift=0), "yanchor": "bottom"})
    return shapes, wide, narrow


def _group(title: str, anchor: str, lead: str = "", extra: str = "") -> str:
    """The heading of a part of a view, across its whole width, with an anchor for links and the part's lead, which
    may hold links, and any markup that sits under the lead."""
    line = f'<p class="sub">{lead}</p>' if lead else ""
    return f'<div class="group wide" id="{anchor}"><h2>{_esc(title)}</h2>{line}{extra}</div>'


def _section(title: str, anchor: str, sub: str = "", tone: str = "") -> str:
    """A heading that groups the cards after it within a part, across the whole width of the view, with an anchor
    for links."""
    line = f'<p class="sub">{_esc(sub)}</p>' if sub else ""
    return f'<div class="section wide {tone}" id="{anchor}"><h3>{_esc(title)}</h3>{line}</div>'


def _link(anchor: str, text: str) -> str:
    return f'<a href="#{anchor}">{_esc(text)}</a>'


def _and(items) -> str:
    items = list(items)
    return items[0] if len(items) == 1 else ", ".join(items[:-1]) + " and " + items[-1]


def _month_tick(month) -> str:
    """A month on a category axis, the month over the year: Oct over 2026."""
    return fmt.month_short(month).replace(" ", "<br>")


def _start_label(day, i) -> str:
    """The first row of a daily series is the starting amount at the close before the first order."""
    return f"{fmt.day_short(day)}, start" if i == 0 else fmt.day_short(day)


def _date_axis(dates, most: int = 5) -> dict:
    """A date axis, its ticks as 8 Oct and as Oct 2026 once the dates span most of a year. Over two weeks or less
    Plotly ticks by the hour and repeats each date, so the ticks are then valuation days, at most `most` of them, the
    last day always among them."""
    days = sorted({str(d)[:10] for d in dates})
    long = bool(days) and (pd.Timestamp(days[-1]) - pd.Timestamp(days[0])).days > 300
    axis = {"type": "date", "tickformat": "%b %Y" if long else "%-d %b", "hoverformat": "%-d %B %Y"}
    if days and (pd.Timestamp(days[-1]) - pd.Timestamp(days[0])).days <= 14:
        step = -(-len(days) // most)
        axis.update(tickmode="array", tickvals=days[::-1][::step][::-1])
    return axis


def _date_axes(dates) -> tuple:
    """The date axis for the page at full width and for a narrow screen."""
    return {"xaxis": _date_axis(dates)}, {"xaxis": _date_axis(dates, 3)}


def _colophon(now_row) -> str:
    """The footer's last line. The record is built on the date of its holdings, so the build date comes
    from the committed outputs and a rebuild reproduces the page."""
    built = fmt.day_words(_built(now_row))
    return (f'<p class="colophon">Carlo Hofer &middot; Data: the issuers\' published data &middot; '
            f'<a href="{config.REPOSITORY_URL}">Code on GitHub</a> &middot; Last build: {_esc(built)}</p>')


def _asof(day, extra="") -> str:
    return f"As of {fmt.day_words(day)}" + (f". {extra}" if extra else "")


def _built(now_row) -> pd.Timestamp:
    """The day of the build: the column built, or the date of the holdings where the table has no such column."""
    value = now_row.get("built") if hasattr(now_row, "get") else None
    return pd.Timestamp(now_row["positions_as_of"] if value is None or pd.isna(value) else value)


def _two_dates(now_row) -> str:
    """The date of the record. The prices and the holdings share it, and when they differ both are written."""
    prices, held = pd.Timestamp(now_row["weights_as_of"]), pd.Timestamp(now_row["positions_as_of"])
    if prices == held:
        return f"As of {fmt.day_words(prices)}"
    return f"Prices as of {fmt.day_words(prices)}, holdings as of {fmt.day_words(held)}"


def _stamp(now_row) -> str:
    """The hero's stamp: the date of the figures, both dates when the prices and the holdings differ."""
    dates = _two_dates(now_row)
    return "Figures as of" + dates[len("As of"):] if dates.startswith("As of") else dates


def _later_orders(orders, now_row) -> pd.DataFrame:
    """The orders placed after the last net asset values, which enter the record with the next ones."""
    if now_row is None or not len(orders):
        return orders.iloc[0:0]
    return orders[pd.to_datetime(orders["date"]) > pd.Timestamp(now_row["weights_as_of"])]


def _after_record(orders, now_row, counted=False) -> str:
    """One sentence on the top-ups received and the orders placed after the last net asset values, by day. With
    counted, the sentence says that a count of orders includes them."""
    if now_row is None:
        return ""
    day = pd.Timestamp(now_row["weights_as_of"])
    parts = []
    if not counted:
        raw = now_row.get("contributions_after", "") if hasattr(now_row, "get") else ""
        dates = [d for d in raw.split("|") if d] if isinstance(raw, str) else []
        parts += [f"the top-up of {fmt.day_words(d)}" for d in dates]
    later = _later_orders(orders, now_row)
    sizes = later.groupby("date").size() if len(later) else pd.Series(dtype=int)
    for d, n in sizes.items():
        parts.append(f"the trade of {fmt.day_words(d)}" if n == 1
                     else f"the {NUMBER_WORD.get(n, str(n)).lower()} trades of {fmt.day_words(d)}")  # fmt: skip
    if not parts:
        return ""
    what = parts[0] if len(parts) == 1 else ", ".join(parts[:-1]) + " and " + parts[-1]
    if counted:
        return f"The count includes {what}, placed after the last net asset values, of {fmt.day_words(day)}."
    events = len(parts) - len(sizes) + int(sizes.sum()) if len(sizes) else len(parts)
    verb = "enters" if events == 1 else "enter"
    return (f"{what[0].upper()}{what[1:]} came after the last net asset values, of {fmt.day_words(day)}, and {verb} "
            "the record with the next ones.")


# Overview ------------------------------------------------------------------------------------------


def _split_in_force() -> str:
    """The target weights in force under rule 11, written equity/bonds."""
    return rule_11.split_name(rule_11.current_target()[config.EQUITY])


def _whole(share: float) -> str:
    """A share as a whole number of per cent, 0.7 -> 70."""
    return fmt.count(round(share * 100))


def _span(first, last) -> str:
    """A period in words: 7 October to 6 November 2026, with both years when they differ."""
    a, b = pd.Timestamp(first), pd.Timestamp(last)
    start = f"{a.day} {a.strftime('%B')}" + ("" if a.year == b.year else f" {a.year}")
    return f"{start} to {fmt.day_words(b)}"


def _key_figures(w_now, last, month_orders: int) -> str:
    """The strip of key figures: where the portfolio stands against its rules, each figure over the line that names
    its reference."""
    low, high = rule_11.current_band()
    target = rule_11.current_target()[config.EQUITY]
    figures = [
        ("Equity weight", fmt.pct(w_now["weight_equity"]), f"Target {_whole(target)}%, band {_whole(low)} to {_whole(high)}"),
        ("Drift from target", fmt.points((w_now["weight_equity"] - target) * 100),
         f"Equity weight minus {_whole(target)}%"),
        ("Drawdown now", fmt.pct(-last["drawdown_portfolio"]) if last is not None else "n/a",
         "Below the previous peak" if last is not None else "From the first valuation day"),
        ("Trades this month", f"{month_orders} of {config.ORDERS_PER_MONTH}", "Allowance of rule 6"),
    ]  # fmt: skip
    def value(text: str) -> str:
        # A unit in words, such as points, is set smaller beside its number, so the figure keeps to one line.
        if not text.endswith(" points"):
            return _esc(text)
        return _esc(text[: -len(" points")]) + ' <span class="ch-kpi__unit">points</span>'

    cells = "".join(f'<div class="ch-kpi"><p class="ch-kpi__label">{_esc(n)}</p><div class="ch-kpi__value">{value(v)}</div>'
                    f'<div class="ch-kpi__ref">{_esc(r)}</div></div>' for n, v, r in figures)  # fmt: skip
    return f'<div class="ch-kpis">{cells}</div>'


def _returns(daily: pd.DataFrame, monthly: pd.DataFrame) -> str:
    """The sentence under the key figures: the return since the first purchase, time-weighted and money-weighted.
    Within the first year both are cumulative and no annual figure is shown, and from the first year on both are given
    per year."""
    history = daily.iloc[1:] if len(daily) else daily
    latest = monthly.iloc[-1] if len(monthly) else None
    if not len(history) or latest is None:
        return "The returns start with the first valuation day."
    growth = history["growth_portfolio"].iloc[-1] / 100
    if pd.notna(latest.get("money_weighted_per_year")):
        years = (pd.Timestamp(history["date"].iloc[-1]) - pd.Timestamp(daily["date"].iloc[0])).days / 365.25
        return (f"Since the first purchase: <b>{_esc(fmt.pct(growth ** (1 / years) - 1, True))}</b> a year time-weighted "
                f"and <b>{_esc(fmt.pct(latest['money_weighted_per_year'], True))}</b> a year money-weighted, in euro, after "
                "costs.")  # fmt: skip
    return (f"Since the first purchase: <b>{_esc(fmt.pct(growth - 1, True))}</b> time-weighted and "
            f"<b>{_esc(fmt.pct(latest['money_weighted_since_start'], True))}</b> money-weighted, in euro, after costs, "
            "not annualised. The record is shorter than a year, so no annual figures are shown yet.")  # fmt: skip


TOP_UP_SHARE = 5  # the monthly top-up, per cent of the starting amount (rule 3)


def _key_facts(first_day, costs: pd.DataFrame) -> str:
    """Key facts: the sleeves with the funds' full names, the band, the contributions, the rebalancing, the risk limit,
    the costs, the valuation, the first purchase and the benchmark, the index blend."""
    low, high = rule_11.current_band()
    held = pd.read_csv(config.METHOD_DIR / "selection_tracking_difference.csv")
    held = held[held["held"] == "yes"].drop_duplicates("sleeve").set_index("sleeve")["fund"]
    rows = [
        ("Equity sleeve", f"{held['equity']}, target {_whole(rule_11.current_target()[config.EQUITY])}%"),
        ("Bond sleeve", f"{held['bonds']}, target {_whole(rule_11.current_target()[config.BONDS])}%"),
        ("Band", f"Equity between {_whole(low)}% and {_whole(high)}%"),
        ("Contributions", f"A starting amount, then a fixed monthly top-up of {TOP_UP_SHARE}% of it"),
        ("Rebalancing", "Through the top-ups, and back to target when equity leaves the band on a cycle day"),
        ("Risk limit", f"Worst fall within about one third, tested at {_whole(config.RISK_LIMIT_TEST)}%"),
    ]  # fmt: skip
    if len(costs):
        by = costs.set_index("sleeve")["ongoing_costs"]
        two = lambda v: f"{v * 100:.2f}%"  # noqa: E731
        rows.append(("Ongoing costs", f"{two(by['portfolio'])} a year at the sleeve weights, TER plus transaction costs "
                                      f"(equity {two(by['equity'])}, bonds {two(by['bonds'])})"))  # fmt: skip
    rows += [("Valuation", "Euro, at the issuers' net asset values"),
             ("First purchase", fmt.day_words(first_day) if first_day is not None else "n/a")]  # fmt: skip
    facts = "".join(f'<div class="ch-fact"><dt>{_esc(a)}</dt><dd>{_esc(b)}</dd></div>' for a, b in rows)
    benchmark = _esc("The blend of the two funds' own indices at the target weights, rebalanced at each month end")
    facts += (f'<div class="ch-fact"><dt>Benchmark</dt><dd>{benchmark} '
              f'({_link("method-not-done", "the index blend")})</dd></div>')  # fmt: skip
    return f'<aside class="ch-facts" id="key-facts"><h3>Key facts</h3><dl>{facts}</dl></aside>'


def _allocation(w_now, pending: str) -> tuple:
    """Chart 2: the allocation against the target and the band, a bullet chart: the weight as a bar, the target as a
    tick, the band shaded."""
    low, high = rule_11.current_band()
    band_text = f"Band {_whole(low)} to {_whole(high)}"
    rows = [("Equity", w_now["weight_equity"], rule_11.current_target()[config.EQUITY], "@equity", band_text),
            ("Bonds", w_now["weight_bonds"], rule_11.current_target()[config.BONDS], "@bonds", "No band of its own")]  # fmt: skip
    traces, annotations = [], []
    for name, w, target, role, band in rows:
        hover = f"{name} {fmt.pct(w)}<br>Target {fmt.pct(target)}<br>{band}"
        traces.append({"type": "bar", "orientation": "h", "y": [name], "x": [fmt.rounded(w * 100, 2)], "name": name,
                       "width": 0.45, "marker": {"color": role}, "showlegend": False, **_hover([hover])})  # fmt: skip
        annotations.append({**_label(max(w, target) * 100, name, "", anchor="left", role="@accent", xshift=10),
                            "text": f"<b>{_esc(fmt.pct(w))}</b>"})  # fmt: skip
    traces.append({"type": "scatter", "mode": "markers", "name": "Target weight", "y": [r[0] for r in rows],
                   "x": [r[2] * 100 for r in rows], "showlegend": False,
                   "marker": {"symbol": "line-ns", "size": 34, "color": "@ink", "line": {"color": "@ink", "width": 2}},
                   **_hover([f"{r[0]} target {fmt.pct(r[2])}" for r in rows])})  # fmt: skip
    label = _label((low + high) * 50, -0.42, band_text, anchor="center", xshift=0, yshift=2)
    label["yanchor"] = "bottom"
    layout = {
        "barmode": "overlay", "showlegend": False, "height": 200,
        "xaxis": {"range": [0, 100], "dtick": 25, "showline": False},
        "yaxis": {"type": "category", "range": [1.55, -0.78], "showline": False, "showgrid": False, "ticks": ""},
        "shapes": [{"type": "rect", "xref": "x", "yref": "y", "x0": low * 100, "x1": high * 100, "y0": -0.42, "y1": 0.42,
                    "fillcolor": "@band", "line": {"width": 0}, "layer": "below"}],
        "annotations": annotations + [label], "margin": {"t": 8, "r": 56},
    }  # fmt: skip
    cash = w_now["weight_cash"]
    table = _table(["Sleeve", "Weight", "Target weight", "Band"],
                   [["Equity", fmt.pct(w_now["weight_equity"]), fmt.pct(rule_11.current_target()[config.EQUITY]), band_text],
                    ["Bonds", fmt.pct(w_now["weight_bonds"]), fmt.pct(rule_11.current_target()[config.BONDS]), ""],
                    ["Cash", fmt.pct(cash), "", ""]], numeric=("Weight", "Target weight"), rounding=True)  # fmt: skip
    dates = _two_dates(w_now)
    unit = "Per cent of the portfolio, " + (dates[len("As of "):] if dates.startswith("As of ") else dates[0].lower() + dates[1:])
    note = (f"The vertical marks are the target weights. Cash {fmt.pct(cash)}. The band applies to the equity weight only."
            + (f" {pending}" if pending else ""))  # fmt: skip
    card = _card("c2", "Allocation against the target and the band", unit, "outputs/allocation_now.csv", table=table,
                 note=note, height=200)
    return card, {"id": "c2", "view": "overview", "traces": traces, "layout": layout}


def _drawdown(daily: pd.DataFrame, empty) -> tuple:
    """Chart 4: the drawdown against the mandate's risk limit, as a positive fall below the previous peak on a reversed
    axis that runs to the outer bound or deeper."""
    history = daily.iloc[1:] if len(daily) else daily
    traces, annotations = [], []
    worst = -daily["drawdown_portfolio"].min() if len(daily) else 0.0
    if len(history):
        falls = [fmt.rounded(-v * 100, 1) for v in daily["drawdown_portfolio"]]
        traces.append({"type": "scatter", "mode": "lines", "name": "Portfolio", "x": list(daily["date"]), "y": falls,
                       "fill": "tozeroy", "line": {"color": "@accent", "width": 2}, "fillcolor": "@drawdown_fill",
                       **_hover([f"{fmt.day_words(d)}<br>Portfolio: {fmt.pct(-v)} below the previous peak" for d, v in
                                 zip(daily["date"], daily["drawdown_portfolio"])])})  # fmt: skip
        traces.append({"type": "scatter", "mode": "markers", "x": [daily["date"].iloc[-1]], "y": [falls[-1]],
                       "marker": {"size": 7, "color": "@accent"}, "showlegend": False, "hoverinfo": "skip",
                       "cliponaxis": False})  # fmt: skip
        annotations.append({**_label(daily["date"].iloc[-1], falls[-1], "", anchor="right", role="@accent", xshift=-4,
                                     yshift=-14), "text": f"<b>{_esc(fmt.pct(-daily['drawdown_portfolio'].iloc[-1]))}</b>"})  # fmt: skip
        blend = daily[["date", "drawdown_index_blend"]].dropna()
        if len(blend) >= 2:
            traces.append({"type": "scatter", "mode": "lines+markers", "name": "Index blend", "x": list(blend["date"]),
                           "y": [fmt.rounded(-v * 100, 1) for v in blend["drawdown_index_blend"]],
                           "line": {"color": "@index_blend", "width": 2}, "marker": {"size": 8},
                           **_hover([f"{fmt.day_words(d)}<br>Index blend: {fmt.pct(-v)} below the previous peak" for d, v in
                                     zip(blend["date"], blend["drawdown_index_blend"])])})  # fmt: skip
    deepest = max(config.RISK_LIMIT_OUTER * 100, 10 * -(-worst * 100 // 10))
    shapes, labels, short_labels = _limit_lines(deepest, levels=(35,))
    ticks = list(range(0, int(deepest) + 1, 10))
    wide, narrow = _date_axes(daily["date"])
    if len(daily) > 1:
        ends = [daily["date"].iloc[0], daily["date"].iloc[-1]]
        wide["xaxis"]["range"], narrow["xaxis"]["range"] = ends, ends
    layout = {"showlegend": len(traces) > 2, "height": 210,
              "yaxis": {"range": [deepest + 0.5, -0.5], "tickmode": "array", "tickvals": ticks,
                        "ticktext": [f"{t}%" if t == 0 else str(t) for t in ticks], "showline": False},
              **wide, "shapes": shapes, "annotations": annotations + labels, "margin": {"t": 8}}  # fmt: skip
    rows = [[_start_label(r["date"], i), fmt.pct(-r["drawdown_portfolio"]), fmt.pct(-r["drawdown_index_blend"])]
            for i, (_, r) in enumerate(daily.iterrows())]  # fmt: skip
    table = _table(["Date", "Portfolio", "Index blend"], rows, numeric=("Portfolio", "Index blend"))
    unit = (f"Per cent below the previous peak, daily, {_span(daily['date'].iloc[0], daily['date'].iloc[-1])}"
            if len(daily) else "Per cent below the previous peak, daily")  # fmt: skip
    note = (f"The worst fall to date is {fmt.pct(worst)}. The mandate's risk limit is tested as 35 per cent, and its outer "
            "bound is 40 per cent. Its test used month-end values, which miss falls that reverse within a month, so the worst daily "
            "fall is at least as deep.")  # fmt: skip
    card = _card("c4", "Drawdown against the mandate's risk limit", unit, "outputs/portfolio_daily.csv",
                 table=None if empty else table, height=210, empty=empty, note=note)
    chart = None if empty else {"id": "c4", "view": "overview", "traces": traces, "layout": layout,
                                "layout_narrow": {**narrow, "annotations": annotations + short_labels}}  # fmt: skip
    return card, chart


def overview(page: Page, daily: pd.DataFrame, monthly: pd.DataFrame, now: pd.DataFrame, orders: pd.DataFrame,
             costs: pd.DataFrame = pd.DataFrame()):  # fmt: skip
    """The Overview: the key figures, the returns, the allocation and the drawdown in a pair, and the key facts. The
    growth of 100 opens the Performance view."""
    history = daily.iloc[1:] if len(daily) else daily
    last = history.iloc[-1] if len(history) else None
    w_now = now.iloc[0]
    month_orders = 0
    if len(orders):
        current = _built(w_now).to_period("M")
        month_orders = int((pd.to_datetime(orders["date"]).dt.to_period("M") == current).sum())
    first_order = orders["date"].min() if len(orders) else None
    empty = None if len(history) >= 1 else (f"The series starts with the net asset values of {fmt.day_words(first_order)}, "
                                            "the day of the first purchase, which the issuers publish the next working day.")  # fmt: skip
    pending = _after_record(orders, w_now)
    allocation_card, allocation_chart = _allocation(w_now, pending)
    drawdown_card, drawdown_chart = _drawdown(daily, empty)
    page.charts += [c for c in (allocation_chart, drawdown_chart) if c]
    source = _source_line("key-figures", ("outputs/allocation_now.csv", "outputs/portfolio_daily.csv", "outputs/metrics_monthly.csv"))
    page.add("overview", f'<div class="wide ch-top"><div class="ch-main">{_key_figures(w_now, last, month_orders)}'
             f'<p class="ch-returns">{_returns(daily, monthly)}</p>{source}'
             f'<div class="ch-pair">{allocation_card}{drawdown_card}</div></div>{_key_facts(first_order, costs)}</div>')  # fmt: skip

    # Chart 3: growth of 100.
    series = [("Portfolio", "growth_portfolio", "@accent", 2),
              (COMPARATOR_NAME["reference_a"][0], "growth_reference_a", "@reference_a", 2),
              (COMPARATOR_NAME["reference_b"][0], "growth_reference_b", "@reference_b", 2),
              ("Index blend", "growth_index_blend", "@index_blend", 2)]  # fmt: skip
    traces, annotations, rows = [], [], []
    for name, column, role, width in series:
        data = daily[["date", column]].dropna()
        if len(data) < 2:
            continue
        traces.append({"type": "scatter", "mode": "lines+markers" if len(data) < 3 else "lines", "name": name,
                       "x": list(data["date"]), "y": [fmt.rounded(v, 1) for v in data[column]],
                       "line": {"color": role, "width": width, "dash": "dot" if column == "growth_reference_b" else "solid"},
                       "marker": {"size": 8, "color": role},
                       **_hover([f"{fmt.day_words(d)}<br>{name}: {fmt.index(v)}" for d, v in zip(data["date"], data[column])])})  # fmt: skip
        if column == "growth_portfolio":
            end = data.iloc[-1]
            annotations.append(_label(end["date"], fmt.rounded(end[column], 1), fmt.index(end[column])))
    for i, (_, r) in enumerate(daily.iterrows()):
        rows.append([_start_label(r["date"], i)] + [fmt.index(r[c]) for _, c, _, _ in series])
    wide, narrow = _date_axes(daily["date"])
    layout = {"showlegend": True, "legend": {"y": 1.02}, "yaxis": {"title": {"text": "Growth of 100"}},
              **wide, "annotations": annotations, "hovermode": "closest", "margin": {"r": 48}}  # fmt: skip
    table = _table(["Date", "Portfolio", "Reference A", "Reference B", "Index blend"], rows,
                   numeric=("Portfolio", "Reference A", "Reference B", "Index blend"))  # fmt: skip
    blend_points = daily[["date", "growth_index_blend"]].dropna() if "growth_index_blend" in daily else daily.iloc[0:0]
    blend_text = ("The index blend starts at the first month end" if len(blend_points) != 1 else
                  "The index blend starts at the portfolio's level on the first month end, "
                  f"{fmt.day_words(blend_points['date'].iloc[0])}, and is drawn once a second month's returns are published")
    asof3 = _asof(daily["date"].iloc[-1] if len(daily) else w_now["weights_as_of"],
                  f"100 is the starting amount before the first trade. {blend_text}")  # fmt: skip
    same = (len(daily) > 1 and {"growth_reference_a", "growth_reference_b"} <= set(daily.columns)
            and float((daily["growth_reference_a"] - daily["growth_reference_b"]).abs().max()) < 1e-4)  # fmt: skip
    overlap = ("<p class=\"note\">Reference B&#x27;s dotted line lies on reference A&#x27;s so far: on each cycle day "
               "the top-up alone has brought reference portfolio A back to the target weights, which is where reference portfolio B "
               "goes on every cycle day.</p>") if same else ""  # fmt: skip
    why = overlap + ("<p class=\"note\">Why the portfolio has no optimiser, no single market index as its benchmark, no views "
           "and no signal: "
           f"{_link('method-not-done', 'Method')}.</p>")
    page.add("growth", _card("c3", "Growth of 100: the portfolio, the two reference portfolios and the index blend",
             asof3, "outputs/portfolio_daily.csv", table=None if empty else table, height=340, wide=True, empty=empty,
             extra=why),
             None if empty else {"id": "c3", "traces": traces, "layout": layout,
                                 "layout_narrow": {"annotations": [], "margin": {"r": 12}, **narrow}})  # fmt: skip


# Rebalancing ---------------------------------------------------------------------------------------


def rebalancing(page, daily, orders, band, compliance, monthly, now=None):
    history = daily.iloc[1:]
    empty = None if len(history) else "The equity weight starts on the first valuation day."
    low, high = rule_11.current_band()
    traces = []
    # The days on which the portfolio held only cash, between the sales and the purchases of a change of account:
    # the line breaks over them, and a shaded interval runs from the first of them to the first day invested again.
    in_cash = set(history.loc[history["weight_cash"] >= 0.999, "date"]) if len(history) else set()
    cash_spans = []
    dates = list(history["date"])
    for i, d in enumerate(dates):
        if d in in_cash and (i == 0 or dates[i - 1] not in in_cash):
            j = i
            while j + 1 < len(dates) and dates[j + 1] in in_cash:
                j += 1
            cash_spans.append((d, dates[min(j + 1, len(dates) - 1)]))
    if len(history):
        traces.append({"type": "scatter", "mode": "lines", "name": "Equity weight", "x": list(history["date"]),
                       "y": [None if d in in_cash else fmt.rounded(v * 100, 1)
                             for d, v in zip(history["date"], history["weight_equity"])],
                       "line": {"color": "@equity", "width": 2},
                       **_hover([f"{fmt.day_words(d)}<br>Equity weight {fmt.pct(v)}" for d, v in
                                 zip(history["date"], history["weight_equity"])])})  # fmt: skip
        weight_on = dict(zip(history["date"], history["weight_equity"]))
        # The equity marker is the larger, so that a day with both purchases shows both.
        for sleeve, role, label, size in (("equity", "@equity", "Purchase of the equity ETF", 14),
                                          ("bonds", "@bonds", "Purchase of the bond ETF", 8)):  # fmt: skip
            sel = orders[(orders["sleeve"] == sleeve) & (orders["side"] == "buy")] if len(orders) else orders
            pts = [(d, weight_on[d]) for d in sel["date"] if d in weight_on] if len(sel) else []
            if pts:
                traces.append({"type": "scatter", "mode": "markers", "name": label, "x": [p[0] for p in pts],
                               "y": [fmt.rounded(p[1] * 100, 1) for p in pts],
                               "marker": {"size": size, "color": role, "line": {"color": "@surface", "width": 2}},
                               **_hover([f"{fmt.day_words(d)}<br>{label}" for d, _ in pts])})  # fmt: skip
        # A sale is drawn at the equity weight at the close of its day, or, when the portfolio then held only cash,
        # at the weight of the last day before it.
        before = {d: weight_on[prev] for prev, d in zip(dates, dates[1:])}
        for sleeve, role, label, size, edge in (("equity", "@equity", "Sale of the equity ETF", 17, 2),
                                                ("bonds", "@bonds", "Sale of the bond ETF", 7, 1)):  # fmt: skip
            sel = orders[(orders["sleeve"] == sleeve) & (orders["side"] == "sell")] if len(orders) else orders
            pts = [(d, before.get(d) if d in in_cash else weight_on[d]) for d in sel["date"] if d in weight_on] if len(sel) else []
            pts = [p for p in pts if p[1] is not None]
            if pts:
                traces.append({"type": "scatter", "mode": "markers", "name": label, "x": [p[0] for p in pts],
                               "y": [fmt.rounded(p[1] * 100, 1) for p in pts],
                               "marker": {"size": size, "symbol": "triangle-down", "color": role,
                                          "line": {"color": "@surface", "width": edge}},
                               **_hover([f"{fmt.day_words(d)}<br>{label}" for d, _ in pts])})  # fmt: skip
        annotations = []
        if len(band):
            pts = [(d, weight_on.get(d)) for d in band["date"] if d in weight_on]
            traces.append({"type": "scatter", "mode": "markers", "name": "Band trade",
                           "x": [p[0] for p in pts], "y": [fmt.rounded(p[1] * 100, 1) for p in pts],
                           "marker": {"size": 11, "symbol": "diamond", "color": "@status_breach"},
                           **_hover([f"{fmt.day_words(d)}<br>Band trade, rule 5" for d, _ in pts])})  # fmt: skip
            annotations += [_label(p[0], fmt.rounded(p[1] * 100, 1), "Band trade") for p in pts]
        missed = compliance[compliance["issue"] == "called for by the rules and not placed"] if len(compliance) else compliance
        if len(missed):
            pts = [(d, weight_on.get(d)) for d in missed["date"] if d in weight_on]
            traces.append({"type": "scatter", "mode": "markers", "name": "Trade not placed",
                           "x": [p[0] for p in pts], "y": [fmt.rounded(p[1] * 100, 1) for p in pts],
                           "marker": {"size": 11, "symbol": "circle-open", "color": "@status_missed",
                                      "line": {"width": 2}},
                           **_hover([f"{fmt.day_words(d)}<br>Trade called for by the rules and not placed" for d, _ in pts])})  # fmt: skip
            # The label stands under the ring, so that a trade on the next day keeps its marker clear.
            annotations += [_label(p[0], fmt.rounded(p[1] * 100, 1), "Not placed", anchor="center", xshift=0, yshift=-17)
                            for p in pts]
        for x0, x1 in cash_spans:
            middle = pd.Timestamp(x0) + (pd.Timestamp(x1) - pd.Timestamp(x0)) / 2
            annotations.append(_label(f"{middle:%Y-%m-%d}", 78, "In cash, change of account", anchor="center", xshift=0))
    wide, narrow = _date_axes(history["date"])
    layout = {"showlegend": True, "yaxis": {"title": {"text": "Equity weight, per cent"}, "range": [60, 80], "dtick": 5},
              **wide,
              "shapes": [{"type": "rect", "xref": "paper", "yref": "y", "x0": 0, "x1": 1, "y0": low * 100,
                          "y1": high * 100, "fillcolor": "@band", "line": {"width": 0}, "layer": "below"},
                         _hline(70, "@ink")]
                        + [{"type": "rect", "xref": "x", "yref": "paper", "x0": x0, "x1": x1, "y0": 0, "y1": 1,
                            "fillcolor": "@cash", "opacity": 0.18, "line": {"width": 0}, "layer": "below"}
                           for x0, x1 in cash_spans]}  # fmt: skip
    if len(history):
        layout["annotations"] = annotations
    rows = [[fmt.day_short(r["date"]), fmt.pct(r["weight_equity"]), fmt.pct(r["weight_bonds"]), fmt.pct(r["weight_cash"])]
            for _, r in history.iterrows()]  # fmt: skip
    table = _table(["Date", "Equity", "Bonds", "Cash"], rows, numeric=("Equity", "Bonds", "Cash"), rounding=True)
    first_cycle = "No cycle day yet: the line covers the days since the first purchase" if not len(band) and (
        not len(orders) or (orders["rule"].isin(["4", "5", "4+5"])).sum() == 0) else ""  # fmt: skip
    page.add("rebalancing", _card("c5", "Equity weight in its band, with every trade",
             _asof(daily["date"].iloc[-1], first_cycle), ["outputs/portfolio_daily.csv", "outputs/orders.csv",
             "outputs/band_events.csv", "outputs/compliance.csv"], table=table, note=_after_record(orders, now) or None,
             height=320, wide=True, empty=empty),
             None if empty else {"id": "c5", "traces": traces, "layout": layout, "layout_narrow": narrow})  # fmt: skip

    # Chart 6: orders against the allowance.
    if len(orders):
        months = pd.to_datetime(orders["date"]).dt.strftime("%Y-%m")
        counts = months.value_counts().sort_index()
        counts.index = [_month_tick(m) for m in counts.index]
    else:
        counts = pd.Series(dtype=int)
    traces = [{"type": "bar", "x": list(counts.index), "y": [int(v) for v in counts.values], "name": "Trades",
               "width": 0.45, "marker": {"color": "@accent"},
               **_hover([f"{fmt.month_words(m.replace('<br>', ' '))}: {v} of {config.ORDERS_PER_MONTH}" for m, v in counts.items()])}]
    shown = max(len(counts), 6)
    layout = {"yaxis": {"title": {"text": "Trades in the month"}, "range": [0, 6], "dtick": 1},
              "xaxis": {"type": "category", "title": {"text": "Month"}, "range": [-0.5, shown - 0.5]},
              "shapes": [_hline(config.ORDERS_PER_MONTH, "@ink")],
              "annotations": [_label(1, config.ORDERS_PER_MONTH, "Allowance, 5", xref="paper", anchor="right",
                                     xshift=0, yshift=8)]}  # fmt: skip
    rows = [[fmt.day_short(r["date"]), r["sleeve"], r["side"], r["rule"], r["inside_rule_7_window"], r["bid_and_ask_recorded"]]
            for _, r in orders.iterrows()] if len(orders) else []  # fmt: skip
    table = _table(["Date", "Sleeve", "Side", "Rule", "Inside 15:45 to 17:00", "Bid and ask recorded"], rows)
    note = _departures(compliance, orders)
    page.add("rebalancing", _card("c6", "Trades per month against the allowance of five",
             _asof(daily["date"].iloc[-1], _after_record(orders, now, counted=True).rstrip(".")), "outputs/orders.csv",
             table=table, note=note, height=260),
             {"id": "c6", "traces": traces, "layout": layout})  # fmt: skip


def _orders_named(group: pd.DataFrame, orders: pd.DataFrame) -> str:
    """'The equity and bond orders of 8 October 2026, the first purchases,' for the departures of one day."""
    day = group["date"].iloc[0]
    sleeves = sorted(set(group["sleeve"]), key=lambda x: config.SLEEVES.index(x))
    words = {"equity": "equity", "bonds": "bond"}
    what = " and ".join(words[x] for x in sleeves) + (" trades" if len(sleeves) > 1 else " trade")
    on_day = orders[orders["date"] == day] if len(orders) else orders
    first = len(on_day) and (on_day["rule"] == "start").all()
    return f"The {what} of {fmt.day_words(day)}" + (", the first purchases," if first else "")


def _departures(compliance: pd.DataFrame, orders: pd.DataFrame) -> str:
    """One plain sentence per kind of departure from the rules, with the orders it concerns."""
    from .metrics import LATE_CASH, MOVE_PURCHASE, MOVE_PURCHASE_WITH_CASH, MOVE_SALE, QUOTE_AFTER

    if not len(compliance):
        return "The departures register has no entry so far."
    start, end = (t.strftime("%H:%M") for t in config.ORDER_WINDOW)
    # {who} names the trades of each day, {verb} is was or were, {etfs} is both ETFs or the one ETF traded.
    again = "{who} bought {etfs} again on the new account with the proceeds of the sale."
    rule = {"outside the rule 7 window": (f"Rule 7 allows trades between {start} and {end} Amsterdam time.",
                                          "{who} {verb} placed outside that window."),
            "on a day Xetra is closed": ("Rule 7 allows trades only on trading days.",
                                         "{who} {verb} placed on a day Xetra was closed."),
            "called for by the rules and not placed": ("", "{who} {verb} called for by the rules and not placed."),
            MOVE_SALE: ("", "{who} sold {etfs} to move the portfolio to a new account."),
            MOVE_PURCHASE: ("", again),
            MOVE_PURCHASE_WITH_CASH: ("", again),
            LATE_CASH: ("", "{who} {verb} used to invest cash left by an earlier cycle day."),
            QUOTE_AFTER: ("Rule 7 asks for the bid and ask quoted when a trade is placed.",
                          "{who} {verb} placed with its bid and ask saved after it executed.")}  # fmt: skip
    sentences = []
    for issue, group in compliance.groupby("issue", sort=False):
        lead, body = rule.get(issue, ("", "{who} {verb} " + issue + "."))
        named = [_orders_named(g, orders) for _, g in group.groupby("date")]
        sleeves = set(group["sleeve"])
        etfs = "both ETFs" if len(sleeves) > 1 else ("the equity ETF" if config.EQUITY in sleeves else "the bond ETF")
        sentences += [lead] if lead else []
        sentences.append(body.format(who=" ".join(named), verb="were" if len(group) > 1 else "was", etfs=etfs))
    sentences.append("The record keeps every trade as it was placed.")
    return " ".join(sentences)


# Costs ---------------------------------------------------------------------------------------------


def costs(page, monthly, implementation, daily, moves=None):
    traces = []
    # The navy ramp runs from the lightest step to the darkest, so that the part that usually carries the cost,
    # the price paid against net asset value, is the darkest.
    parts = [("Commissions", "commissions_bps", "@cost_4"), ("Half-spread at execution", "half_spread_bps", "@cost_3"),
             ("Currency conversion", "currency_conversion_bps", "@cost_2"),
             ("Price paid against net asset value", "execution_against_nav_bps", "@cost_1")]  # fmt: skip
    if len(monthly):
        for name, column, role in parts:
            traces.append({"type": "bar", "name": name, "x": [_month_tick(m) for m in monthly["month"]], "width": 0.45,
                           "y": [fmt.rounded(v, 0) for v in monthly[column]],
                           "marker": {"color": role, "line": {"color": "@surface", "width": 2}},
                           **_hover([f"{fmt.month_words(m)}<br>{name}: {fmt.bps(v, signed=False)}<br>Implementation cost of the month: "
                                     f"{fmt.bps(t, signed=False)}" for m, v, t in
                                     zip(monthly["month"], monthly[column], monthly["implementation_cost_month_bps"])])})  # fmt: skip
    layout = {"barmode": "relative", "showlegend": True, "bargap": 0.45, "legend": {"traceorder": "normal"},
              "yaxis": {"title": {"text": "Basis points of the portfolio's value"}},
              "xaxis": {"type": "category", "title": {"text": "Month"},
                        "range": [-0.5, max(len(monthly), 6) - 0.5]}, "shapes": [_hline(0, "@ink")]}  # fmt: skip
    rows = [[fmt.month_short(r["month"]), fmt.bps(r["commissions_bps"], False), fmt.bps(r["half_spread_bps"], False),
             fmt.count(r["orders_without_bid_and_ask"]), fmt.bps(r["currency_conversion_bps"], False),
             fmt.bps(r["execution_against_nav_bps"], False), fmt.bps(r["implementation_cost_month_bps"], False)]
            for _, r in monthly.iterrows()] if len(monthly) else []  # fmt: skip
    numeric = ("Commissions", "Half-spread", "Trades without bid and ask", "Conversion", "Price against net asset value",
               "Month's implementation cost")
    table = _table(["Month"] + list(numeric), rows, numeric=numeric)
    missing = int(monthly["orders_without_bid_and_ask"].sum()) if len(monthly) else 0
    note = ("Basis points of the portfolio's value on the day of each trade. Price paid against net asset value is "
            "the gap between each trade's price and the ETF's net asset value of that day, beyond the half-spread. It "
            "is computed as the month's implementation cost minus commissions, half-spread and currency conversion, "
            f"so the four sources of a month add up to that month's implementation cost in {_ref('c8')}.")  # fmt: skip
    if missing:
        which = f"the {NUMBER_WORD[missing].lower()} trades" if missing > 1 else "the one trade"
        note += (f" For {which} without a recorded bid and ask, the half-spread is not measured and is part of the "
                 "price paid against net asset value.")  # fmt: skip
    empty = None if len(monthly) else "Costs start with the first valuation day."
    page.add("costs", _card("c7", "Cost per month by source", _asof(daily["date"].iloc[-1]),
             "outputs/costs_monthly.csv", table=table, note=note, height=280, empty=empty),
             None if empty else {"id": "c7", "traces": traces, "layout": layout,
                                 "layout_narrow": {"yaxis": {"title": {"text": "Basis points"}}}})  # fmt: skip

    data = implementation.dropna(subset=["implementation_cost_bps"]) if len(implementation) else implementation
    empty = None if len(data) > 1 else "The comparison starts on the first valuation day."
    traces, layout, narrow = [], {}, {}
    if not empty:
        traces = [{"type": "scatter", "mode": "lines+markers" if len(data) < 3 else "lines",
                   "name": "Reference portfolio A against the portfolio", "x": list(data["date"]),
                   "y": [fmt.rounded(v, 0) for v in data["implementation_cost_bps"]],
                   "line": {"color": "@accent", "width": 2}, "marker": {"size": 8, "color": "@accent"},
                   **_hover([f"{fmt.day_words(d)}<br>{fmt.bps(v)}" for d, v in zip(data["date"], data["implementation_cost_bps"])])}]
        end = data.iloc[-1]
        wide, narrow = _date_axes(data["date"])
        layout = {"yaxis": {"title": {"text": "Basis points, cumulative"}}, **wide, "shapes": [_hline(0, "@ink")],
                  "annotations": [_label(end["date"], fmt.rounded(end["implementation_cost_bps"], 0),
                                         fmt.bps(end["implementation_cost_bps"]))], "margin": {"r": 56}}  # fmt: skip
    rows = [[_start_label(r["date"], i), fmt.bps(r["implementation_cost_bps"])]
            for i, (_, r) in enumerate(data.iterrows())]  # fmt: skip
    table = _table(["Date", "Implementation cost"], rows, numeric=("Implementation cost",))
    page.add("costs", _card("c8", "Implementation cost, cumulative: reference portfolio A against the portfolio",
             _asof(daily["date"].iloc[-1], "Positive when the portfolio's value is below reference portfolio A's and negative "
                                          "when it is above"),
             "outputs/implementation_cost.csv", table=None if empty else table, height=280, empty=empty,
             note="Reference portfolio A applies the same rules at net asset value and without costs, so the gap "
                  "between reference portfolio A and the portfolio is the cumulative cost of running the portfolio. "
                  f"A cost of 10 basis points in one month of {_ref('c7')} moves this line up by 10 basis points in that "
                  "month." + _move_note(moves)),
             None if empty else {"id": "c8", "traces": traces, "layout": layout,
                                 "layout_narrow": {**narrow, "yaxis": {"title": {"text": "Basis points"}}}})  # fmt: skip


# Comparisons ---------------------------------------------------------------------------------------

# The name of each row of the comparisons in a table, and in a chart where room is short.
COMPARATOR_NAME = {
    "portfolio": ("The portfolio", "The portfolio"),
    "benchmark": ("The benchmark, the index blend", "Benchmark"),
    "reference_a": ("Reference A, the same rules without costs", "Reference A"),
    "reference_b": ("Reference B, back to the target weights every cycle day", "Reference B"),
    "split_100_0": ("100/0, the same rules", "100/0"),
    "split_90_10": ("90/10, the same rules", "90/10"),
    "split_80_20": ("80/20, the same rules", "80/20"),
    "split_60_40": ("60/40, the same rules", "60/40"),
    "split_70_30": ("70/30 fixed, the same rules", "70/30 fixed"),
    "first_ranked": ("The same rules with the first-ranked funds", "First-ranked funds"),
    "sp500": ("The S&P 500 fund", "S&P 500"),
    "msci_world": ("The MSCI World fund", "MSCI World"),
    "lifestrategy_60": ("LifeStrategy 60% Equity", "LifeStrategy 60"),
    "lifestrategy_80": ("LifeStrategy 80% Equity", "LifeStrategy 80"),
    "nasdaq100": ("The Nasdaq-100 fund", "Nasdaq-100"),
    "mag7": ("The Mag7 fund", "Mag7"),
    "market_portfolio": ("The global market portfolio", "The global market portfolio"),
    "savings": ("Savings at the euro short-term rate", "Savings"),
    "bank_offensief": ("Rabobank's managed profile Offensief", "Rabobank Offensief"),
}
COMPARATOR_ROLE = {"benchmark": "@index_blend", "reference_a": "@reference_a", "reference_b": "@reference_b",
                   "split_100_0": "@comparator_1", "split_90_10": "@comparator_2", "split_80_20": "@comparator_3",
                   "split_60_40": "@comparator_4", "split_70_30": "@cash", "first_ranked": "@comparator_7", "sp500": "@sp500_alternative",
                   "msci_world": "@comparator_5", "lifestrategy_60": "@comparator_3", "lifestrategy_80": "@comparator_4",
                   "nasdaq100": "@comparator_2", "mag7": "@comparator_6", "market_portfolio": "@comparator_7",
                   "savings": "@savings"}  # fmt: skip
EFFECT_NAME = {"implementation": "Implementation effect", "drift": "Drift effect", "split": "Split effect",
               "dollar": "Dollar effect", "cash": "Cash effect", "regions": "Regions", "within_regions": "Within each region",
               "equity_classes": "Equity classes", "bond_classes": "Bond classes",
               "rate_against_yield": "The rate against the bonds' yield", "change_in_yield": "The change in yield",
               "bonds_rest": "The rest of the bond return", "timing": "Timing of contributions",
               "compounding": "Compounding"}  # fmt: skip
# Each comparator pane: its key, its headline, the line under the headline that names what the pane holds, the
# comparators of its table, those with daily values also in its chart, its chart's id and the pane's own address.
PANES = (
    ("same_rules", "The benchmark and the rules without costs",
     "The index blend, the same rules with the first-ranked funds, reference portfolios A and B",
     ("benchmark", "first_ranked", "reference_a", "reference_b"), "comparisons-same-rules", "pane-same-rules"),
    ("splits", "Other splits of equity and bonds", "100/0, 90/10, 80/20, 60/40",
     ("split_100_0", "split_90_10", "split_80_20", "split_70_30", "split_60_40"), "comparisons-splits", "pane-splits"),
    ("one_fund", "One fund instead of two", "S&P 500, MSCI World, Nasdaq-100, Mag7, LifeStrategy 60 and 80",
     ("sp500", "msci_world", "lifestrategy_60", "lifestrategy_80", "nasdaq100", "mag7"), "comparisons-one-fund",
     "pane-one-fund"),
    ("market_portfolio", "The global market portfolio", "Every asset class at its market value", ("market_portfolio",),
     "comparisons-market", "pane-market"),
    ("bank", "Savings", "The contributions held at the euro short-term rate", ("savings",), "comparisons-savings",
     "pane-savings"),
    ("managed", "A bank's managed profile", "What Rabobank charges, not like for like", ("bank_offensief",),
     "comparisons-managed", "pane-managed"),
)  # fmt: skip
# The pane that explains the differences, and the pane of the Method view that runs the same effects on history.
EFFECTS_PANE = ("Where each difference came from", "The split, the dollar, the regions", "pane-effects")
HISTORY_PANE = ("History, 1999 to 2025", "The split and the dollar effects", "method-history")
# The comparators in the order the page lists them: the first pane's, then the summary table's own order.
PAGE_ORDER = ("portfolio", "benchmark", "first_ranked", "reference_a", "reference_b")


def _pane(address: str, headline: str, line: str, body: str) -> str:
    """A pane (E10): the browser's disclosure element, closed, under its headline and a lighter line naming what it holds."""
    return (f'<details class="ch-pane" id="{address}"><summary><span class="ch-pane__head"><span class="ch-pane__title">'
            f'{_esc(headline)}</span><span class="ch-pane__members">{_esc(line)}</span></span></summary>'
            f'<div class="ch-pane__body">{body}</div></details>')  # fmt: skip
MARKET_NOTE = (
    "The global market portfolio is a comparator the portfolio's design names, and the benchmark remains the index blend. "
    "It holds every asset class at its share of the world's invested market value, as Doeswijk, Lam and Swinkels "
    "measure the global multi-asset market portfolio," + _note("doeswijk_2014") + " at the weights of 31 December "
    "2023 in their data update, version 6." + _note("doeswijk_2024") + " The data update gives two cautions of its "
    "own: its private equity is Preqin's figure for private capital, and since the paper countries such as China have "
    "entered developed bond indices, so part of emerging debt is counted twice.",
    "It takes the same contributions on the same days. It bought the published weights carried to the day before the "
    "first purchase by each class fund's return in euro, holds them as they move with prices, as the market holds them, "
    "and invests each top-up in proportion to what it holds. The carried weights are not the market's weights of that "
    "day. When the authors publish a new set, the comparator moves to it on the first cycle day after, carried from its "
    "own date.",
    "Each class is held through one ETF, the first in the rules' ranking for its class that the account offers, at its "
    "net asset value in euro, US dollar values at the ECB's reference rate of the day, without costs. Government bonds "
    "and investment-grade credits share one global aggregate bond fund. The account offers that fund only in its "
    "distributing class, so the distributing class stands in for the accumulating one and its distributions are added "
    "back on their ex-dates. No fund the account offers holds inflation-linked bonds without hedging their currencies, "
    "so that class is held in the aggregate fund. Private equity is held through listed private equity companies on "
    "developed-market exchanges, the widest index a fund of the class tracks, and they are not the private funds the "
    "dataset counts. Real estate is held through listed property companies, which are not the invested real estate the "
    "dataset counts. Emerging-market debt is held through local-currency government bonds, 55 per cent of the class in "
    "the dataset beside dollar government bonds (18), corporate bonds (16) and inflation-linked bonds (11).",
)  # fmt: skip
MARKET_SHARE = ("Its equity-like share, equities, private equity and real estate together, is {published} per cent in the "
                "published weights, {start} per cent at the start and {current} per cent on {day}, against the "
                "portfolio's {target}, and nothing scales the comparator to the portfolio's risk.")  # fmt: skip
SELECTIONS = (("S&P 500", "selection_sp500.csv"), ("MSCI World", "selection_msci_world.csv"),
              ("Nasdaq-100", "selection_nasdaq100.csv"))  # fmt: skip
CHANCE = ("Volatility, worst falls and correlations become informative within months, and differences of return over "
          "years. Over the record's {days} trading days a difference says nothing about either rule set.")  # fmt: skip
BAND_NOTE = ("The range is the one chance alone produces over the same span: plus or minus twice the tracking error "
             "against the comparator, from daily differences, times the square root of the years. The tracking error "
             "against the comparator, from daily differences, is the standard deviation of the daily differences "
             "between the comparator's return and the portfolio's, times the square root of 252.")  # fmt: skip
MINIMUM_NOTE = (f"A daily comparator's volatility, correlation, difference and range are shown from its "
                f"{comparisons_module.MIN_DAILY_RETURNS}th daily return, about a month, and its effects with them.")  # fmt: skip


def _points(x, decimals: int = 1) -> str:
    """A difference of two returns in percentage points, signed: minus 1.9 points."""
    if pd.isna(x):
        return "n/a"
    if decimals == 1:
        return fmt.points(float(x) * 100)
    value = round(float(x) * 100, decimals) + 0.0
    return (f"{value:+.{decimals}f}" if value else f"{0:.{decimals}f}").replace("-", fmt.MINUS)


def _diff(x) -> str:
    """A difference in a table whose heading gives the unit, points: minus 1.9."""
    return _points(x).replace(" points", "")


def _band(row, unit: bool = False) -> str:
    """The range chance alone produces, and whether the difference lies inside it, in those words."""
    if pd.isna(row["band"]):
        return "n/a"
    inside = "inside the range" if row["inside_band"] == "yes" else "outside the range"
    return f"±{round(float(row['band']) * 100, 1):.1f}{' points' if unit else ''}, {inside}"


def _status(text) -> str:
    """Why a comparator has no figures, in words: a series not read, net asset values that stop early, or none
    published."""
    found = re.search(r"(\d{4}-\d{2}-\d{2})", str(text))
    words = str(text)
    if found:
        words = words.replace(found.group(1), fmt.day_short(found.group(1)))
    return words[:1].upper() + words[1:]


def _window(row) -> str:
    status = row.get("status")
    if isinstance(status, str) and status and pd.isna(row.get("first_day")):
        return _status(status)
    if row["comparator"] == "benchmark":
        first = row["first_day"]
        return f"Month ends from {fmt.day_short(first)}" if isinstance(first, str) else "From the first month end"
    first, last = pd.Timestamp(row["first_day"]), pd.Timestamp(row["last_day"])
    start = f"{first.day} {first.strftime('%b')}" if first.year == last.year else fmt.day_short(first)
    return f"{start} to {fmt.day_short(last)}, {int(row['periods'])} days"


def _fall(row, dates: bool = False) -> str:
    if pd.isna(row["worst_fall"]):
        return "n/a"
    text = fmt.pct(row["worst_fall"])
    if dates and isinstance(row["worst_fall_peak"], str):
        peak, low = pd.Timestamp(row["worst_fall_peak"]), pd.Timestamp(row["worst_fall_low"])
        start = f"{peak.day} {peak.strftime('%b')}" if peak.year == low.year else fmt.day_short(peak)
        text += f", {start} to {fmt.day_short(low)}"
    return text


def _ratio(x) -> str:
    return "n/a" if pd.isna(x) else fmt.loading(x)


def _comparison_rows(summary: pd.DataFrame, keys) -> str:
    """Every measure of the comparators of a pane, the portfolio first."""
    columns = ["Comparator", "Time-weighted return", "Money-weighted return", "Volatility", "Worst fall",
               "Correlation", "Difference, points", "Range, points"]  # fmt: skip
    rows = []
    for key in ("portfolio", *keys):
        r = summary.loc[key]
        rows.append([COMPARATOR_NAME[key][0], fmt.pct(r["return_time_weighted"], True),
                     fmt.pct(r["return_money_weighted"], True), fmt.pct(r["volatility"]), _fall(r, dates=True),
                     _ratio(r["correlation"]), _diff(r["difference"]), _band(r)])  # fmt: skip
    return _table(columns, rows, numeric=tuple(columns[1:]), wrap_first=True, wrap_head=True)


def _differences(summary: pd.DataFrame, shown: list) -> tuple:
    """One bar per comparator from zero to its difference, over the range chance alone produces, a light bar centred
    on zero."""
    names = [COMPARATOR_NAME[k][1] for k in shown]
    band = [fmt.rounded(summary.loc[k, "band"] * 100, 2) for k in shown]
    diff = [fmt.rounded(summary.loc[k, "difference"] * 100, 2) for k in shown]
    hover = [f"{COMPARATOR_NAME[k][1]}: {_points(summary.loc[k, 'difference'])}<br>Range: {_band(summary.loc[k], True)}<br>"
             f"Volatility {fmt.pct(summary.loc[k, 'volatility'])}, worst fall {_fall(summary.loc[k])}" for k in shown]  # fmt: skip
    traces = [{"type": "bar", "orientation": "h", "name": "Range chance alone produces", "y": names,
               "x": [2 * b for b in band], "base": [-b for b in band], "width": 0.62, "marker": {"color": "@band"},
               **_hover(hover)},
              {"type": "bar", "orientation": "h", "name": "Difference to the portfolio", "y": names, "x": diff,
               "width": 0.26, "marker": {"color": "@accent"}, **_hover(hover)}]  # fmt: skip
    layout = {"barmode": "overlay", "showlegend": True, "legend": {"traceorder": "normal"},
              "xaxis": {"title": {"text": "Points, comparator minus the portfolio"}, "zeroline": False},
              "yaxis": {"type": "category", "autorange": "reversed"}, "shapes": [_vline(0, "@ink")],
              "margin": {"t": 8}}  # fmt: skip
    rows = [[COMPARATOR_NAME[k][0], _diff(summary.loc[k, "difference"]), _band(summary.loc[k]),
             fmt.pct(summary.loc[k, "volatility"]), _fall(summary.loc[k])] for k in shown]  # fmt: skip
    headers = ["Comparator", "Difference, points", "Range chance alone produces, points", "Volatility", "Worst fall"]
    table = _table(headers, rows, numeric=tuple(headers[1:]))
    return traces, layout, table


def _ladder_line(shown: list) -> str:
    """The ladder note's first sentence: the line the splits under the same rules lie on."""
    if "split_70_30" in shown:
        return ("The splits under the same rules lie on one line through 70/30 fixed, and reference portfolio A, the "
                f"same rules at the target weights in force, {_split_in_force()}, is marked on its own.")
    return f"The splits under the same rules lie on one line through reference portfolio A, which is {_split_in_force()}."


def _ladder(summary: pd.DataFrame, shown: list) -> tuple:
    """Realised volatility against the return since the first purchase: the splits on one line through reference
    portfolio A, the same rules at the target weights in force, or through 70/30 fixed once it is shown, the
    portfolio marked."""
    def point(k):
        return fmt.rounded(summary.loc[k, "volatility"] * 100, 2), fmt.rounded(summary.loc[k, "return_time_weighted"] * 100, 2)

    def hover(k):
        r = summary.loc[k]
        return (f"{COMPARATOR_NAME[k][1]}: volatility {fmt.pct(r['volatility'])}, return {fmt.pct(r['return_time_weighted'], True)}"
                f"<br>Worst fall {_fall(r)}, range {_band(r, True)}")  # fmt: skip

    middle = "split_70_30" if "split_70_30" in shown else "reference_a"
    ladder = [k for k in ("split_60_40", middle, "split_80_20", "split_90_10", "split_100_0") if k in shown]
    traces = [{"type": "scatter", "mode": "lines+markers", "name": "Splits under the same rules",
               "x": [point(k)[0] for k in ladder], "y": [point(k)[1] for k in ladder],
               "line": {"color": "@other", "width": 2}, "marker": {"size": 8, "color": "@ink2"},
               **_hover([hover(k) for k in ladder])}]  # fmt: skip
    for k in [k for k in shown if k not in ladder] + ["portfolio"]:
        role = "@accent" if k == "portfolio" else COMPARATOR_ROLE[k]
        x, y = point(k)
        traces.append({"type": "scatter", "mode": "markers", "name": COMPARATOR_NAME[k][1], "x": [x], "y": [y],
                       "marker": {"size": 13 if k == "portfolio" else 9, "color": role}, **_hover([hover(k)])})  # fmt: skip
    annotations = []
    for k, anchor, shift in (("split_60_40", "right", -10), ("split_100_0", "right", -10), ("portfolio", "left", 10),
                             ("savings", "left", 10)):  # fmt: skip
        if k in shown or k == "portfolio":
            x, y = point(k)
            label = f"The portfolio, {_split_in_force()}" if k == "portfolio" else COMPARATOR_NAME[k][1]
            annotations.append(_label(x, y, label, anchor=anchor, role="@accent" if k == "portfolio" else "@ink2",
                                      xshift=shift, yshift=8 if k != "portfolio" else 14))  # fmt: skip
    layout = {"showlegend": True, "legend": {"traceorder": "normal"},
              "xaxis": {"title": {"text": "Volatility, per cent a year"}, "rangemode": "tozero"},
              "yaxis": {"title": {"text": "Return since the first purchase, per cent"}},
              "annotations": annotations, "shapes": [_hline(0, "@axis")], "margin": {"t": 16}}  # fmt: skip
    rows = [[COMPARATOR_NAME[k][0], fmt.pct(summary.loc[k, "volatility"]), fmt.pct(summary.loc[k, "return_time_weighted"], True),
             _fall(summary.loc[k]), _band(summary.loc[k])] for k in ["portfolio", *shown]]  # fmt: skip
    headers = ["Comparator", "Volatility", "Return, time-weighted", "Worst fall", "Range chance alone produces, points"]
    table = _table(headers, rows, numeric=tuple(headers[1:]))
    return traces, layout, table


def _gap(daily: pd.DataFrame, key: str) -> pd.Series:
    """A comparator's growth of 100 minus the portfolio's, in points. A comparator whose series starts after the first
    purchase starts at 100 on its first day, against the portfolio's growth rebased to 100 on that day."""
    own = daily[f"growth_{key}"]
    first = own.first_valid_index()
    base = daily.loc[first, "growth_portfolio"] / 100 if first is not None else 1.0
    return own - daily["growth_portfolio"] / base


def _spread(ends: dict, gap: float) -> dict:
    """Label heights for line ends, each at least gap from the next and as near its line's end as that allows."""
    order = sorted(ends, key=lambda k: ends[k])
    at = [ends[k] for k in order]
    for _ in range(100):
        moved = False
        for i in range(1, len(at)):
            short = gap - (at[i] - at[i - 1])
            if short > 1e-9:
                at[i - 1] -= short / 2
                at[i] += short / 2
                moved = True
        if not moved:
            break
    return dict(zip(order, at))


def _pane_chart(cid: str, daily: pd.DataFrame, keys) -> tuple:
    """The cumulative difference of each comparator to the portfolio over time, in points; zero is the portfolio."""
    traces, annotations, rows = [], [], []
    dates = list(daily["date"])
    keys = [k for k in keys if f"growth_{k}" in daily]
    gaps = {k: _gap(daily, k) for k in keys}
    span = max([float(g.max()) for g in gaps.values()] + [0.0]) - min([float(g.min()) for g in gaps.values()] + [0.0])
    # Lines that end at the same point, to two decimals, share one label that names them all.
    together = {}
    for k in keys:
        together.setdefault(round(float(gaps[k].iloc[-1]), 2), []).append(k)
    placed = _spread({group[0]: float(gaps[group[0]].iloc[-1]) for group in together.values()}, 0.065 * span)
    for k in keys:
        gap = gaps[k]
        role = COMPARATOR_ROLE[k]
        traces.append({"type": "scatter", "mode": "lines", "name": COMPARATOR_NAME[k][1], "x": dates,
                       "y": [fmt.rounded(v, 2) for v in gap], "line": {"color": role, "width": 2,
                       "dash": "dot" if k == "reference_b" else "solid"},
                       **_hover([f"{fmt.day_words(d)}<br>{COMPARATOR_NAME[k][1]}: {_points(v / 100)}" for d, v in zip(dates, gap)])})  # fmt: skip
        group = together[round(float(gap.iloc[-1]), 2)]
        if len(keys) > 1 and k == group[0]:
            label = _and([COMPARATOR_NAME[j][1] for j in group])
            annotations.append({**_label(dates[-1], fmt.rounded(placed[k], 2), label, role=role), "xshift": 6})
    for i, (_, r) in enumerate(daily.iterrows()):
        rows.append([_start_label(r["date"], i)] + [_points(gaps[k].iloc[i] / 100) for k in keys])
    wide, narrow = _date_axes(daily["date"])
    layout = {"showlegend": len(keys) == 1, "yaxis": {"title": {"text": "Points, comparator minus the portfolio"}}, **wide,
              "shapes": [_hline(0, "@ink")], "annotations": annotations, "margin": {"r": 64 if len(keys) > 1 else 24}}  # fmt: skip
    headers = ["Date"] + [COMPARATOR_NAME[k][1] for k in keys]
    table = _table(headers, rows, numeric=tuple(headers[1:]))
    narrow = {**narrow, "yaxis": {"title": {"text": "Points"}}}
    if annotations:  # the labels at the right narrow the plot on a phone, so the first and the last day are its two ticks
        days = sorted({str(d)[:10] for d in dates})
        narrow["xaxis"] = {**narrow["xaxis"], "tickmode": "array", "tickvals": [days[0], days[-1]]}
    if any(" and " in a["text"] for a in annotations):  # on a phone a label that names two lines or more takes two lines
        narrow["annotations"] = [{**a, "text": a["text"].replace(" and ", " and<br>"), "align": "left"} for a in annotations]
    chart = {"id": cid, "view": "comparisons", "traces": traces, "layout": layout, "layout_narrow": narrow}
    return chart, table


def _effects(summary: pd.DataFrame, effects: pd.DataFrame, keys: list) -> tuple:
    """The waterfall from the portfolio's money-weighted return through each effect to the comparator's, one per
    comparator, and the table of every comparator's effects."""
    order = list(comparisons_module.EFFECTS)
    record = effects[effects["period"] == "record"].pivot(index="comparator", columns="effect", values="value")
    record = record.reindex(columns=order)
    start = summary.loc["portfolio", "return_money_weighted"] * 100
    traces = []
    for i, k in enumerate(keys):
        values = [record.loc[k, e] * 100 for e in order]
        bases, level = [], start
        for v in values:  # an effect that is n/a for the comparator takes no room
            v = 0.0 if pd.isna(v) else v
            bases.append(level if v >= 0 else level + v)
            level += v
        end = summary.loc[k, "return_money_weighted"] * 100
        labels = ["The portfolio, money-weighted"] + [EFFECT_NAME[e] for e in order] + [f"{COMPARATOR_NAME[k][1]}, money-weighted"]
        x = [abs(start)] + [0.0 if pd.isna(v) else abs(v) for v in values] + [abs(end)]
        base = [min(0.0, start)] + bases + [min(0.0, end)]
        colours = ["@accent"] + ["@cost_3" if v < 0 else "@cost_2" for v in values] + ["@accent"]
        text = [fmt.pct(start / 100, True)] + [_points(v / 100, 2) for v in values] + [fmt.pct(end / 100, True)]
        traces.append({"type": "bar", "orientation": "h", "name": COMPARATOR_NAME[k][1], "y": labels,
                       "x": [fmt.rounded(v, 4) for v in x], "base": [fmt.rounded(v, 4) for v in base],
                       "marker": {"color": colours}, "visible": i == 0, "width": 0.6,
                       **_hover([f"{label}: {t}" for label, t in zip(labels, text)])})  # fmt: skip
    layout = {"barmode": "overlay", "yaxis": {"type": "category", "autorange": "reversed"},
              "xaxis": {"title": {"text": "Per cent, and points for each effect"}}, "shapes": [_vline(0, "@ink")],
              "margin": {"t": 8}}  # fmt: skip
    columns = [""] + [COMPARATOR_NAME[k][1] for k in keys]
    rows = [["The portfolio, money-weighted"] + [fmt.pct(start / 100, True)] * len(keys),
            ["The portfolio, time-weighted"] + [fmt.pct(summary.loc["portfolio", "return_time_weighted"], True)] * len(keys)]
    rows += [[EFFECT_NAME[e]] + [_points(record.loc[k, e], 2) for k in keys] for e in order]
    rows += [["The comparator, time-weighted"] + [fmt.pct(summary.loc[k, "return_time_weighted"], True) for k in keys],
             ["The comparator, money-weighted"] + [fmt.pct(summary.loc[k, "return_money_weighted"], True) for k in keys],
             ["Difference, time-weighted, points"] + [_diff(summary.loc[k, "difference"]) for k in keys],
             ["Range chance alone produces, points"] + [_band(summary.loc[k]) for k in keys],
             ["The comparator's volatility"] + [fmt.pct(summary.loc[k, "volatility"]) for k in keys],
             ["The comparator's worst fall"] + [_fall(summary.loc[k]) for k in keys]]
    table = _table(columns, rows, numeric=tuple(columns[1:]), wrap_first=True, wrap_head=True)
    # Many comparators side by side: a band and its words wrap within the cell.
    table = table.replace('<table class="wrapfirst headwrap">', '<table class="wrapfirst headwrap cellwrap">', 1)
    return traces, layout, table


def _selection_card(as_of) -> str:
    """How each one-fund comparator's fund was chosen: the rules' ranking with its index in place of the global
    index, one row per fund, as the ETF selection of the Method view shows it for the two funds held."""
    rows = []
    for index, name in SELECTIONS:
        path = config.METHOD_DIR / name
        if not path.exists():
            continue
        data = pd.read_csv(path)
        for isin, fund in data.groupby("isin", sort=False):
            first = fund.iloc[0]
            years = {int(y): v for y, v in zip(fund["year"], fund["tracking_difference_points"])}
            rows.append([index, int(first["rank"]), SHORT_FUND.get(isin, first["fund"]), isin,
                         f"{first['ter_per_cent']:.2f}"]
                        + ["n/a" if pd.isna(years.get(y)) else f"{years[y]:+.2f}".replace("-", fmt.MINUS) for y in (2023, 2024, 2025)]
                        + ["n/a" if pd.isna(first["average_points"]) else f"{first['average_points']:+.3f}".replace("-", fmt.MINUS),
                           first["offered_on_the_account"], fmt.day_short(first["factsheet_date"])])  # fmt: skip
    columns = ["Index", "Rank", "Fund", "ISIN", "TER", "2023", "2024", "2025", "Average", "Offered", "Factsheet"]
    table = _table(columns, rows, numeric=("TER", "2023", "2024", "2025", "Average"), wrap_first=False, prose=True)
    note = ("Each fund is the first in rank order that the account offers under the rules' equity criteria, with the "
            "index in place of the global index: Irish domicile, then the highest average tracking difference over three "
            "full calendar years, fund return minus index return in percentage points from the issuers' factsheets, then "
            "the lowest TER, in per cent a year. A fund without three years of factsheet returns ranks after those with them. The LifeStrategy "
            "funds are the euro accumulating classes, and the Mag7 fund was named when the comparators were fixed on "
            "10 November 2026, before any of their values was read. The S&P 500 fund was fixed on 6 November 2026 with "
            "the S&P 500 alternative.")  # fmt: skip
    return _card("comparisons-selection", "How the one-fund comparators' funds were chosen",
                 "Tracking difference in percentage points, calendar years 2023 to 2025",
                 tuple(f"method/{n}" for _, n in SELECTIONS) + ("method/comparator_funds.csv",), plot=False, kind="table",
                 wide=True, extra=table + f'<p class="note">{_esc(note)}</p>')  # fmt: skip


# The asset classes of the global market portfolio, in the order of its weight table.
MARKET_CLASS = {"equities": "Equities", "aggregate": "Government bonds and investment-grade credits",
                "private_equity": "Private equity", "real_estate": "Real estate", "em_debt": "Emerging-market debt",
                "inflation_linked": "Inflation-linked bonds", "high_yield": "High-yield bonds"}  # fmt: skip


def _share(x) -> str:
    """A weight in per cent to two decimals, as the dataset gives its weights: 42.96%."""
    return "n/a" if pd.isna(x) else f"{round(float(x) * 100, 2):.2f}%"


def _market_card(market: pd.DataFrame, fees: pd.DataFrame, as_of) -> str:
    """The global market portfolio's weights by asset class: as published, carried to the comparator's start and at
    the last close, each class's fund with its ISIN and TER, and the TERs weighted by the published weights."""
    if not len(market):
        return ""
    first = market.iloc[0]
    rows = []
    for _, r in market.iterrows():
        fund = "In the aggregate fund" if r["sleeve"] == "inflation_linked" else r["fund"]
        rows.append([MARKET_CLASS[r["sleeve"]], fund, r["isin"], f"{float(r['ter_per_cent']):.2f}", _share(r["published"]),
                     _share(r["start"]), _share(r["current"])])  # fmt: skip
    weighted = fees[(fees["comparator"] == "market_portfolio") & fees["item"].str.startswith("TERs weighted")] if len(fees) else fees
    if len(weighted):
        rows.append(["All classes", "TERs weighted by the published weights", "", f"{float(weighted['bps_low'].iloc[0]) / 100:.2f}",
                     _share(market["published"].sum()), _share(market["start"].sum()), _share(market["current"].sum())])  # fmt: skip
    columns = ["Asset class", "Fund", "ISIN", "TER", f"Published, {fmt.day_short(first['published_as_of'])}",
               f"At the start, {fmt.day_short(first['start_as_of'])}", f"On {fmt.day_short(first['current_as_of'])}"]  # fmt: skip
    table = _table(columns, rows, numeric=tuple(columns[3:]), wrap_first=True, wrap_head=True, prose=True)
    note = ("Weights in per cent of the comparator, TER in per cent a year. The published weights are the dataset's at the "
            "end of 2023, with government bonds and investment-grade credits summed into the class the aggregate fund holds. "
            "The weights at the start are the published ones carried to the day before the first purchase by each class "
            "fund's return in euro, and the comparator bought them on the first purchase day. The current weights have "
            "moved with the funds' prices since. Each fund is the first in its class's ranking that the account offers "
            "(method/selection_market_portfolio.csv). The account offers no inflation-linked fund that passes the "
            "criteria, so that class is held in the aggregate fund.")  # fmt: skip
    return _card("comparisons-market-weights", "The global market portfolio's weights and funds, by asset class",
                 _asof(as_of), ("outputs/comparison_market.csv", "method/market_portfolio_weights.csv",
                 "method/selection_market_portfolio.csv"), plot=False, kind="table", wide=True,
                 extra=table + f'<p class="note">{_esc(note)}</p>')  # fmt: skip


def _bps(low: float, high: float) -> str:
    """Basis points as a whole number, or a range when the source gives one."""
    return f"{low:.0f}" if round(low) == round(high) else f"{low:.0f} to {high:.0f}"


# What a single cost a year is made up of, in words, by the item the fee table gives it.
COST_WORDS = {"Ongoing costs of the two ETFs at the portfolio's weights": "The two ETFs' TER and transaction costs, at the "
              "portfolio's weights", "Ongoing charges figure": "The fund's ongoing charges figure"}  # fmt: skip


def _managed_card(summary: pd.DataFrame, fees: pd.DataFrame, as_of) -> str:
    """The bank's managed profile beside the portfolio: one row for each, with its costs a year and what they are made
    up of, since the bank publishes returns by calendar year only. The portfolio's implementation cost, which is
    cumulative, is a sentence under the table."""
    fees = fees[fees["comparator"] != "market_portfolio"] if len(fees) else fees
    rows, implementation = [], None
    for key in dict.fromkeys(fees["comparator"]) if len(fees) else []:
        own = fees[fees["comparator"] == key]
        yearly = own[own["per"].str.startswith("a year")]
        for _, r in own[~own.index.isin(yearly.index)].iterrows():
            if key == "portfolio" and "Implementation" in r["item"]:
                implementation = float(r["bps_low"])
        if not len(yearly):
            continue
        total = yearly[yearly["item"] == "All in"]
        parts = yearly[yearly["item"] != "All in"]
        if len(total):
            # The profile's charges, each named as the cost overview names it, without how often it is charged.
            named = [f"{str(r['item']).split(',')[0]} {_bps(float(r['bps_low']), float(r['bps_high']))}"
                     for _, r in parts.iterrows()]  # fmt: skip
            named = named[:1] + [n[:1].lower() + n[1:] for n in named[1:]]
            made_up = ", ".join(named[:-1]) + " and " + named[-1] if len(named) > 1 else named[0]
            head = total.iloc[0]
        else:
            head = parts.iloc[0]
            made_up = COST_WORDS.get(str(head["item"]), str(head["item"]))
        who = COMPARATOR_NAME.get(key, (key,))[0]
        dated = fmt.month_short(str(head["dated"])[:7]) if key == "bank_offensief" else fmt.day_short(head["dated"])
        rows.append([who, _bps(float(head["bps_low"]), float(head["bps_high"])), made_up, f"{head['source']}, {dated}"])
    columns = ["", "Costs a year, basis points", "Made up of", "Source"]
    table = _table(columns, rows, numeric=("Costs a year, basis points",), wrap_first=True, prose=True) if rows else ""
    status = summary.loc["bank_offensief", "status"] if "bank_offensief" in summary.index else ""
    note = (f"{_status(status)}, so this table sets the costs a year side by side and nothing else: there is no return "
            "over the record's dates, volatility or worst fall to set beside the portfolio's, and the profile is not like for like. Rabobank "
            "manages index funds for its clients in Rabo Beheerd Beleggen Basis, in four profiles from Defensief to Zeer "
            "Offensief, and its brochure and Risicometer give Offensief 70 and 30 per cent in equity and bonds. Its costs are read from Rabobank's published cost overview at each build: the basic "
            "service and the portfolio management are each charged a quarter at a time on the first 100,000 euro "
            "invested, as the overview's examples show, and the funds' own costs run from the lowest to the highest figure the overview states.")  # fmt: skip
    after = ""
    if implementation is not None:
        after = (f" The portfolio's implementation cost since the first purchase, {_esc(f'{implementation:.1f}'.replace('-', fmt.MINUS))} "
                 'basis points, is cumulative and not a cost a year, and is in <a href="#costs">Costs</a>.')  # fmt: skip
    return _card("comparisons-managed", "Not like for like: a bank's managed profile and its costs, in basis points",
                 _asof(as_of), ("outputs/comparison_fees.csv", "outputs/comparisons.csv"), plot=False, kind="table",
                 wide=True, extra=table + f'<p class="note">{_esc(note)}{after}</p>')  # fmt: skip


def comparisons_part(page, summary: pd.DataFrame, daily: pd.DataFrame, effects: pd.DataFrame,
                     fees: pd.DataFrame = pd.DataFrame(), regions: pd.DataFrame = pd.DataFrame(),
                     market: pd.DataFrame = pd.DataFrame()) -> None:  # fmt: skip
    """The record beside its comparators: the summary table, the differences and the risk ladder, then the panes."""
    if not len(summary):
        return
    summary = summary.set_index("comparator")
    first = [k for k in PAGE_ORDER if k in summary.index]
    summary = summary.reindex(first + [k for k in summary.index if k not in first])
    if "status" not in summary:
        summary["status"] = ""
    portfolio = summary.loc["portfolio"]
    days = int(portfolio["periods"])
    as_of = portfolio["last_day"]
    # One link per pane, by its headline, under the part's lead: the link opens the pane at the top of the window,
    # and the address alone lands on the headline.
    built = [(address, headline) for _, headline, _, keys, _, address in PANES if any(k in summary.index for k in keys)]
    links = "".join(f'<li><a href="#{a}">{_esc(h)}</a></li>' for a, h in [*built, (EFFECTS_PANE[2], EFFECTS_PANE[0])])
    page.heads = {**getattr(page, "heads", {}), "comparisons": f'<ul class="ch-jump">{links}</ul>'}
    shown = [k for k in summary.index if k != "portfolio" and not pd.isna(summary.loc[k, "band"])]
    rows = []
    for key in summary.index:
        r = summary.loc[key]
        rows.append([COMPARATOR_NAME[key][0], fmt.pct(r["return_time_weighted"], True), fmt.pct(r["volatility"]),
                     _fall(r), _diff(r["difference"]), _band(r), _window(r.to_dict() | {"comparator": key})])  # fmt: skip
    columns = ["Comparator", "Return, time-weighted", "Volatility", "Worst fall", "Difference, points",
               "Range chance alone produces, points", "Window"]  # fmt: skip
    table = _table(columns, rows, numeric=tuple(columns[1:6]), wrap_first=True, wrap_head=True)
    bench_note = ("The benchmark has values at month ends only, because the bond index has no public daily series. Its "
                  "return runs from the first month end and is shown from the second, and its volatility, worst fall, "
                  "correlation, difference and range come from monthly values times the square root of 12 and are shown "
                  f"from the sixth month end, since a tracking error against the benchmark from fewer monthly differences is "
                  "not an estimate.")  # fmt: skip
    late = [k for k in summary.index if k != "benchmark" and isinstance(summary.loc[k, "first_day"], str)
            and summary.loc[k, "first_day"] > portfolio["first_day"]]  # fmt: skip
    window_note = "".join(f" {COMPARATOR_NAME[k][0]}'s series starts on {fmt.day_words(summary.loc[k, 'first_day'])}, so its "
                          "figures run from that day's close, against the portfolio's over the same days."
                          for k in late)  # fmt: skip
    notes = ("In euro, on the same contributions on the same days, at the issuers' net asset values or the published "
             "rate. The comparators carry no costs, and the portfolio's costs are in the Costs part. Returns since the first "
             "purchase are cumulative and not annualised. Differences are the comparator's return minus the portfolio's, "
             "in percentage points." + window_note, BAND_NOTE, MINIMUM_NOTE + " " + bench_note, CHANCE.format(days=days))  # fmt: skip
    page.add("comparisons", _card("comparisons", "The portfolio and its comparators since the first purchase",
             _asof(as_of), "outputs/comparisons.csv", plot=False, kind="table", wide=True,
             extra=table + "".join(f'<p class="note">{_esc(n)}</p>' for n in notes)))  # fmt: skip

    traces, layout, diff_table = _differences(summary, shown)
    diff_card = _card("comparisons-differences", "The difference of each comparator to the portfolio, and its range",
                      _asof(as_of, "Points, comparator minus the portfolio"), "outputs/comparisons.csv", table=diff_table,
                      height=40 * len(shown) + 90,
                      note="The navy bar is the difference and the light bar the range chance alone produces over the same "
                           "span, centred on zero. The benchmark joins at the sixth month end, and a daily comparator at "
                           f"its {comparisons_module.MIN_DAILY_RETURNS}th daily return.")  # fmt: skip
    traces_l, layout_l, ladder_table = _ladder(summary, shown)
    ladder_card = _card("comparisons-ladder", "Volatility against return since the first purchase",
                        _asof(as_of), "outputs/comparisons.csv", table=ladder_table, height=380,
                        note=(_ladder_line(shown) + " The benchmark joins at the sixth month end. "
                              + CHANCE.format(days=days)))  # fmt: skip
    page.add("comparisons", f'<div class="wide ch-pair">{diff_card}{ladder_card}</div>')
    page.charts += [{"id": "comparisons-differences", "view": "comparisons", "traces": traces, "layout": layout,
                     "layout_narrow": {"xaxis": {"title": {"text": "Points"}}}},
                    {"id": "comparisons-ladder", "view": "comparisons", "traces": traces_l, "layout": layout_l,
                     "layout_narrow": {"xaxis": {"title": {"text": "Volatility, per cent"}},
                                       "yaxis": {"title": {"text": "Return, per cent"}}}}]  # fmt: skip

    shares = {k: summary.loc[k, "equity_share"] for k in ("lifestrategy_60", "lifestrategy_80")
              if k in summary.index and "equity_share" in summary and pd.notna(summary.loc[k, "equity_share"])}  # fmt: skip
    mixed = ""
    if shares:
        dated = regions[regions["comparator"].isin(list(shares))]["snapshot"].max() if len(regions) else None
        held = _and([f"{COMPARATOR_NAME[k][0]} {fmt.pct(v)}" for k, v in shares.items()])
        mixed = (f" The equity share of the underlying funds is {held}" + (f", on Vanguard's factsheet of {fmt.day_words(dated)}"
                 if isinstance(dated, str) else "") + ".")  # fmt: skip
    first_ranked = "first_ranked" in summary.index and pd.notna(summary.loc["first_ranked", "return_time_weighted"])
    panes = []
    market_share = ""
    if len(market):
        like = market[market["sleeve"].isin(comparisons_module.EQUITY_LIKE)]
        share = {k: f"{float(like[k].sum()) * 100:.1f}" for k in ("published", "start", "current")}
        market_share = MARKET_SHARE.format(**share, day=fmt.day_words(market["current_as_of"].iloc[0]),
                                           target=f"{rule_11.current_target()[config.EQUITY] * 100:.0f}")  # fmt: skip
    pane_notes = {
        "same_rules": ("Reference portfolio A follows the rules at net asset value without costs, so its difference to the "
                       "portfolio has the sign of the implementation cost. Reference portfolio B goes back to "
                       "the target weights on every cycle day, so its difference to reference portfolio A is the drift effect. "
                       + ("The same rules with the first-ranked funds holds the first equity fund of the rules' own ranking, "
                          "SPDR MSCI ACWI, which the account does not offer, in place of the held one, and the bond fund held, "
                          "which ranks first, under reference portfolio A's rules. Its two funds track the benchmark's two indices, "
                          "and it has a value every day. The benchmark remains the index blend. It" if first_ranked
                          else "The benchmark")
                       + " has values at month ends only, so it has a row in this pane's table and no line in "
                         f"its chart. Its figures appear as the note under {_ref('comparisons')} says, and its growth is in "
                         f"{_ref('c3')}.", _realised_tracking_text(summary)),
        "splits": ("The same two ETFs at other target weights, under rules 3 to 6 with the band of rule 5 five points either "
                   "side of each target, which never binds for 100/0."
                   + (" 70/30 fixed holds 70 and 30 per cent with the band from 65 to 75 on every cycle day, where reference "
                      "portfolio A holds the target weights in force under rule 11, so that a change of the target weights "
                      "stays visible beside the record." if "split_70_30" in summary.index else "")),
        "one_fund": ("Each fund takes the same contributions on the same days at its net asset value in euro, US dollar "
                     "values at the ECB's reference rate of the day, and is held throughout without costs, as the S&P 500 "
                     "alternative of the Method view is. The Mag7 fund publishes net asset values from 4 November 2026, "
                     "so it holds the portfolio's value at that day's close, bought at that net asset value, and takes the "
                     "contributions after it. Each of its figures runs over that window." + mixed),
        "market_portfolio": (*MARKET_NOTE, market_share) if market_share else MARKET_NOTE,
        "bank": ("The contributions held at the euro short-term rate, compounded daily on calendar days at the rate over "
                 "360. Its volatility comes from interest landing in three-day steps over weekends, and its correlation "
                 "with the portfolio is not shown, since the rate barely moves from day to day."),
    }  # fmt: skip
    for pane, headline, line, keys, cid, address in PANES:
        keys = tuple(k for k in keys if k in summary.index)
        if not keys:
            continue
        if pane == "splits":
            line = ", ".join(COMPARATOR_NAME[k][1] for k in keys)
        if pane == "managed":
            body = _managed_card(summary, fees, as_of)
        else:
            chart, chart_table = _pane_chart(cid, daily, keys)
            note = pane_notes[pane] if isinstance(pane_notes[pane], tuple) else (pane_notes[pane],)
            body = _card(cid, f"{headline}: the difference to the portfolio over time", _asof(as_of, "Points, comparator minus the portfolio"),
                         ("outputs/comparisons_daily.csv", "outputs/comparisons.csv"), table=chart_table, wide=True,
                         height=300, note=(*note, BAND_NOTE), extra=_comparison_rows(summary, keys))  # fmt: skip
            page.charts.append(chart)
            if pane == "one_fund":
                body += _selection_card(as_of)
            if pane == "market_portfolio":
                body += _market_card(market, fees, as_of)
        panes.append(_pane(address, headline, line, body))

    with_effects = set(effects.loc[effects["period"] == "record", "comparator"]) if len(effects) else set()
    keys = [k for k in summary.index if k not in ("portfolio", "benchmark") and k in with_effects]
    traces_w, layout_w, effects_table = _effects(summary, effects, keys)
    default = keys.index("split_100_0") if "split_100_0" in keys else 0
    for i, t in enumerate(traces_w):
        t["visible"] = i == default
    options = "".join(f'<option value="{i}"{" selected" if i == default else ""}>{_esc(COMPARATOR_NAME[k][1])}</option>'
                      for i, k in enumerate(keys))  # fmt: skip
    select = (f'<p class="ch-select"><label for="comparisons-effects-select">Comparator</label> '
              f'<select id="comparisons-effects-select" data-chart="comparisons-effects">{options}</select></p>')  # fmt: skip
    effect_notes = (
        "Each difference is split into effects computed day by day, summed by month and then over the months. The implementation "
        "effect is reference portfolio A's return minus the portfolio's. The drift effect is reference portfolio B's return "
        "minus reference portfolio A's. The split effect is the difference in the equity share of the invested part times the equity fund's return in "
        "US dollars minus the bond fund's return, and the dollar effect is the same difference times the gap between the equity "
        "fund's return in euro and in US dollars, at the ECB's reference rates, so the two sum to the effect of the split in euro. "
        "The fund's other currencies stay inside its dollar return. The cash effect is the difference in cash weight times the return of "
        "the invested part.",
        "For a comparator that holds other funds, the difference runs through the two funds held at the comparator's equity "
        "share without cash, which gives the cash, split and dollar effects by the same definitions. Regions is the comparator's equity share "
        "times the sum over the four regions of its weight in the region minus the held equity fund's, times the "
        "region's MSCI index return in euro, Brinson and Fachler's allocation term, with each fund's weights scaled to "
        "the four regions. A US dollar fund's own currency gap against the held fund's goes to the dollar effect, and within "
        "each region is the rest: the funds' choice of companies inside each region, their costs and their timing "
        "against the indices. The funds and the indices are valued at different times of the day, so a fund's gap "
        "against the indices can reach some tenths of a point on a day and reverse the next. The gap cancels between a "
        "comparator and the held fund when both are converted at the ECB's rate, and a gap under a tenth of a point "
        "between two rows is within what the valuation times alone produce. The same rules with the first-ranked funds splits its "
        "equity fund's return the same way. Region "
        "weights are each fund's latest, held for the record so far and kept at each month end. The S&P 500, Nasdaq-100 "
        "and Mag7 funds count as North America, a LifeStrategy fund's equity part takes its underlying funds' regions, "
        "a FTSE All-World fund taking the held fund's and a FTSE Developed World fund the MSCI World fund's "
        "(method/lifestrategy_underlying.csv), and the SPDR funds' come from their holdings by country through "
        "method/msci_regions.csv.",
        "For the global market portfolio, the difference runs through the two funds held at its equity-like share, "
        "equities, private equity and real estate together, which gives the cash, split and dollar effects by the same "
        "definitions. Equity classes is the weight of private equity and of real estate times each fund's return in euro "
        "minus the equity fund's, and bond classes is the weight of each bond class times its fund's return in euro minus "
        "the bond fund's. Each dollar fund's conversion to euro goes to the dollar effect, less the equity fund's for an "
        "equity-like class, so the currencies inside a bond fund's dollar return stay in bond classes. Regions and within "
        "each region are zero for it.",
        "For savings, the bond fund's return against the rate is split three ways at the ECB curve's spot rate at the "
        "bond fund's duration in whole years: the rate against the bonds' yield earned over the days, the duration times "
        "the change in that yield, and the rest of the bond return. The LifeStrategy funds hold global bonds hedged to the "
        "euro, which the ECB curve does not price, so their bond rows are n/a and their bonds' difference to the bond "
        "fund stays within each region.",
        "Timing of contributions is the comparator's money-weighted return minus its time-weighted return, less the "
        "portfolio's. Compounding is the difference of the cumulative returns minus the sum of the daily effects. An "
        "effect that does not apply to a comparator is zero. Effects are in percentage points to two decimals. The table "
        "carries each comparator's difference, range, volatility and worst fall beside its effects.")  # fmt: skip
    card = _card("comparisons-effects", "Where each difference came from: from the portfolio's money-weighted return to "
                 "the comparator's", _asof(as_of), ("outputs/comparison_effects.csv", "outputs/comparisons.csv",
                 "outputs/comparison_regions.csv"), table=None, wide=True, height=480, note=effect_notes,
                 extra=effects_table + f'<p class="rounding">{ROUNDING.replace("100 per cent", "the difference")}</p>')  # fmt: skip
    card = card.replace('<div class="plot"', select + '<div class="plot"', 1)
    page.charts.append({"id": "comparisons-effects", "view": "comparisons", "traces": traces_w, "layout": layout_w,
                        "select": "comparisons-effects-select", "layout_narrow": {"xaxis": {"title": {"text": "Per cent and points"}}}})  # fmt: skip
    explains = _pane(EFFECTS_PANE[2], EFFECTS_PANE[0], EFFECTS_PANE[1], card)
    page.add("comparisons", '<div class="wide ch-panes ch-panes--grouped"><div class="ch-group">'
             f'<p class="ch-group__label">The comparators</p>{"".join(panes)}</div><div class="ch-group">'
             '<p class="ch-group__label">What explains the differences</p><p class="ch-group__lead">The same effects on '
             f'<a href="#{HISTORY_PANE[2]}">history, 1999 to 2025</a>, are in the Method view.</p>{explains}</div></div>')  # fmt: skip


# Contributions -------------------------------------------------------------------------------------


def contributions(page, daily, monthly):
    history = daily
    empty = None if len(daily) > 1 else "The value in units starts on the first valuation day."
    traces = []
    if not empty:
        x = list(daily["date"])
        value = [fmt.rounded(v, 1) for v in daily["value_in_units"]]
        paid = [fmt.rounded(v, 1) for v in daily["contributions_in_units"]]
        # One fill between the two lines: which line is on top shows whether the gap is a gain or a loss.
        traces = [
            {"type": "scatter", "mode": "lines", "x": x, "y": paid, "line": {"width": 0},
             "hoverinfo": "skip", "showlegend": False},
            {"type": "scatter", "mode": "lines", "x": x, "y": value, "fill": "tonexty", "fillcolor": "@gap_fill",
             "line": {"width": 0}, "hoverinfo": "skip", "name": "Gap between value and money paid in", "showlegend": True},
            {"type": "scatter", "mode": "lines", "name": "Contributions paid in", "x": x, "y": paid,
             "line": {"color": "@ink2", "width": 2},
             **_hover([f"{fmt.day_words(d)}<br>Paid in: {fmt.index(p)}" for d, p in zip(x, daily["contributions_in_units"])])},
            {"type": "scatter", "mode": "lines+markers" if len(x) < 4 else "lines", "name": "Value of the portfolio",
             "x": x, "y": value, "line": {"color": "@accent", "width": 2}, "marker": {"size": 8, "color": "@accent"},
             **_hover([f"{fmt.day_words(d)}<br>Value: {fmt.index(v)}" for d, v in zip(x, daily["value_in_units"])])},
        ]  # fmt: skip
    wide, narrow = _date_axes(daily["date"])
    # From zero, so that the gap between the value and the money paid in is drawn to scale.
    layout = {"showlegend": True, "legend": {"traceorder": "reversed"},
              "yaxis": {"title": {"text": "Units of the starting amount"}, "rangemode": "tozero"}, **wide}  # fmt: skip
    rows = [[_start_label(r["date"], i), fmt.index(r["contributions_in_units"]), fmt.index(r["value_in_units"])]
            for i, (_, r) in enumerate(daily.iterrows())]  # fmt: skip
    table = _table(["Date", "Paid in", "Value"], rows, numeric=("Paid in", "Value"))
    page.add("contributions", _card("c9", "Money paid in and the value of the portfolio, in units of the starting amount",
             _asof(daily["date"].iloc[-1], "The starting amount is 100 units and each top-up is 5"),
             "outputs/portfolio_daily.csv", table=None if empty else table, height=320, empty=empty),
             None if empty else {"id": "c9", "traces": traces, "layout": layout, "layout_narrow": narrow})  # fmt: skip

    empty = None if len(monthly) else "The first month starts with the first valuation day."
    rows = [[fmt.month_short(r["month"]) + ("" if r["complete"] == "yes" else " (to date)"), fmt.pct(r["market_effect"], True),
             fmt.pct(r["contribution_effect"], True)] for _, r in monthly.iterrows()] if len(monthly) else []  # fmt: skip
    table = _table(["Month", "Market effect", "Contribution"], rows, numeric=("Market effect", "Contribution"))
    chart_a = chart_b = None
    if not empty:
        m = [_month_tick(x) for x in monthly["month"]]
        months_shown = [-0.5, max(len(m), 6) - 0.5]
        chart_a = {"id": "c10a", "traces": [{"type": "bar", "name": "Market effect", "x": m, "width": 0.45,
                   "y": [fmt.rounded(v * 100, 1) for v in monthly["market_effect"]],
                   "marker": {"color": "@accent"},
                   **_hover([f"{fmt.month_words(a)}<br>Market effect {fmt.pct(v, True)}" for a, v in zip(monthly["month"], monthly["market_effect"])])}],
                   "layout": {"yaxis": {"title": {"text": "Market effect, per cent"}, "zeroline": True},
                              "xaxis": {"type": "category", "range": months_shown}, "shapes": [_hline(0, "@ink")]}}  # fmt: skip
        chart_b = {"id": "c10b", "traces": [{"type": "bar", "name": "Contribution", "x": m, "width": 0.45,
                   "y": [fmt.rounded(v * 100, 1) for v in monthly["contribution_effect"]], "marker": {"color": "@ink2"},
                   **_hover([f"{fmt.month_words(a)}<br>Contribution {fmt.pct(v, True)}" for a, v in zip(monthly["month"], monthly["contribution_effect"])])}],
                   "layout": {"yaxis": {"title": {"text": "Contribution, per cent"}}, "xaxis": {"type": "category",
                              "title": {"text": "Month"}, "range": months_shown}}}  # fmt: skip
    body = "" if empty else ('<div class="plot" id="c10a" style="height:200px" role="img" aria-label="Market effect by month"></div>'
                             '<div class="plot" id="c10b" style="height:200px" role="img" aria-label="Contribution by month"></div>')  # fmt: skip
    block = _card("c10", "Market effect and contribution by month, in per cent of the value at the start of the month",
                  _asof(daily["date"].iloc[-1]), "outputs/metrics_monthly.csv", plot=False, table=table, empty=empty,
                  kind="figure")
    block = block.replace('<p class="source">', body + '<p class="source">', 1)
    page.add("contributions", block, chart_a)
    if chart_b:
        chart_b["view"] = "contributions"
        page.charts.append(chart_b)


# Look-through --------------------------------------------------------------------------------------


def _bars(cid, frame, label, role, title, asof, source, page, view, note=None, share_col="share_of_portfolio",
          sleeve=True, sort=True, rounding=False):
    frame = frame.copy()
    names = list(frame[label])
    values = list(frame[share_col])
    hover = []
    for _, r in frame.iterrows():
        text = f"{r[label]}: {fmt.pct(r[share_col])} of the portfolio"
        if sleeve and "share_of_sleeve" in frame:
            text += f"<br>{fmt.pct(r['share_of_sleeve'])} of the sleeve"
        hover.append(text)
    traces = [{"type": "bar", "orientation": "h", "y": names, "x": [fmt.rounded(v * 100, 1) for v in values],
               "marker": {"color": role}, "text": [fmt.pct(v) for v in values], "textposition": "outside",
               "cliponaxis": False, "textfont": {"color": "@ink2", "size": 11}, **_hover(hover)}]  # fmt: skip
    height = 60 + 26 * len(names)
    layout = {"yaxis": {"autorange": "reversed", "showline": False, "ticks": ""},
              "xaxis": {"title": {"text": "Per cent of the portfolio"}, "rangemode": "tozero"},
              "margin": {"r": 48}, "bargap": 0.45}  # fmt: skip
    cols = [label.capitalize(), "Share of the portfolio"] + (["Share of the sleeve"] if sleeve and "share_of_sleeve" in frame else [])
    rows = [[r[label], fmt.pct(r[share_col])] + ([fmt.pct(r["share_of_sleeve"])] if len(cols) == 3 else [])
            for _, r in frame.iterrows()]  # fmt: skip
    table = _table(cols, rows, numeric=tuple(cols[1:]), rounding=rounding)
    # On a phone the names take most of the width, so the value axis takes fewer ticks and they stay level.
    page.add(view, _card(cid, title, asof, source, table=table, note=note, height=height),
             {"id": cid, "traces": traces, "layout": layout, "layout_narrow": {"xaxis": {"nticks": 4}}})


def lookthrough(page, out):
    def asof(frame):
        r = frame.iloc[0]
        return f"Holdings as of {fmt.day_words(r['holdings_as_of'])}, sleeve weights as of {fmt.day_words(r['weights_as_of'])}"

    held = pd.read_csv(config.METHOD_DIR / "selection_tracking_difference.csv")
    held = held[held["held"] == "yes"].drop_duplicates("sleeve").set_index("sleeve")["fund"]
    markets = list(pd.read_csv(config.METHOD_DIR / "funds_held.csv")["country"])
    weights = out["allocation_now.csv"].iloc[0]
    page.add("lookthrough", _section("Equity sleeve", "lookthrough-equity", tone="equity",
             sub=f"{held['equity']}, {fmt.pct(weights['weight_equity'])} of the portfolio"))  # fmt: skip
    region, country, sector = out["lookthrough_equity_region.csv"], out["lookthrough_equity_country.csv"], out["lookthrough_equity_sector.csv"]
    _bars("c11a", region, "region", "@equity", "Equity by region", asof(region),
          "outputs/lookthrough_equity_region.csv", page, "lookthrough",
          note="Regions follow MSCI's market classification (method/msci_regions.csv).", rounding=True)
    _bars("c11b", country, "country", "@equity", "Equity by country: the ten largest", asof(country),
          "outputs/lookthrough_equity_country.csv", page, "lookthrough",
          note=f"Country is the issuer's location as iShares reports it. {NUMBER_WORD[len(markets)]} of the fund's holdings are iShares "
               f"ETFs that each hold one market ({_and(markets)}), and each is counted under that market.")
    _bars("c12", sector, "sector", "@equity", "Equity by sector", asof(sector), "outputs/lookthrough_equity_sector.csv",
          page, "lookthrough", note="GICS sectors as iShares reports them. The single-market ETFs held by the fund have no single sector.",
          rounding=True)
    top = out["lookthrough_top10.csv"]
    total = top["share_of_portfolio"].sum()
    _bars("c14", top, "company", "@equity", f"The ten largest companies: {fmt.pct(total)} of the portfolio", asof(top),
          "outputs/lookthrough_top10.csv", page, "lookthrough",
          note="Share classes of one company are summed (method/companies.csv).")
    page.add("lookthrough", _section("Bond sleeve", "lookthrough-bonds", tone="bonds",
             sub=f"{held['bonds']}, {fmt.pct(weights['weight_bonds'])} of the portfolio"))  # fmt: skip
    bonds = out["lookthrough_bonds_country.csv"]
    _bars("c15", bonds, "country", "@bonds", "Bonds by issuing country", asof(bonds),
          "outputs/lookthrough_bonds_country.csv", page, "lookthrough", rounding=True)
    # Chart 16: maturity ladder with the duration tiles.
    mat = out["lookthrough_bonds_maturity.csv"]
    dur = out["lookthrough_bonds_duration.csv"].iloc[0]
    labels = list(mat["maturity"])
    ranges = [m for m in labels if m != "Cash and derivatives"]
    short = [m.replace(" years", "").replace(" year", "").replace("Cash and derivatives", "Cash") for m in labels]
    colors = ["@bonds"] * len(ranges) + (["@muted"] if len(labels) > len(ranges) else [])
    traces = [{"type": "bar", "x": short, "y": [fmt.rounded(v * 100, 1) for v in mat["share_of_sleeve"]],
               "marker": {"color": colors}, "text": [fmt.pct(v) for v in mat["share_of_sleeve"]], "textposition": "outside",
               "cliponaxis": False, "textfont": {"color": "@ink2", "size": 11},
               **_hover([f"{m}: {fmt.pct(s)} of the sleeve<br>{fmt.pct(p)} of the portfolio" for m, s, p in
                         zip(labels, mat["share_of_sleeve"], mat["share_of_portfolio"])])}]  # fmt: skip
    layout = {"xaxis": {"type": "category", "title": {"text": "Years to maturity"}, "tickangle": 0},
              "yaxis": {"title": {"text": "Per cent of the bond sleeve"}, "rangemode": "tozero"}, "margin": {"t": 16},
              "bargap": 0.3}
    rows = [[m, fmt.pct(s), fmt.pct(p)] for m, s, p in zip(labels, mat["share_of_sleeve"], mat["share_of_portfolio"])]
    table = _table(["Maturity", "Share of the sleeve", "Share of the portfolio"], rows,
                   numeric=("Share of the sleeve", "Share of the portfolio"), rounding=True)
    tiles = (f'<div class="duo"><div class="tile"><p class="name">Duration of the bond sleeve</p>'
             f'<div class="value">{_esc(fmt.years(dur["duration_years"]))}</div><div class="change">Vanguard factsheet of '
             f'{_esc(fmt.day_words(dur["holdings_as_of"]))}</div></div><div class="tile"><p class="name">Duration contribution to the portfolio</p>'
             f'<div class="value">{_esc(fmt.years(dur["portfolio_duration_years"]))}</div><div class="change">Sleeve weight times duration'
             f'</div></div></div>')  # fmt: skip
    block = _card("c16", "Bonds by maturity, and duration", asof(mat), ["outputs/lookthrough_bonds_maturity.csv",
                  "outputs/lookthrough_bonds_duration.csv"], table=table, height=280,
                  note="Maturities are measured from the holdings' as-of date. Duration is the factsheet's average duration.")
    block = block.replace("</h3>", "</h3>" + tiles, 1)
    page.add("lookthrough", block, {"id": "c16", "traces": traces, "layout": layout})
    rating = out["lookthrough_bonds_rating.csv"]
    labels = list(rating["rating"])
    traces = [{"type": "bar", "x": labels, "y": [fmt.rounded(v * 100, 1) for v in rating["share_of_sleeve"]],
               "marker": {"color": "@bonds"},
               "text": [fmt.pct(v) for v in rating["share_of_sleeve"]], "textposition": "outside", "cliponaxis": False,
               "textfont": {"color": "@ink2", "size": 11},
               **_hover([f"{m}: {fmt.pct(s)} of the sleeve<br>{fmt.pct(p)} of the portfolio" for m, s, p in
                         zip(labels, rating["share_of_sleeve"], rating["share_of_portfolio"])])}]  # fmt: skip
    layout = {"xaxis": {"type": "category", "title": {"text": "Rating"}},
              "yaxis": {"title": {"text": "Per cent of the bond sleeve"}, "rangemode": "tozero"}, "margin": {"t": 16}}
    rows = [[m, fmt.pct(s), fmt.pct(p)] for m, s, p in zip(labels, rating["share_of_sleeve"], rating["share_of_portfolio"])]
    table = _table(["Rating", "Share of the sleeve", "Share of the portfolio"], rows,
                   numeric=("Share of the sleeve", "Share of the portfolio"), rounding=True)
    page.add("lookthrough", _card("c17", "Credit quality of the bond sleeve, as the issuer reports it",
             f"Vanguard factsheet as of {fmt.day_words(rating['holdings_as_of'].iloc[0])}", "outputs/lookthrough_bonds_rating.csv",
             table=table, height=260, note="The factsheet takes the median of the Moody's, Fitch and S&P ratings of each issue."),
             {"id": "c17", "traces": traces, "layout": layout})  # fmt: skip

    # Chart 13: currency exposure of the whole portfolio, each bar split by the sleeve it comes from.
    page.add("lookthrough", _section("Whole portfolio", "lookthrough-portfolio",
             sub="Both sleeves and cash together"))  # fmt: skip
    currency = out["lookthrough_currency.csv"]
    names = list(currency["currency"])
    parts = [("Equity sleeve", "from_equity_sleeve", "@equity"), ("Bond sleeve", "from_bond_sleeve", "@bonds"),
             ("Cash", "from_cash", "@cash")]  # fmt: skip
    traces = []
    for label, column, role in parts:
        if not (currency[column] > 0).any():
            continue
        traces.append({"type": "bar", "orientation": "h", "name": label, "y": names,
                       "x": [fmt.rounded(v * 100, 2) for v in currency[column]],
                       "marker": {"color": role, "line": {"color": "@surface", "width": 2}},
                       **_hover([f"{c}: {fmt.pct(v)} of the portfolio from the {label.lower()}<br>{fmt.pct(t)} in all"
                                 for c, v, t in zip(names, currency[column], currency["share_of_portfolio"])])})  # fmt: skip
    labels = [_label(fmt.rounded(t * 100, 2), c, fmt.pct(t), xshift=6) for c, t in zip(names, currency["share_of_portfolio"])]
    layout = {"barmode": "stack", "showlegend": True, "legend": {"traceorder": "normal"}, "bargap": 0.45,
              "yaxis": {"autorange": "reversed", "showline": False, "ticks": "", "type": "category"},
              "xaxis": {"title": {"text": "Per cent of the portfolio"}, "rangemode": "tozero"},
              "annotations": labels, "margin": {"r": 48}}  # fmt: skip
    rows = [[r["currency"], fmt.pct(r["share_of_portfolio"]), fmt.pct(r["from_equity_sleeve"]),
             fmt.pct(r["from_bond_sleeve"]), fmt.pct(r["from_cash"])] for _, r in currency.iterrows()]  # fmt: skip
    table = _table(["Currency", "Share of the portfolio", "From the equity sleeve", "From the bond sleeve", "From cash"],
                   rows, numeric=("Share of the portfolio", "From the equity sleeve", "From the bond sleeve", "From cash"),
                   rounding=True)
    note = ("Each holding counts in the currency of its market, as the issuers report it, so buying the equity ETF's "
            "US dollar share class in euro on Xetra does not change the exposure. Currencies are named until the rest "
            "is below 10 per cent of the portfolio.")  # fmt: skip
    page.add("lookthrough", _card("c13", "Currency exposure, by sleeve", asof(currency),
             "outputs/lookthrough_currency.csv", table=table, note=note, height=80 + 30 * len(names), wide=True),
             {"id": "c13", "traces": traces, "layout": layout})  # fmt: skip


# Risk of the whole portfolio ------------------------------------------------------------------------

# Chart 30's column labels: two lines on a desktop, short codes on a phone, both level (G6).
COLUMN_LABEL = {"North America": "North<br>America", "Europe and Middle East": "Europe and<br>Middle East", "Pacific": "Pacific",
                "Emerging markets": "Emerging<br>markets", "Bonds, short": "Bonds,<br>short", "Bonds, medium": "Bonds,<br>medium",
                "Bonds, long": "Bonds,<br>long"}  # fmt: skip
COLUMN_CODE = {"North America": "NAm", "Europe and Middle East": "Eur", "Pacific": "Pac", "Emerging markets": "EM",
               "Bonds, short": "Sh", "Bonds, medium": "Med", "Bonds, long": "Lg"}  # fmt: skip
SHORT_COMPONENT = {"North America": "N. America", "Europe and Middle East": "Europe, ME", "Pacific": "Pacific",
                   "Emerging markets": "Emerging", "Bonds, short": "Short", "Bonds, medium": "Medium",
                   "Bonds, long": "Long", "Cash": "Cash"}  # fmt: skip
STUDY_URL = SITE_URL + "projects/optimal-vs-naive-diversification/"
STUDY_NAME = "Optimal versus naive diversification"
RISK_STUDY_URL = PROJECTS_URL + "risk-models-for-index-tracking/"
RISK_STUDY_NAME = "Which risk model for an index mandate?"


def _window_text(summary) -> str:
    return f"the 120 months from {_month_name(summary['window_start'])} to {_month_name(summary['window_end'])}"


# The estimated tracking error against the benchmark (risk.py), beside the estimated volatility.
TRACKING_NOTE = (
    "The estimated tracking error is the standard deviation of the portfolio's return less the benchmark's over a year "
    "that the components' covariance implies for today's active weights, the tracking-error volatility of Jorion "
    "(2003).\u2e28note:jorion_2003\u2e29 It covers the split between equity and bonds and the portfolio's cash. In the "
    "month in which a change of the target weights under rule 11 applies, the estimate is against the new target "
    "weights from the cycle day, while the index blend takes them at the month end. Inside "
    "each sleeve the benchmark's shares of the components are taken as the fund's, so the figure leaves out the two "
    "funds' own tracking of their indices, and it leaves out all costs. It is no limit, and under rule 8 it is never a "
    "reason for a trade.")
TRACKING_STUDY = (
    "{study} has the same measure as its objective: a constrained optimiser keeps a portfolio of French's 49 industries "
    "close to its benchmark, and each of six covariance estimators forecasts less tracking error than its portfolio "
    "realises, the realised active return being 22 to 39 per cent more volatile than forecast for the five estimators "
    "built from daily returns and 61 per cent for the sample covariance of 120 monthly returns.\u2e28note:"
    "risk_models_study\u2e29 Here the rules set the weights, so nothing has searched for the weights that make the estimate small. The realised "
    "tracking error against the benchmark appears from the sixth month end, with the number of monthly differences it "
    "rests on. It also holds the two funds' tracking of their indices and their costs, which the estimate leaves out, so "
    "the two figures stand side by side and neither tests the other.")


def _basis_points(x) -> str:
    """An estimated or realised tracking error against the benchmark, or a value at risk of the active return, in
    whole basis points, unsigned."""
    return str(int(round(float(x) * 1e4)))


def _has(summary, key) -> bool:
    return key in summary and pd.notna(summary[key])


def _tracking_tile(summary) -> list:
    """The tile of the estimated tracking error against the benchmark, with the value at risk of the active return
    on its line, and the realised tracking error against the benchmark beside it once it exists. No tile while the
    summary has no estimate."""
    if not _has(summary, "estimated_tracking_error"):
        return []
    line = (f"A year, against the benchmark, at the weights of {fmt.day_words(summary['weights_as_of'])}. Value at risk "
            f"of the active return over one month: {_basis_points(summary['value_at_risk_active_normal'])} basis points "
            f"normal, {_basis_points(summary['value_at_risk_active_historical'])} historical")  # fmt: skip
    if _has(summary, "realised_tracking_error"):
        line += (f". Realised {_basis_points(summary['realised_tracking_error'])} basis points a year, on "
                 f"{int(summary['realised_tracking_error_months'])} monthly differences")  # fmt: skip
    return [("Estimated tracking error", f"{_basis_points(summary['estimated_tracking_error'])} bp", line)]


def _tracking_notes(summary) -> str:
    """The note under the tiles on the estimated tracking error against the benchmark: what it is and leaves out, how far it moves within a
    month, the band's edge and the value at risk of the active return; then the study that has the same measure."""
    if not _has(summary, "estimated_tracking_error"):
        return ""
    parts = [TRACKING_NOTE]
    if _has(summary, "tracking_error_highest"):
        waiting = str(summary.get("tracking_error_highest_top_up_waiting", "")) == "yes"
        # The figure for a past day is computed at today's covariance, so the sentence is in the present tense.
        parts.append(f"The figure moves within a month. At the weights of "
                     f"{fmt.day_words(str(summary['tracking_error_highest_day'])[:10])}, "
                     f"{float(summary['tracking_error_highest_equity']) * 100:.1f} per cent in equity and "
                     f"{float(summary['tracking_error_highest_cash']) * 100:.1f} in cash"
                     + (" with the top-up waiting for the cycle day" if waiting else "")
                     + f", it is {_basis_points(summary['tracking_error_highest'])} basis points, the highest of any day "
                     "since the first purchase.")  # fmt: skip
    low, high = rule_11.current_band()
    parts.append(f"The estimated tracking error against the benchmark at either end of the band, fully invested, is "
                 f"{_basis_points(summary['tracking_error_band_edge'])} basis points a year, at {round(high * 100)}/"
                 f"{round((1 - high) * 100)} or {round(low * 100)}/{round((1 - low) * 100)}.")  # fmt: skip
    parts.append("The value at risk of the active return is the loss against the benchmark over one month at 95 per "
                 "cent: 1.645 times the monthly figure, and the sixth worst of the 120 months at today's active weights.")
    study = TRACKING_STUDY.split("{study}")
    linked = (f'{_esc(study[0])}<a href="{_esc(RISK_STUDY_URL)}">{_esc(RISK_STUDY_NAME)}</a>{_esc(study[1])}')
    return f'<p class="tilenote">{_esc(" ".join(parts))}</p><p class="tilenote">{linked}</p>'


def _realised_tracking_text(summary) -> str:
    """The benchmark pane's line on the realised tracking error against the benchmark: the figure and its count from the sixth month end,
    and until then the month it appears."""
    bench = summary.loc["benchmark"] if "benchmark" in summary.index else None
    definition = "the standard deviation of the monthly active returns, times the square root of 12"
    if bench is not None and pd.notna(bench["tracking_error"]):
        return (f"The realised tracking error against the benchmark is {_basis_points(bench['tracking_error'])} basis "
                f"points a year, on {int(bench['periods'])} monthly differences: {definition}.")
    months = comparisons_module.BENCHMARK_MONTH_ENDS
    start = bench["first_day"] if bench is not None and isinstance(bench["first_day"], str) else None
    when = (f"the sixth month end, {_month_name(str(pd.Period(start[:7], 'M') + months - 1))}," if start
            else "the sixth month end,")
    return (f"The realised tracking error against the benchmark, {definition}, appears from {when} on "
            f"{NUMBER_WORD[months - 1].lower()} monthly differences.")


def _risk_tiles(page, summary, boot, weight_equity, monthly):
    """Item 3: the estimated volatility, the estimated worst fall at the nearest split, and from month 12 the
    forecast's calibration."""
    split_weight = round(weight_equity * 20) / 20
    split = f"{round(split_weight * 100)}/{round((1 - split_weight) * 100)}"
    row = boot[(boot["horizon_years"] == 10) & (boot["block_months"] == 12) & (boot["split"] == split)]
    fall = (fmt.pct(row["median_worst_fall"].iloc[0]), fmt.pct(row["p95_worst_fall"].iloc[0])) if len(row) else ("n/a", "n/a")
    months = int(summary["calibration_months"]) if pd.notna(summary["calibration_months"]) else 0
    if pd.notna(summary["calibration"]):
        calibration = (f"{summary['calibration']:.2f}",
                       f"Over {months} months. Realised volatility {fmt.pct(summary['realised_volatility_12m'])} over the last 12")
    else:
        calibration = ("n/a", "From the October 2027 month end, when twelve months of returns exist, with the realised volatility")
    tiles = [("Estimated volatility", fmt.pct(summary["estimated_volatility"]),
              f"A year, at the look-through weights of {fmt.day_words(summary['weights_as_of'])}, on {_window_text(summary)}"),
             *_tracking_tile(summary),
             ("Estimated worst fall over ten years", fall[0],
              f"Median of the bootstrap at {split}, the split nearest the equity weight of {fmt.day_words(summary['weights_as_of'])}, "
              f"on the returns from February 1999 to December 2025. 95th percentile {fall[1]}"),
             ("The forecast's calibration", *calibration)]  # fmt: skip
    tile_html = "".join(f'<div class="tile"><p class="name">{_esc(n)}</p><div class="value">{_esc(v)}</div>'
                        f'<div class="change">{_esc(c)}</div></div>' for n, v, c in tiles)  # fmt: skip
    line = ("The forecast's calibration is the standard deviation, over the months, of each month's return divided by the "
            "monthly volatility estimated at the end of the month before. 1 means the estimates matched the returns, and "
            "above 1 that they were too low. Every estimate is kept as first written, in outputs/ex_ante_risk.csv.")  # fmt: skip
    if _has(summary, "bond_groups_duration"):
        line += (f" The three maturity groups, each a zero-coupon bond at its midpoint, give the bond sleeve a duration "
                 f"of {float(summary['bond_groups_duration']):.1f} years at their weights, against the "
                 f"{float(summary['bond_reported_duration']):.1f} years of the fund's factsheet. With each group's returns "
                 f"scaled to {float(summary['bond_reported_duration']):.1f} years the estimated volatility is "
                 f"{fmt.pct(summary['estimated_volatility_reported_duration'])} a year instead of "
                 f"{fmt.pct(summary['estimated_volatility'])}, and from the November 2026 month end "
                 "outputs/ex_ante_risk.csv keeps that figure in a second column. The estimate above stays as the method "
                 "sets it.")  # fmt: skip
    size = "four" if len(tiles) == 4 else "three"
    page.add("risk", f'<div class="wide"><div class="tiles {size}">{tile_html}</div><p class="tilenote">{_esc(line)}</p>'
             + _tracking_notes(summary)
             + _source_line("risk-tiles", ("outputs/risk_summary.csv", "mandate/simulation_bootstrap.csv"),
                            "Estimated on index returns, at today's weights, and not the record. ") + '</div>')  # fmt: skip


def _tail_tiles(page, summary):
    """One-month value at risk and expected shortfall at 95 per cent, historical beside normal, and from month 12
    the months beyond the value at risk set at the month end before."""
    months = int(summary["months_with_value_at_risk"]) if pd.notna(summary.get("months_with_value_at_risk")) else 0
    if months >= risk_module.CALIBRATION_FROM:
        beyond = int(summary["months_beyond_value_at_risk"])
        count = f"{beyond} of {months} months beyond it, against {months * risk_module.TAIL:.1f} expected"
    else:
        count = "Months beyond it counted from October 2027"
    monthly = fmt.pct(summary["estimated_volatility"] / 12**0.5)
    tiles = [("Value at risk, historical", fmt.pct(summary["value_at_risk_historical"]), f"The sixth worst of 120 months. {count}"),
             ("Expected shortfall, historical", fmt.pct(summary["expected_shortfall_historical"]), "The mean loss of those six months"),
             ("Value at risk, normal", fmt.pct(summary["value_at_risk_normal"]), f"1.645 times the monthly volatility of {monthly}"),
             ("Expected shortfall, normal", fmt.pct(summary["expected_shortfall_normal"]), "The normal mean loss beyond that point")]  # fmt: skip
    tile_html = "".join(f'<div class="tile"><p class="name">{_esc(n)}</p><div class="value">{_esc(v)}</div>'
                        f'<div class="change">{_esc(c)}</div></div>' for n, v, c in tiles)  # fmt: skip
    line = (f"Losses over one month at 95 per cent, at the look-through weights of {fmt.day_words(summary['weights_as_of'])}, "
            f"on {_window_text(summary)}. The historical value at risk is the sixth worst of the 120 months and the expected "
            "shortfall the mean of those six. The normal figures, with zero mean, are 1.645 times the monthly volatility and "
            f"the normal tail mean. The window holds 2020 and 2022 and neither 2008 nor 2000 to 2003, which {_ref('stress')} "
            "holds. Not a limit, and never a reason to sell, under rule 8, since the mandate binds on the worst fall over "
            "years. Each month end's value at risk is kept as first written, in outputs/ex_ante_risk.csv, and twelve months "
            "give the count of months beyond it almost no power. It starts to say something at about sixty.")  # fmt: skip
    page.add("risk", f'<div class="wide"><div class="tiles four">{tile_html}</div><p class="tilenote">{_esc(line)}</p>'
             + _source_line("risk-tail", ("outputs/risk_summary.csv", "outputs/ex_ante_risk.csv"),
                            "Estimated on index returns, at today's weights, and not the record. ") + '</div>')  # fmt: skip


MSCI_EUROPE_MIDDLE_EAST_FROM = pd.Period("2010-05", "M")  # the first month-end level of the index in MSCI's tool


def _correlation_heatmap(page, components, pairs, summary):
    names = [c for c in components["component"] if c != "Cash"]
    matrix = pairs.pivot(index="component_a", columns="component_b", values="correlation").loc[names, names]
    z = [[fmt.rounded(matrix.loc[a, b], 4) for b in names] for a in names]
    text = [[fmt.loading(matrix.loc[a, b]) for b in names] for a in names]
    trace = {"type": "heatmap", "x": names, "y": names, "z": z, "text": text, "texttemplate": "%{text}", "zmin": -1, "zmax": 1,
             "colorscale": [[0, "@diverging_negative"], [0.5, "@diverging_mid"], [1, "@diverging_positive"]],
             "colorbar": {"title": {"text": "Correlation", "side": "right"}, "thickness": 12, "len": 0.9, "tickvals": [-1, -0.5, 0, 0.5, 1]},
             "xgap": 2, "ygap": 2, "customdata": [[f"{a} and {b}: {t}" for b, t in zip(names, r)] for a, r in zip(names, text)],
             "hovertemplate": "%{customdata}<extra></extra>"}  # fmt: skip
    layout = {"xaxis": {"type": "category", "showline": False, "ticks": "", "tickangle": 0, "showgrid": False,
                        "tickmode": "array", "tickvals": names, "ticktext": [COLUMN_LABEL.get(n, n) for n in names]},
              "yaxis": {"type": "category", "autorange": "reversed", "showline": False, "ticks": "", "showgrid": False},
              "margin": {"t": 8}}  # fmt: skip
    short = [SHORT_COMPONENT.get(n, n) for n in names]
    narrow = {"xaxis": {"tickmode": "array", "tickvals": names, "ticktext": [COLUMN_CODE.get(n, n) for n in names], "tickangle": 0},
              "yaxis": {"tickmode": "array", "tickvals": names, "ticktext": short}}  # fmt: skip
    rows = [[r["component"], fmt.pct(r["weight"]), fmt.pct(r["estimated_volatility"]), r["series"]]
            for _, r in components.iterrows()]  # fmt: skip
    table = _table(["Component", "Weight", "Volatility, a year", "Series"], rows, numeric=("Weight", "Volatility, a year"),
                   rounding=True)
    israel = fmt.pct(summary["israel_share_of_portfolio"])
    # MSCI's index of Europe and the Middle East (code 144115) has month-end levels from May 2010 in the public tool
    # the program reads, so the region takes MSCI Europe wherever its history is needed before then.
    before = ([f"the earlier window in {_month_name(summary['earlier_window_start'])}"]
              if pd.Period(str(summary["earlier_window_start"]), "M") < MSCI_EUROPE_MIDDLE_EAST_FROM else [])
    before.append("the episode of 2007 to 2009")
    note = (f"Monthly returns in euro over {_window_text(summary)}. The equity regions are MSCI's regional indices, net total "
            "return. MSCI publishes an index of Europe and the Middle East, but its month-end levels in MSCI's public tool "
            f"begin in May 2010, after the start of {' and of '.join(before)}, so that region is priced by MSCI Europe, "
            f"and Israel, {israel} of the portfolio, goes with it. Each maturity group is a zero-coupon euro area government "
            "bond at the group's midpoint, priced from the ECB's curve as the allocation test prices its seven-year bond: "
            "short 1 to 5 years at 3, medium 5 to 10 years at 7.5, and long over 10 years at 20. Cash has no return and no "
            "correlation.")  # fmt: skip
    block = _card("c30", "Correlation of the components' monthly returns", f"Window {_month_name(summary['window_start'])} to {_month_name(summary['window_end'])}",
                  ["outputs/risk_correlation.csv", "outputs/risk_components.csv"], note=note, wide=True, height=420,
                  anchor="lookthrough-risk")  # fmt: skip
    block = block.replace('<p class="note">', table + '<p class="note">', 1)
    page.add("risk", block, {"id": "c30", "traces": [trace], "layout": layout, "layout_narrow": narrow})


def _risk_contributions(page, components, summary):
    order = components.sort_values("risk_contribution", ascending=False, kind="stable")
    order = pd.concat([order[order["component"] != "Cash"], order[order["component"] == "Cash"]])
    names = list(order["component"])
    traces = [{"type": "bar", "orientation": "h", "name": "Weight", "y": names, "x": [fmt.rounded(v * 100, 2) for v in order["weight"]],
               "marker": {"color": "@weight_bar"}, **_hover([f"{n}: weight {fmt.pct(v)}" for n, v in zip(names, order["weight"])])},
              {"type": "bar", "orientation": "h", "name": "Share of the estimated variance", "y": names,
               "x": [fmt.rounded(v * 100, 2) for v in order["risk_contribution"]], "marker": {"color": "@accent"},
               **_hover([f"{n}: {fmt.pct(v)} of the estimated variance" for n, v in zip(names, order["risk_contribution"])])}]  # fmt: skip
    layout = {"barmode": "group", "showlegend": True, "legend": {"traceorder": "normal"}, "bargap": 0.3,
              "yaxis": {"autorange": "reversed", "type": "category", "showline": False, "ticks": ""},
              "xaxis": {"title": {"text": "Per cent, each set summing to 100"}, "zeroline": True},
              "shapes": [_vline(0, "@ink")]}  # fmt: skip
    narrow = {"yaxis": {"tickmode": "array", "tickvals": names, "ticktext": [SHORT_COMPONENT.get(n, n) for n in names]}}
    rows = [[r["component"], fmt.pct(r["weight"]), fmt.pct(r["risk_contribution"])] for _, r in order.iterrows()]
    rows.append(["Sum", fmt.pct(order["weight"].sum()), fmt.pct(order["risk_contribution"].sum())])
    table = _table(["Component", "Weight", "Share of the estimated variance"], rows, numeric=("Weight", "Share of the estimated variance"),
                   rounding=True)
    equity = order[order["sleeve"] == "equity"]
    bonds = order[order["sleeve"] == "bonds"]
    note = (f"Each component's share is its weight times its covariance with the portfolio, over the portfolio's estimated "
            f"variance, on {_window_text(summary)}. The equity regions carry {fmt.pct(equity['risk_contribution'].sum())} of "
            f"the estimated variance against {fmt.pct(equity['weight'].sum())} of the weight, and the maturity groups "
            f"{fmt.pct(bonds['risk_contribution'].sum())} against {fmt.pct(bonds['weight'].sum())}.")  # fmt: skip
    page.add("risk", _card("c31", "Each component's share of the estimated variance, beside its weight",
             f"Look-through weights of {fmt.day_words(summary['weights_as_of'])}", "outputs/risk_components.csv", table=table, note=note,
             wide=True, height=360), {"id": "c31", "traces": traces, "layout": layout, "layout_narrow": narrow})  # fmt: skip


def _frontier(page, frontiers, summary, components):
    traces = []
    for window, name, role, width in (("earlier", "Frontier of the 120 months before", "@other", 2),
                                      ("current", "Frontier of the window", "@ink2", 2)):  # fmt: skip
        f = frontiers[frontiers["window"] == window]
        traces.append({"type": "scatter", "mode": "lines", "name": name, "x": [fmt.rounded(v * 100, 3) for v in f["estimated_volatility"]],
                       "y": [fmt.rounded(v * 100, 3) for v in f["estimated_return"]], "line": {"color": role, "width": width},
                       **_hover([f"{name}<br>volatility {fmt.pct(v)}, return {fmt.pct(r)}" for v, r in
                                 zip(f["estimated_volatility"], f["estimated_return"])])})  # fmt: skip
    traces.append({"type": "scatter", "mode": "markers", "name": "Minimum-variance portfolio",
                   "x": [fmt.rounded(summary["minimum_variance_volatility"] * 100, 3)],
                   "y": [fmt.rounded(summary["minimum_variance_return"] * 100, 3)],
                   "marker": {"size": 10, "symbol": "circle-open", "color": "@ink2", "line": {"width": 2, "color": "@ink2"}},
                   **_hover([f"Minimum-variance portfolio<br>volatility {fmt.pct(summary['minimum_variance_volatility'])}, "
                             f"return {fmt.pct(summary['minimum_variance_return'])}"])})  # fmt: skip
    traces.append({"type": "scatter", "mode": "markers", "name": "The portfolio, at its look-through weights",
                   "x": [fmt.rounded(summary["estimated_volatility"] * 100, 3)], "y": [fmt.rounded(summary["estimated_return"] * 100, 3)],
                   "marker": {"size": 12, "color": "@accent"},
                   **_hover([f"The portfolio<br>volatility {fmt.pct(summary['estimated_volatility'])}, "
                             f"return {fmt.pct(summary['estimated_return'])}"])})  # fmt: skip
    layout = {"showlegend": True, "legend": {"traceorder": "normal"},
              "xaxis": {"title": {"text": "Estimated volatility, per cent a year"}, "rangemode": "tozero"},
              "yaxis": {"title": {"text": "Estimated return, per cent a year"}}}  # fmt: skip
    current = frontiers[frontiers["window"] == "current"]
    weight_columns = [c for c in current.columns if c.startswith("weight_")]
    labels = [c for c in components["component"] if c != "Cash"]
    rows = [[int(r["point"]) + 1, fmt.pct(r["estimated_return"]), fmt.pct(r["estimated_volatility"])] +
            [fmt.pct(r[c]) for c in weight_columns] for _, r in current.iterrows()]  # fmt: skip
    columns = ["Point", "Return", "Volatility"] + labels
    table = _table(columns, rows, numeric=tuple(columns[1:]), rounding=True)
    note = (f"Estimated on the past returns of {_window_text(summary)}, of which the means are the least reliable input: "
            "long-only portfolios of the components, fully invested, at 25 target returns from the minimum-variance portfolio's "
            "to the highest component mean. The portfolio does not optimise, by its rules, and its point is where its two "
            "cap-weighted ETFs put it. The distance from the curve is how far the cap weights sat from the frontier estimated on this window, "
            f"and the grey curve, the 120 months before it, shows how far the frontier moves between windows. The study "
            f"{STUDY_NAME} finds that sample-based optimisation of this kind does not keep its in-sample advantage out of "
            "sample. The table gives the weights of each point of the window's frontier.")  # fmt: skip
    block = _card("c32", "The efficient frontier of the components, and the portfolio's point",
                  f"The 120 months to {_month_name(summary['earlier_window_end'])}, and to {_month_name(summary['window_end'])}", "outputs/risk_frontier.csv",
                  table=table, note=note, wide=True, height=380)  # fmt: skip
    block = block.replace(f"The study {STUDY_NAME} finds", f'The study <a href="{STUDY_URL}">{STUDY_NAME}</a> finds', 1)
    page.add("risk", block, {"id": "c32", "traces": traces, "layout": layout})


def _stress(page, episodes):
    series = {"the components": "Components", "the allocation test's two series": "Allocation test"}
    rows = [[r["episode"], fmt.pct(r["equity_contribution"], True), fmt.pct(r["bond_contribution"], True),
             fmt.pct(r["total"], True), f"{fmt.month_short(r['from_month_end'])} to {fmt.month_short(r['to_month_end'])}", series.get(r["series"], r["series"])]
            for _, r in episodes.iterrows()]  # fmt: skip
    columns = ["Episode", "Equity", "Bonds", "Total", "Month ends", "Series"]
    table = _table(columns, rows, numeric=("Equity", "Bonds", "Total"), wrap_first=True)
    note = ("Estimated, on index returns, at today's weights, and not the record. Each episode holds today's look-through "
            "weights from the end of its first month to the end of its last, without rebalancing, so the two sleeves' "
            "contributions add up to the total. Month-end values miss falls that reverse within a month. The components' "
            "series start in January 2001 (MSCI) and October 2004 (the ECB curve), so the fall of 2000 to 2003 takes the "
            "allocation test's two series at the sleeve weights.")  # fmt: skip
    page.add("risk", _card("stress", "Today's portfolio in five historical episodes, estimated", "Per cent of the portfolio, by sleeve",
             "outputs/stress.csv", plot=False, kind="table", wide=True, note=note).replace('<p class="note">', table + '<p class="note">', 1))  # fmt: skip


def risk_view(page, out, boot, monthly):
    summary = out.get("risk_summary.csv", pd.DataFrame())
    if not len(summary):
        return
    summary = summary.iloc[0]
    page.add("risk", _group("Risk of the whole portfolio", "lookthrough-risk-section",
             "Estimated on index returns at the look-through weights."))  # fmt: skip
    _risk_tiles(page, summary, boot, out["allocation_now.csv"].iloc[0]["weight_equity"], monthly)
    _tail_tiles(page, summary)
    components = out["risk_components.csv"]
    _correlation_heatmap(page, components, out["risk_correlation.csv"], summary)
    _risk_contributions(page, components, summary)
    _frontier(page, out["risk_frontier.csv"], summary, components)
    _stress(page, out["stress.csv"])


def _cost_of_ownership(page, costs, implementation, monthly, orders, now=None):
    if not len(costs):
        return
    funds = costs[costs["sleeve"] != "portfolio"]
    weighted = costs[costs["sleeve"] == "portfolio"].iloc[0]
    data = implementation.dropna(subset=["implementation_cost_bps"]) if len(implementation) else implementation
    if len(data):
        latest = float(data["implementation_cost_bps"].iloc[-1])
        impl = (f"Beside them, the implementation cost of {_ref('c8')} is {fmt.bps(latest)}, cumulative since "
                f"{fmt.day_words(data['date'].iloc[0])}, positive when the portfolio's value is below reference portfolio A's "
                "and negative when it is above. ")
        against = (orders["price_against_nav"].fillna("").astype(str) if len(orders) and "price_against_nav" in orders
                   else pd.Series(dtype=str))  # fmt: skip
        valued = against[against.isin(["below", "above", "at"])]
        count, below = len(valued), int((valued == "below").sum())
        if round(latest) < 0 and count and below == count:
            which = (f"each of the {NUMBER_WORD.get(count, str(count)).lower()} trades valued so far was" if count > 1
                     else "the one trade valued so far was")  # fmt: skip
            impl += (f"It is negative because {which} executed below its day's net asset value ({_ref('c7')}). A trade "
                     "fills at a price during the day and the net asset value is set at the close, so the gap can go either way. ")
        pending = _after_record(orders, now)
        if pending:
            impl += f"{pending} "
    else:
        impl = f"Beside them, {_ref('c8')} gives the implementation cost from the first trade. "
    line = (f"The two ETFs' ongoing costs, from their key information documents, come to "
            f"{fmt.bps(weighted['ongoing_costs'] * 1e4, False)} a year at the portfolio's weights. Each ETF's ongoing costs "
            f"are its TER plus its transaction costs. {impl}The ongoing costs are taken inside the ETFs' net asset values, "
            f"so {_ref('c8')} does not hold them.")  # fmt: skip
    bp = lambda v: fmt.bps(v * 1e4, False)  # noqa: E731
    rows = [[SHORT_FUND.get(r["isin"], r["fund"]), bp(r["ongoing_costs"]), bp(r["management_fees"]), bp(r["transaction_costs"]),
             fmt.pct(r["weight"]), fmt.day_short(r["document_date"])] for _, r in funds.iterrows()]  # fmt: skip
    # Cash not yet invested carries no ongoing costs. Its row makes the weights add up to the portfolio.
    cash = 1.0 - float(weighted["weight"])
    if cash >= 0.0005:
        rows.append(["Cash", bp(0.0), bp(0.0), bp(0.0), fmt.pct(cash), ""])
    rows.append(["The portfolio", bp(weighted["ongoing_costs"]), bp(weighted["management_fees"]), bp(weighted["transaction_costs"]),
                 fmt.pct(float(weighted["weight"]) + max(cash, 0.0) if cash >= 0.0005 else weighted["weight"]), ""])  # fmt: skip
    columns = ["Fund", "Ongoing costs", "TER", "Transaction", "Weight", "Document of"]
    table = _table(columns, rows, numeric=("Ongoing costs", "TER", "Transaction", "Weight"), wrap_first=True, rounding=True)
    page.add("costs", _card("ownership", "What the portfolio costs a year, in basis points",
             "Ongoing costs of the two ETFs, TER and transaction costs", ["outputs/cost_of_ownership.csv",
             "outputs/implementation_cost.csv"], plot=False, wide=True, note=line, kind="table").replace('<p class="note">', table +
             '<p class="note">', 1))  # fmt: skip


def _attribution(page, attribution, as_of):
    if not len(attribution):
        page.add("factors", _card("attribution", "The difference to the index blend in three parts", _asof(as_of), None,
                 plot=False, wide=True, kind="table", empty="From the October 2027 month end, when twelve months exist, this table splits the "
                 f"difference to the index blend into three parts that sum to it, over the period of {_ref('c20')}: the portfolio "
                 "against reference portfolio A, reference portfolio A against reference portfolio B, and the tracking difference of the two ETFs."))  # fmt: skip
        return
    r = attribution.iloc[0]
    rows = [["The portfolio against reference portfolio A", "The portfolio's return minus reference portfolio A's",
             fmt.pct(r["portfolio_against_reference_a"], True)],
            ["Reference portfolio A against reference portfolio B", "Reference portfolio A's return minus reference portfolio B's", fmt.pct(r["drift_effect"], True)],
            ["Tracking difference, with the day mismatch", "Reference portfolio B's return minus the index blend's",
             fmt.pct(r["tracking_difference"], True)],
            ["The difference to the index blend", "The portfolio's return minus the index blend's", fmt.pct(r["total"], True)]]  # fmt: skip
    table = _table(["Part", "Measured as", "Return, percentage of the start"], rows, numeric=("Return, percentage of the start",))
    page.add("factors", _card("attribution", "The difference to the index blend in three parts",
             f"{_span(r['period_start'], r['period_end'])}, {int(r['months'])} months", "outputs/attribution.csv",
             plot=False, wide=True, kind="table", note="Differences of the returns over the period, so the three parts sum to the total. The "
             f"first part is negative when the portfolio's value is below reference portfolio A's and positive when it is above, "
             f"the opposite sign to the implementation cost of {_ref('c8')}.").replace('<p class="note">', table + '<p class="note">', 1))  # fmt: skip


# Factor exposures ----------------------------------------------------------------------------------


def factor_view(page, loadings, rolling, as_of):
    weekly = loadings[loadings["method"] == "weekly"].set_index("factor").loc[list(config.FACTORS)]
    daily = loadings[loadings["method"] != "weekly"].set_index("factor").loc[list(config.FACTORS)]
    names = [config.FACTOR_NAME[f] for f in config.FACTORS]
    traces = []
    for f, name in zip(config.FACTORS, names):
        r = weekly.loc[f]
        traces.append({"type": "scatter", "mode": "markers", "name": name, "y": [name], "x": [fmt.rounded(r["loading"], 2)],
                       "marker": {"size": 10, "color": FACTOR_ROLE[f]},
                       "error_x": {"type": "data", "symmetric": False,
                                   "array": [fmt.rounded(r["upper"], 2) - fmt.rounded(r["loading"], 2)],
                                   "arrayminus": [fmt.rounded(r["loading"], 2) - fmt.rounded(r["lower"], 2)],
                                   "color": FACTOR_ROLE[f], "thickness": 2, "width": 0},
                       **_hover([f"{name}: {fmt.loading(r['loading'])}<br>two standard errors: {fmt.loading(r['lower'])} "
                                 f"to {fmt.loading(r['upper'])}"])})  # fmt: skip
    first = weekly.iloc[0]
    layout = {"yaxis": {"autorange": "reversed", "type": "category", "showline": False},
              "xaxis": {"title": {"text": "Loading, with two standard errors"}, "zeroline": False},
              "shapes": [_vline(0, "@ink")]}  # fmt: skip
    rows = []
    for f, name in zip(config.FACTORS, names):
        w, d = weekly.loc[f], daily.loc[f]
        rows.append([name, fmt.loading(w["loading"]), fmt.loading(w["standard_error"]), fmt.loading(d["loading"]),
                     fmt.loading(d["standard_error"])])
    rows.append(["Intercept, per period", fmt.loading(first["intercept"] * 100) + "%",
                 "", fmt.loading(daily.iloc[0]["intercept"] * 100) + "%", ""])  # fmt: skip
    rows.append(["R squared", fmt.loading(first["r_squared"]), "", fmt.loading(daily.iloc[0]["r_squared"]), ""])
    rows.append(["Observations", fmt.count(first["observations"]), "", fmt.count(daily.iloc[0]["observations"]), ""])
    rows.append(["Newey-West lag", fmt.count(first["newey_west_lag"]), "", fmt.count(daily.iloc[0]["newey_west_lag"]), ""])
    table = _table(["Factor", "Weekly loading", "Weekly s.e.", "Daily, with the previous day", "Daily s.e."], rows,
                   numeric=("Weekly loading", "Weekly s.e.", "Daily, with the previous day", "Daily s.e."))  # fmt: skip
    asof = (f"Weekly returns, Wednesday to Wednesday to avoid week-start and week-end effects, "
            f"{_span(first['window_start'], first['window_end'])}, {int(first['observations'])} weeks")  # fmt: skip
    note = ("The regression uses the ETF's net asset value in US dollars and Kenneth French's developed-market factors, "
            "also in US dollars, so no exchange rate enters it. Standard errors are Newey-West. The table adds a daily "
            "estimate as a check, with each factor's return of the same day and of the previous day (Dimson's "
            "correction): the fund's valuation point and the timing of French's daily returns may not coincide day by "
            "day, which would bias loadings estimated on same-day returns. The bond sleeve is not regressed on equity "
            "factors.")  # fmt: skip
    page.add("factors", _card("c18", "Factor loadings of the equity ETF", asof, "outputs/factor_loadings.csv",
             table=table, note=note, height=300, wide=True), {"id": "c18", "traces": traces, "layout": layout})  # fmt: skip

    blocks = []
    rows = []
    others = rolling[rolling["factor"] != "Mkt-RF"]["loading"]
    pad = 0.05 * (others.max() - others.min()) if len(others) else 0.0
    shared = [fmt.rounded(min(others.min(), 0) - pad, 2), fmt.rounded(max(others.max(), 0) + pad, 2)] if len(others) else None
    for f, name in zip(config.FACTORS, names):
        data = rolling[rolling["factor"] == f]
        cid = f"c19_{f.replace('-', '')}"
        blocks.append(f'<div><p class="label">{_esc(name)}</p><div class="plot" id="{cid}" style="height:170px" '
                      f'role="img" aria-label="Rolling {_esc(name)} loading"></div></div>')  # fmt: skip
        traces = [{"type": "scatter", "mode": "lines", "name": name, "x": list(data["window_end"]),
                   "y": [fmt.rounded(v, 2) for v in data["loading"]], "line": {"color": FACTOR_ROLE[f], "width": 2},
                   **_hover([f"{fmt.month_words(d)}<br>{name}: {fmt.loading(v)}" for d, v in
                             zip(data["window_end"], data["loading"])])}]  # fmt: skip
        yaxis = {"zeroline": False} if f == "Mkt-RF" else {"zeroline": False, "range": shared}
        layout = {"xaxis": {"type": "date", "tickformat": "%Y", "hoverformat": "%B %Y"}, "yaxis": yaxis,
                  "shapes": [_hline(0, "@ink")] if f != "Mkt-RF" else [], "margin": {"t": 4, "b": 4}}  # fmt: skip
        page.charts.append({"id": cid, "view": "factors", "traces": traces, "layout": layout})
    wide = rolling.pivot(index="window_end", columns="factor", values="loading")[list(config.FACTORS)]
    rows = [[fmt.month_short(d)] + [fmt.loading(v) for v in r] for d, r in wide.iterrows()]
    table = _table(["Window end"] + names, rows, numeric=tuple(names))
    block = _card("c19", "Rolling loadings: 36-month windows of weekly returns, stepped at each month end",
                  f"Windows ending {fmt.month_words(rolling['window_end'].min())} to {fmt.month_words(rolling['window_end'].max())}. "
                  "The five panels after the market share one scale",
                  "outputs/factor_rolling.csv", plot=False, table=table, wide=True, kind="figure")
    block = block.replace('<p class="source">', f'<div class="multiples">{"".join(blocks)}</div><p class="source">', 1)
    page.add("factors", block)
    page.add("factors", _card("c20", "Where the difference to the index blend came from",
             _asof(as_of),
             None, plot=False, wide=True, kind="figure", empty="From the October 2027 month end, when twelve months exist, this chart splits the "
             "portfolio's monthly return against the index blend into exposures times factor returns and a residual."))  # fmt: skip


# Method --------------------------------------------------------------------------------------------


def _fall2(x) -> str:
    """A worst fall set against the limit of 35 per cent, with two decimals: 0.34551 -> "34.55%"."""
    return f"{float(x) * 100:.2f}%"


def _sources_text(allocation: pd.DataFrame, comparison: pd.DataFrame = None, maturities: pd.DataFrame = None,
                  regions: pd.DataFrame = None, record: pd.DataFrame = None) -> str:
    """The sentences on how firm the split is, from mandate/allocation_check_comparison.csv,
    mandate/allocation_check_maturities.csv, the date of mandate/allocation_check_regions.csv and the latest row of
    outputs/allocation_record.csv: the deciding series' margin, the test on MSCI ACWI and on MSCI's regional returns,
    why French's series decides, what each source covers and what of their gap is measured, the bond's maturity,
    and rule 11. A worst fall set against the limit has two decimals. The build stops when the tables no longer bear
    the sentences out."""
    folder = config.ROOT / "mandate"
    comparison = _read("allocation_check_comparison.csv", folder) if comparison is None else comparison
    maturities = _read("allocation_check_maturities.csv", folder) if maturities is None else maturities
    regions = _read("allocation_check_regions.csv", folder) if regions is None else regions
    record = _read("allocation_record.csv") if record is None else record
    if not len(comparison) or not len(maturities) or not len(regions):
        return ""
    limit = 0.35
    held = allocation[allocation["chosen"] == "yes"].iloc[0]
    deciding = comparison[comparison["role"] == "deciding"].iloc[0]
    net = comparison[(comparison["role"] == "comparison") & (comparison["series"].str.startswith("MSCI's regional"))]
    acwi = comparison[comparison["series"].str.startswith("MSCI ACWI")]
    gross = comparison[comparison["role"] == "measure of the tax on dividends"]
    if abs(deciding["worst_fall_70_30"] - held["worst_fall"]) > 1e-9 or deciding["largest_split_within_limit"] != "70/30":
        raise ValueError("The comparison's deciding row is not the allocation test's result")
    if set(net["largest_split_within_limit"]) | set(acwi["largest_split_within_limit"]) | set(gross["largest_split_within_limit"]) != {"65/35"}:
        raise ValueError("The MSCI series no longer give 65/35, and the text says they do")
    for rows in (net, acwi, gross):
        with_dividend = rows[rows["before_december_2000"] == "price with the estimated dividend"]["worst_fall_70_30"].iloc[0]
        without = rows[rows["before_december_2000"] == "price only"]["worst_fall_70_30"].iloc[0]
        if not with_dividend < without:
            raise ValueError("An MSCI range no longer runs from the series with the estimated dividend to the one without")
    p1 = lambda v: f"{v * 100:.1f}"  # noqa: E731
    p2 = lambda v: f"{v * 100:.2f}"  # noqa: E731
    span = lambda rows: f"{p2(rows['worst_fall_70_30'].min())} to {p2(rows['worst_fall_70_30'].max())}"  # noqa: E731
    msci = pd.concat([net, acwi])
    dividend = pd.Series([rows["worst_fall_70_30"].max() - rows["worst_fall_70_30"].min() for rows in (net, acwi)])
    tax = (net.set_index("before_december_2000")["worst_fall_70_30"]
           - gross.set_index("before_december_2000")["worst_fall_70_30"])  # fmt: skip
    if tax.max() - tax.min() > 0.001:
        raise ValueError("The tax's share differs between the two ends of the range by more than the text rounds")
    rest = gross["worst_fall_70_30"] - deciding["worst_fall_70_30"]
    total = net["worst_fall_70_30"] - deciding["worst_fall_70_30"]
    shorter = maturities.set_index("bond_maturity_years").loc[5.0]
    day = pd.Timestamp(regions["holdings_as_of"].iloc[0])
    text = (f" At the equity ETF's weights by region in the holdings file of {day.day} {day:%B %Y}, 70/30's worst fall "
            f"is {p2(held['worst_fall'])} per cent, {p2(limit - held['worst_fall'])} points inside the limit. The fund "
            f"tracks MSCI ACWI. On that index's own history 70/30 fell {span(acwi)} per cent, above the test's line of "
            "35 and inside the mandate's outer bound of 40, and the largest split within 35 per cent is 65/35. The two "
            f"sources disagree about the split. On French's returns 70/30 passes by {p2(limit - held['worst_fall'])} "
            f"points, and on MSCI's it misses by {p2(msci['worst_fall_70_30'].min() - limit)} to "
            f"{p2(msci['worst_fall_70_30'].max() - limit)}, {span(net)} per cent on its regional net returns at the "
            "same weights. So the test does not decide between 70/30 and 65/35 across the two sources. French's "
            "series decides because Kenneth French's library was the test's source fixed on 7 October 2026, before "
            "the first trade. MSCI's net returns in euro start in December 2000, four months after the peak of the "
            "worst fall, and with an estimated dividend in the months before or without one, 70/30's worst fall on "
            f"MSCI's indices moves by {p2(dividend.min())} to {p2(dividend.max())} points. Both sources can be "
            "downloaded and the test run again: MSCI's series from its public tool, and French's files from his "
            "library, which serves only its latest files. The files his library served on 19 November 2026 carry the "
            "hashes committed in mandate/allocation_check_files.csv. The European Central Bank serves each of its "
            "three series whole, and the same file holds a digest of the values the test reads from each. Rule 11 "
            "takes a reading on those values alone. Where a download gives another value, it takes no reading until "
            "an amendment names the new values. French's market returns include dividends and every stock for which his data "
            "hold a market value, and his description names no tax on the dividends (Kenneth French, Data Library, "
            "the description of his returns for developed and for emerging markets, read on 19 November 2026). MSCI's indices cover large and mid-sized companies, about 85 per cent of the investable market "
            "(MSCI ACWI Index factsheet of 30 October 2026), and their net returns reinvest dividends after withholding "
            "tax at the maximum rate, that of a foreign institutional investor with no tax treaty (MSCI, Index "
            "Calculation Methodology for the MSCI "
            "Equity Indexes, May 2015, section 2.2). On MSCI's gross returns, before the tax, 70/30 fell "
            f"{span(gross)} per cent and the test still gives 65/35, so the tax is not what separates the two sources' "
            f"splits. Of the {p1(total.min())} to {p1(total.max())} points between French's returns and MSCI's net "
            f"returns at the same weights, the tax accounts for {p1(tax.mean())}, and the other {p1(rest.min())} to "
            f"{p1(rest.max())} are not measured. Among those differences, MSCI's Pacific enters as one index, with "
            "Japan's share of it as it was in each month, where French's series holds Japan and Asia Pacific ex Japan "
            f"at their weights of {day.day} {day:%B %Y}, and MSCI Europe prices Israel, which French's series leaves "
            "out. Each pair of MSCI figures runs from a series with an estimated dividend before "
            "December 2000 to one without. With the bond at 5 years in place of 7 the test gives "
            f"{shorter['largest_split_within_limit']} ({p2(shorter['worst_fall_70_30'])} per cent).")  # fmt: skip
    if len(record):
        last = record.iloc[-1]
        end = pd.Period(str(last["month_end"]), "M").to_timestamp(how="end")
        if str(last.get("reading", "yes")) == "no":
            text += f" Rule 11's record at the month end of {end.day} {end:%B %Y}: no reading. {last['reason']}."
        else:
            held_on = pd.Timestamp(str(last["holdings_as_of"]))
            text += (f" Rule 11's record at the month end of {end.day} {end:%B %Y}, on the holdings file of "
                     f"{held_on.day} {held_on:%B %Y}: 70/30 falls {p2(last['worst_fall_70_30'])} per cent on the "
                     f"deciding series, and the largest split within 35 per cent is {last['largest_split']}.")
    return text + (f" The target is {_split_in_force()}, and from the cycle day of 5 January 2027 rule 11 moves it when the test, "
                   "run again at each month end, gives the same split, other than the target, at two month ends in a "
                   "row.")


def _allocation_curve(page, allocation: pd.DataFrame, us: pd.DataFrame = None, settings: pd.DataFrame = None):
    """The allocation test as the curve of the splits: growth per year against the worst fall, one point per split."""
    if settings is None:
        settings = _read("allocation_check_settings.csv", config.ROOT / "mandate")
    splits = list(allocation["split"])
    x = [fmt.rounded(v * 100, 2) for v in allocation["worst_fall"]]
    y = [fmt.rounded(v * 100, 2) for v in allocation["growth_per_year"]]
    held_split = _split_in_force()
    held = [s == held_split for s in splits]
    hover = [f"{s}: worst fall {_fall2(f)}, growth per year {fmt.pct(g)}"
             for s, f, g in zip(splits, allocation["worst_fall"], allocation["growth_per_year"])]  # fmt: skip
    traces = [{"type": "scatter", "mode": "lines+markers", "name": "Splits", "x": x, "y": y, "showlegend": False,
               "line": {"color": "@other", "width": 2}, "marker": {"size": 8, "color": "@ink2"}, **_hover(hover)},
              {"type": "scatter", "mode": "markers", "name": f"{held_split}, held", "showlegend": False,
               "x": [v for v, h in zip(x, held) if h], "y": [v for v, h in zip(y, held) if h],
               "marker": {"size": 13, "color": "@accent"}, **_hover([t for t, h in zip(hover, held) if h])}]  # fmt: skip
    us = us if us is not None and len(us) else None
    if us is not None:
        # The same test on the US stock market in euro: the second curve of the ladder, the split held marked on it as well.
        ux = [fmt.rounded(v * 100, 2) for v in us["worst_fall"]]
        uy = [fmt.rounded(v * 100, 2) for v in us["growth_per_year"]]
        uhover = [f"US series, {s}: worst fall {_fall2(f)}, growth per year {fmt.pct(g)}"
                  for s, f, g in zip(us["split"], us["worst_fall"], us["growth_per_year"])]  # fmt: skip
        at = list(us["split"]).index(held_split) if held_split in list(us["split"]) else None
        traces.append({"type": "scatter", "mode": "lines+markers", "name": "US series", "x": ux, "y": uy,
                       "showlegend": False, "line": {"color": "@us_series", "width": 2},
                       "marker": {"size": 7, "color": "@us_series"}, **_hover(uhover)})  # fmt: skip
        if at is not None:
            traces.append({"type": "scatter", "mode": "markers", "name": f"{held_split} on the US series", "showlegend": False,
                           "x": [ux[at]], "y": [uy[at]], "marker": {"size": 12, "color": "@us_series",
                           "line": {"color": "@surface", "width": 2}}, **_hover([uhover[at]])})  # fmt: skip
    annotations = [_label(35, 1, "35%", yref="paper", anchor="right", role="@status_breach", xshift=-4, yshift=8),
                   _label(40, 1, "40%", yref="paper", anchor="left", role="@status_breach", xshift=4, yshift=8)]  # fmt: skip
    if us is not None:
        last = len(ux) - 1
        annotations += [_label(x[-1], y[-1], "Global", anchor="left", role="@ink2", xshift=8, yshift=-10),
                        _label(ux[last], uy[last], "US", anchor="left", role="@us_series", xshift=8, yshift=-10)]  # fmt: skip
    for split, anchor, shift in (("40/60", "left", 10), (held_split, "right", -10), ("100/0", "right", -10)):
        if split in splits:
            i = splits.index(split)
            role = "@accent" if held[i] else "@ink2"
            annotations.append(_label(x[i], y[i], split, anchor=anchor, role=role, xshift=shift, yshift=8 if held[i] else 0))
    layout = {"xaxis": {"title": {"text": "Worst fall, per cent"}},
              "yaxis": {"title": {"text": "Growth per year, per cent"}},
              "shapes": [_vline(35, "@status_breach"), _vline(40, "@status_breach")], "annotations": annotations,
              "margin": {"t": 24}}  # fmt: skip
    rows = [[r["split"], _fall2(r["worst_fall"]), fmt.pct(r["growth_per_year"]), r["within_limit"], r["chosen"]]
            for _, r in allocation.iterrows()]  # fmt: skip
    headers = ["Split", "Worst fall", "Growth per year", "Within 35%", "Held"]
    numeric = ("Worst fall", "Growth per year")
    title = "The allocation test: growth per year against the worst fall of each split"
    source = "mandate/allocation_check_results.csv"
    note = ("The split held is the largest equity target weight whose worst fall stayed within 35 per cent. With "
            "two assets every split lies on this curve, and the limit picks the point." + _sources_text(allocation))  # fmt: skip
    if us is not None:
        by_split = us.set_index("split")
        rows = [r + [_fall2(by_split.loc[r[0], "worst_fall"]), fmt.pct(by_split.loc[r[0], "growth_per_year"])] for r in rows]
        headers += ["Worst fall, US series", "Growth per year, US series"]
        numeric += ("Worst fall, US series", "Growth per year, US series")
        title += ", on the deciding series and the US series"
        source = (source, "mandate/allocation_check_us_results.csv")
        note += (" The second curve, in teal, repeats the test with the US stock market in euro in place of the deciding "
                 "series' equity returns, with the same bonds, band, splits and months.")  # fmt: skip
    table = _table(headers, rows, numeric=numeric)
    page.add("method", _card("c21", title,
             "Monthly euro returns, February 1999 to December 2025, rebalanced by the band, splits from 40/60 to 100/0",
             source, table=table, wide=True, height=360, anchor="method-allocation", note=note),
             {"id": "c21", "traces": traces, "layout": layout})  # fmt: skip


def _correlation(page, test: pd.DataFrame, etfs: pd.DataFrame):
    """The rolling correlation of the two sleeves' monthly returns: the allocation test's index series, and the
    two ETFs' net asset values."""
    traces, rows = [], {}
    for frame, name, role in ((test, "The allocation test's index returns", "@test_series"),
                              (etfs, "The two ETFs' net asset values", "@accent")):  # fmt: skip
        if not len(frame):
            continue
        traces.append({"type": "scatter", "mode": "lines", "name": name, "x": [_month_end(m) for m in frame["window_end"]],
                       "y": [fmt.rounded(v, 4) for v in frame["correlation"]], "line": {"color": role, "width": 2},
                       **_hover([f"Window to {_month_name(m)}<br>{name}: {fmt.loading(v)}" for m, v in zip(frame["window_end"], frame["correlation"])])})  # fmt: skip
        for m, v in zip(frame["window_end"], frame["correlation"]):
            rows.setdefault(m, ["", ""])[0 if frame is test else 1] = fmt.loading(v)
    layout = {"showlegend": True, "yaxis": {"title": {"text": "Correlation"}, "range": [-1, 1], "dtick": 0.5},
              "xaxis": {"type": "date", "tickformat": "%Y", "hoverformat": "%B %Y"}, "shapes": [_hline(0, "@ink")]}  # fmt: skip
    year_ends = [m for m in sorted(rows) if m.endswith("-12")] + ([max(rows)] if rows and not max(rows).endswith("-12") else [])
    table = _table(["Window to", "Allocation test", "The two ETFs"], [[fmt.month_short(m)] + rows[m] for m in year_ends],
                   numeric=("Allocation test", "The two ETFs"))  # fmt: skip
    spans = [f"{_month_name(f['window_end'].iloc[0])} to {_month_name(f['window_end'].iloc[-1])} on {what}"
             for f, what in ((test, "the test's series"), (etfs, "the ETFs")) if len(f)]  # fmt: skip
    note = ("Monthly returns in euro over rolling windows of 36 months: the allocation test's index series from February "
            "1999, and the two ETFs from March 2019, the first full month of the bond share class, which started on 19 "
            "February 2019. The test's worst fall and the bootstrap's percentiles rest on this correlation, which the block "
            "resampling keeps within each block. The years in which it turned positive are the ones in which bonds did "
            "not offset the falls of equity. The table gives the windows to each December and to the last month.")  # fmt: skip
    page.add("method", _card("c29", "Rolling 36-month correlation of the two sleeves' monthly returns",
             "Monthly. Windows ending " + ", and ".join(spans), ["mandate/sleeve_correlation.csv", "outputs/etf_correlation.csv"],
             table=table, note=note, wide=True, height=300, anchor="method-correlation"),
             {"id": "c29", "traces": traces, "layout": layout})  # fmt: skip


def _month_name(month: str) -> str:
    return pd.Period(month, "M").strftime("%B %Y")


def _short_date(value) -> str:
    """A date of a table cell as 6 Nov 2026, and a month as Oct 2026."""
    text = str(value)
    return fmt.month_short(text) if re.fullmatch(r"\d{4}-\d{2}", text) else fmt.day_short(text)


def _controls(page, controls: pd.DataFrame):
    rows = [[r["control"], r["frequency"], r["evidence"]] for _, r in controls.iterrows()]
    page.add("method", _card("controls", "Controls", "Each control with its frequency and its evidence", "method/controls.csv",
             plot=False, wide=True, anchor="method-controls", table=None, kind="table",
             note=None).replace('<p class="source">', _table(["Control", "Frequency", "Evidence"], rows, prose=True) + '<p class="source">', 1))  # fmt: skip


# The source of the two treaty rates behind the equity ranking's first criterion, read on 19 November 2026.
TREATY_NOTE = (
    "The 15 per cent is the treaty between the United States and Ireland of 1997: Article 10(2)(b) limits the tax on "
    "dividends to \u201c15 percent of the gross amount of the dividends\u201d, and Article 4(1)(d) counts an Irish "
    "collective investment undertaking as a resident of Ireland. The treaty between the United States and Luxembourg "
    "of 1996 sets the same 15 per cent, but its Article 24 denies its benefits to Luxembourg companies with tax "
    "privileges like those of the holding companies of 1929, and its notes name the investment companies of the "
    "Luxembourg law of 30 March 1988 among them (US Senate, Executive Report 105-8, 1997). A Luxembourg fund that is "
    "such an investment company therefore pays the 30 per cent the United States charges on dividends without a "
    "treaty, so the Luxembourg rate turns on the fund's legal form. The law of 1988 has since been replaced, and no "
    "official source was found that applies the treaty's notes to the laws that replaced it.")
# A dated note on the rules' figure for the United States, which the tagged text keeps.
US_SHARE_NOTE = (
    "On 19 November 2026: the rules put the United States at about 60 per cent of a global index. The look-through of "
    "13 November 2026 gives 64.4 per cent of the equity sleeve, and at that figure the same arithmetic gives 0.13 "
    "percentage points a year.")


def _rules_notes() -> str:
    """The notes of the rules' table of amendments, one sentence each under the rules card, as rules/RULES.md holds
    them."""
    text = (config.ROOT / "rules" / "RULES.md").read_text()
    notes = re.findall(r"^\| (\d{4}-\d{2}-\d{2}) \| [^|]+ \| Note \| (.+?) \|$", text, flags=re.M)
    return "".join(f'<p class="note">Note of {_esc(fmt.day_words(day))}: {_esc(body)}</p>' for day, body in notes)


def method(page, allocation: pd.DataFrame, selection: pd.DataFrame, rules_html: str, sources: pd.DataFrame,
           bootstrap: pd.DataFrame, correlation: tuple = (pd.DataFrame(), pd.DataFrame()),
           controls: pd.DataFrame = pd.DataFrame(), not_done: dict = None):  # fmt: skip
    _allocation_curve(page, allocation, (not_done or {}).get("us_test"))
    if len(bootstrap):
        _bootstrap(page, bootstrap)
    if any(len(c) for c in correlation):
        _correlation(page, *correlation)
    if not_done:
        history = {k: not_done.pop(k) for k in ("history", "history_windows") if k in not_done}
        _not_done(page, allocation, **not_done)
        if history:
            history_pane(page, history["history"], history["history_windows"])

    blocks = []
    for sleeve, title in (("equity", "Equity ETFs"), ("bonds", "Bond ETFs")):
        data = selection[selection["sleeve"] == sleeve].sort_values(["rank", "year"])
        funds = data.drop_duplicates("isin")
        labels = [f"{int(r)}. {SHORT_FUND.get(i, n)}" for r, i, n in zip(funds["rank"], funds["isin"], funds["fund"])]
        traces = []
        for (_, f), label in zip(funds.iterrows(), labels):
            rows_f = data[data["isin"] == f["isin"]].dropna(subset=["tracking_difference_points"])
            role = "@accent" if f["held"] == "yes" else "@other"
            hollow = "" if f["offered_on_the_account"] == "yes" else "-open"
            traces.append({"type": "scatter", "mode": "markers", "name": label, "y": [label] * len(rows_f),
                           "x": [fmt.rounded(v, 2) for v in rows_f["tracking_difference_points"]], "showlegend": False,
                           "marker": {"size": 9, "color": role, "line": {"width": 2, "color": role},
                                      "symbol": [YEAR_SYMBOL[int(y)] + hollow for y in rows_f["year"]]},
                           **_hover([f"{label}, {y}: {v:+.2f} points".replace("-", fmt.MINUS) for y, v in
                                     zip(rows_f["year"], rows_f["tracking_difference_points"])])})  # fmt: skip
            if pd.notna(f["average_points"]):
                traces.append({"type": "scatter", "mode": "markers", "name": f"{label}, average", "y": [label],
                               "x": [fmt.rounded(f["average_points"], 3)], "showlegend": False,
                               "marker": {"size": 16, "symbol": "line-ns", "color": role, "line": {"width": 3, "color": role}},
                               **_hover([f"{label}: average {f['average_points']:+.3f} points".replace("-", fmt.MINUS)])})  # fmt: skip
        for year, symbol in YEAR_SYMBOL.items():
            traces.append({"type": "scatter", "mode": "markers", "name": str(year), "x": [None], "y": [None],
                           "marker": {"size": 9, "symbol": symbol, "color": "@ink2"}, "hoverinfo": "skip"})  # fmt: skip
        traces.append({"type": "scatter", "mode": "markers", "name": "Three-year average", "x": [None], "y": [None],
                       "marker": {"size": 16, "symbol": "line-ns", "color": "@ink2", "line": {"width": 3, "color": "@ink2"}},
                       "hoverinfo": "skip"})  # fmt: skip
        cid = f"c22_{sleeve}"
        shown = int(data.groupby("isin")["tracking_difference_points"].count().gt(0).sum())
        page.charts.append({"id": cid, "view": "method", "traces": traces,
                            "layout": {"yaxis": {"autorange": "reversed", "type": "category", "showline": False},
                                       "xaxis": {"title": {"text": "Tracking difference, percentage points"}},
                                       "showlegend": True, "shapes": [_vline(0, "@ink")], "margin": {"l": 8}},
                            "layout_narrow": {"xaxis": {"title": {"text": "Percentage points"}}}})  # fmt: skip
        blocks.append(f'<p class="label">{title}</p><div class="plot" id="{cid}" style="height:{88 + 42 * shown}px" '
                      f'role="img" aria-label="Tracking difference of the {title.lower()}"></div>')  # fmt: skip
    rows = [[int(r["rank"]), SHORT_FUND.get(r["isin"], r["fund"]), r["isin"], r["year"],
             "n/a" if pd.isna(r["tracking_difference_points"]) else f"{r['tracking_difference_points']:+.2f}".replace("-", fmt.MINUS),
             "n/a" if pd.isna(r["average_points"]) else f"{r['average_points']:+.3f}".replace("-", fmt.MINUS),
             r["offered_on_the_account"], r["held"], fmt.day_short(r["factsheet_date"])] for _, r in selection.iterrows()]  # fmt: skip
    table = _table(["Rank", "Fund", "ISIN", "Year", "Tracking difference", "Average", "Offered", "Held", "Factsheet"], rows,
                   numeric=("Tracking difference", "Average"))  # fmt: skip
    block = _card("c22", "The ETF selection: tracking difference by fund and year", "Calendar years 2023 to 2025, "
                  "fund return minus index return, from the issuers' factsheets", "method/selection_tracking_difference.csv",
                  plot=False, table=table, wide=True, anchor="method-selection", kind="figure",
                  note="Tracking difference is the fund's calendar-year return minus "
                  "the return of its index, so a negative figure closer to zero means a fund that fell short of its index by less. Each mark is one year, with the "
                  "shape given in the legend, and the bar is the three-year average. The funds are numbered in the rank order that the rules give as "
                  "fixed before the funds were compared: equity ETFs by "
                  "Irish domicile, then the highest average tracking difference, then the lowest "
                  "TER, and bond ETFs by the highest average tracking difference, then the lowest TER. The held funds, "
                  "in the primary ink, are the first in rank order that the account offers. Hollow marks are funds the "
                  "account does not offer. " + TREATY_NOTE + " " + US_SHARE_NOTE)  # fmt: skip
    block = block.replace('<p class="note">', "".join(blocks) + '<p class="note">', 1)
    page.add("method", block)

    rows = [[r["source"], _short_date(r["last_date_covered"]), _short_date(r["downloaded"]) if isinstance(r["downloaded"], str) else ""]
            for _, r in sources.iterrows()]  # fmt: skip
    page.add("method", _card("sources", "Data sources", "", "outputs/sources.csv", plot=False, wide=True, anchor="method-sources", kind="table",
             table=_table(["Source", "Last date covered", "Downloaded"], rows),
             note="Every source is downloaded at build time, cached locally and not redistributed. Only the figures "
             "computed from them are published."))  # fmt: skip
    if len(controls):
        _controls(page, controls)
    page.add("method", f'<article class="card wide rules" id="method-rules"><h3>The rules</h3><p class="asof">Rendered from '
             f'rules/RULES.md at build time, with the amendments table</p>{rules_html}{_rules_notes()}</article>')
    page.add("method", _other_projects())


# What the portfolio does not do ------------------------------------------------------------------------

ADDED_WITH = "method/selection_sp500.csv"  # the section came with this file, so the file's first commit dates it
TEST_PERIOD = re.compile(r"from (\d{4}-\d{2}) to (\d{4}-\d{2}), (\d+) months")
# Every note of the dashboard's Notes list, keyed. The build numbers them in order of first mention on the page.
CITATIONS = {
    "doeswijk_2014": ("Doeswijk, R., Lam, T. and Swinkels, L. (2014). The global multi-asset market portfolio, "
                      "1959\u20132012. Financial Analysts Journal 70(2), 26 to 41.", "https://doi.org/10.2469/faj.v70.n2.1"),
    "jorion_2003": ("Jorion, P. (2003). Portfolio optimization with tracking-error constraints. Financial Analysts "
                    "Journal 59(5), 70 to 82.", "https://doi.org/10.2469/faj.v59.n5.2565"),
    "doeswijk_2024": ("Doeswijk, R., Lam, T. and Swinkels, L. (2024). Data update: the global multi-asset market "
                      "portfolio, 1959\u20132012, version 6. Licence CC BY 4.0.", "https://doi.org/10.25397/eur.9371741"),
}  # fmt: skip
NOTES = (
    ("DeMiguel, V., Garlappi, L. and Uppal, R. (2009). Optimal versus naive diversification: how inefficient is the "
     "1/N portfolio strategy? Review of Financial Studies 22(5), 1915 to 1953.", "https://doi.org/10.1093/rfs/hhm075"),
    ("Optimal versus naive diversification: a replication, and the same question under an index mandate, with its "
     "dashboard, note and code.", STUDY_URL,
     "Optimal versus naive diversification: a replication, and the same question under an index mandate"),
    ("Kenneth French's data library, the US market return and the developed markets outside the United States.",
     "https://mba.tuck.dartmouth.edu/pages/faculty/ken.french/data_library.html", "Kenneth French's data library"),
    ("Black, F. and Litterman, R. (1992). Global portfolio optimization. Financial Analysts Journal 48(5), 28 to 43.",
     "https://doi.org/10.2469/faj.v48.n5.28"),
    ("Grinold, R. C. (1989). The fundamental law of active management. Journal of Portfolio Management 15(3), 30 to "
     "37.", "https://doi.org/10.3905/jpm.1989.409211"),
    ("The agenda of the review, mandate/REVIEW_2027.md in the repository.",
     config.REPOSITORY_URL + "/blob/main/mandate/REVIEW_2027.md", "mandate/REVIEW_2027.md"),
)
# The section on what the portfolio does not do cites these, as {n1} to {n6} in its text.
ESSAY_NOTES = ("demiguel_2009", "naive_diversification_study", "french_library", "black_litterman_1992",
               "grinold_1989", "review_2027")
CITATIONS.update(zip(ESSAY_NOTES, NOTES))
# The Risk view's note on the estimated tracking error cites the risk-model study.
CITATIONS["risk_models_study"] = (
    "Which risk model for an index mandate? Covariance estimators and tracking error on 49 US industries, with its "
    "dashboard, note and code.", RISK_STUDY_URL,
    "Which risk model for an index mandate? Covariance estimators and tracking error on 49 US industries")
# The wording of the cards on the site's projects page. The README's section Other projects carries the same.
OTHER_PROJECTS = (
    ("Optimal versus naive diversification: a replication, and the same question under an index mandate.",
     "Replicates DeMiguel, Garlappi and Uppal (2009): 29 of the 30 Sharpe ratios tested are within 0.03 of the "
     "published values, and all 26 turnover figures of the strategies that trade are within 25 per cent. It then "
     "asks the paper's question under an index mandate on Ken French's 49 US industries. Applying the mandate's "
     "industry tilt without an optimiser realises 105.6 basis points a year of tracking error, 14.7 to 25.9 more "
     "than the optimised portfolios with the same industry tilt, each difference statistically significant at the 5 "
     "per cent level on the paired variance test of Ledoit and Wolf (2011) after Holm's correction.",
     (("Page", "https://www.carlohofer.com/projects/optimal-vs-naive-diversification/"),
      ("dashboard", "https://www.carlohofer.com/optimal-vs-naive-diversification/dashboard/"),
      ("note", "https://www.carlohofer.com/optimal-vs-naive-diversification/note/optimal-vs-naive-diversification_note_2026-11.pdf"),
      ("code", "https://github.com/ochofer/optimal-vs-naive-diversification"))),
    ("Which risk model for an index mandate? Covariance estimators and tracking error on 49 US industries.",
     "Runs a long-only index-tracking mandate on Ken French's 49 US industries from 1979 to 2026 with six covariance"
     " estimators. The factor and principal-component models realise 7 to 9 basis points a year more tracking error "
     "than the sample covariance's 84.7, each difference statistically significant at the 5 per cent level on the "
     "paired variance test of Ledoit and Wolf (2011) after Holm's correction. On minimum-variance portfolios, by "
     "which Dom, Howard, Jansen and Lohre (2025) judge estimators, the same two models realise 0.95 to 1.58 "
     "percentage points a year more volatility than the sample covariance when weights may be negative, each "
     "difference statistically significant at that level on the same test after Holm's correction, and no difference"
     " from it is detected when weights may not be negative.",
     (("Page", "https://www.carlohofer.com/projects/risk-models-for-index-tracking/"),
      ("dashboard", "https://www.carlohofer.com/risk-models-for-index-tracking/dashboard/"),
      ("note", "https://www.carlohofer.com/risk-models-for-index-tracking/note/risk-models-for-index-tracking_note_2026-11.pdf"),
      ("code", "https://github.com/ochofer/risk-models-for-index-tracking"))),
    ("Climate risk as an equity signal.",
     "An ownership graph linking 328 ownership entities in the US and developed Europe, 302 of them listed companies"
     " with a price series, to 5,115 asset holdings, built from Global Energy Monitor's free tracker. Of 19 "
     "restatement changes between two releases, drawn at random and checked by hand, 12 had no corporate event "
     "behind them.",
     (("Page", "https://www.carlohofer.com/projects/climate-risk-equity-signal/"),
      ("note", "https://github.com/ochofer/paper1-hazard-exposure-data/releases/latest/download/what-a-vintage-difference-measures.pdf"),
      ("code", "https://github.com/ochofer/paper1-hazard-exposure-data"))),
    ("Volatility-managed portfolios: a replication, the real-time critique, and the months after the sample.",
     "Volatility estimation and position sizing on Ken French's six equity factors, replicating Moreira and Muir "
     "(2017) and the real-time critique of Cederburg, O'Doherty, Wang and Yan (2020). A volatility-managed factor is"
     " the factor scaled each month by the inverse of last month's realised variance. Its Sharpe ratio differs from "
     "the original factor's by a margin that is statistically significant at the 5 per cent level on the bootstrap "
     "of Ledoit and Wolf (2008) for momentum alone, tested on its own, where it is higher, and for no factor after "
     "Holm's correction for the six tests. In the 136 months after Moreira and Muir's sample no difference is "
     "detected for any factor, and for the six volatility-managed factors the confidence intervals do not rule out "
     "the differences found on their sample.",
     (("Page", "https://www.carlohofer.com/projects/volatility-managed-portfolios/"),
      ("dashboard", "https://www.carlohofer.com/volatility-managed-portfolios/dashboard/"),
      ("note", "https://www.carlohofer.com/volatility-managed-portfolios/note/volatility-managed-portfolios_note_2026-11.pdf"),
      ("code", "https://github.com/ochofer/volatility-managed-portfolios"))),
    ("S&P 500 index tracking and performance attribution: a point-in-time benchmark, a long-only mandate, and its "
     "active return by sector.",
     "Rebuilds the S&P 500 month by month from the list of members kept by the Center for Research in Security "
     "Prices (CRSP), at a tracking error of 11.5 basis points a year from 1926 to 2024 against CRSP's own return of "
     "the same list, and runs a long-only index-tracking mandate on it from 1999 to 2024, with its active return "
     "attributed by sector. Under the four covariance estimators the mandate realises 78.9 to 83.6 basis points a "
     "year of tracking error, and each estimator's forecast understates it by a margin that is statistically "
     "significant at the 5 per cent level on a circular block bootstrap of the months: the realised active return is"
     " 48 to 85 per cent more volatile than forecast. Index changes require 11.4 per cent of the turnover under the "
     "Ledoit-Wolf estimator.",
     (("Page", "https://www.carlohofer.com/projects/stock-level-tracking/"),
      ("dashboard", "https://www.carlohofer.com/stock-level-tracking/dashboard/"),
      ("note", "https://www.carlohofer.com/stock-level-tracking/note/stock-level-tracking_note_2026-11.pdf"),
      ("code", "https://github.com/ochofer/stock-level-tracking"))),
    ("Return prediction: machine learning on the S&P 500's members, corrected for overfitting.",
     "Forecasts of each S&P 500 member's return over the next month from twelve characteristics built from CRSP "
     "and Compustat, by six models from least squares to a neural network, out of sample from 2006 to 2024. The "
     "study follows the method of Gu, Kelly and Xiu (2020), reduced to the index's members, and corrects the "
     "highest Sharpe ratio among the portfolios built from these forecasts for overfitting, that is, for having "
     "tried many versions and kept the one with the highest. In build: its findings are stated when the study is "
     "complete.",
     (("Page", "https://www.carlohofer.com/projects/ml-return-prediction-backtest-overfitting/"),
      ("code", "https://github.com/ochofer/ml-return-prediction-backtest-overfitting"))),
)


def _first_commit_day(path: str, fallback) -> pd.Timestamp:
    """The day of a file's first commit, read from git, or the fallback while the file is not yet committed or
    the tree is not a clone."""
    import subprocess

    try:
        found = subprocess.run(["git", "--no-optional-locks", "log", "--diff-filter=A", "--format=%cs", "--", path],
                               cwd=config.ROOT, capture_output=True, text=True, timeout=30).stdout.split()
    except (OSError, subprocess.SubprocessError):
        found = []
    return pd.Timestamp(found[-1] if found else fallback)


def _test_period(path: Path = None) -> tuple:
    """The allocation test's first and last month and its number of months, from the results file it writes."""
    text = (path or config.ROOT / "mandate" / "allocation_check_results.md").read_text(encoding="utf-8")
    first, last, months = TEST_PERIOD.search(text).groups()
    return first, last, int(months)


def _fn(n: int) -> str:
    """A footnote mark that links to its entry in the notes."""
    return f'<sup class="fn"><a href="#note-{n}" id="note-ref-{n}">{n}</a></sup>'


def _signed(x) -> str:
    """A difference of two indices, one decimal, with its sign."""
    value = round(float(x), 1) + 0.0
    return (f"{value:+.1f}" if value else "0.0").replace("-", fmt.MINUS)


def _us_test(allocation: pd.DataFrame, us: pd.DataFrame, period: tuple, added) -> tuple:
    """The worst fall of each split under the band, on the deciding series of the allocation test and
    on the US stock market, as paired bars."""
    splits = list(allocation["split"])
    us = us.set_index("split").reindex(splits).reset_index()
    held_split = _split_in_force()
    held = [s == held_split for s in splits]
    traces = []
    for frame, name, colour, label in (
            (allocation, "Deciding series", ["@accent" if h else "@other" for h in held], "deciding series"),
            (us, "US stock market", "@us_series", "US stock market")):  # fmt: skip
        traces.append({"type": "bar", "orientation": "h", "name": name, "y": splits,
                       "x": [fmt.rounded(v * 100, 2) for v in frame["worst_fall"]], "marker": {"color": colour},
                       **_hover([f"{s}, {label}: worst fall {_fall2(v)}" for s, v in zip(splits, frame["worst_fall"])])})  # fmt: skip
    annotations = [_label(35, 1, "35%", yref="paper", anchor="right", role="@status_breach", xshift=-4, yshift=8),
                   _label(40, 1, "40%", yref="paper", anchor="left", role="@status_breach", xshift=4, yshift=8)]  # fmt: skip
    layout = {"barmode": "group", "bargap": 0.28, "bargroupgap": 0.06, "showlegend": True,
              "legend": {"orientation": "h", "x": 0, "y": -0.1, "yanchor": "top", "traceorder": "normal"},
              "yaxis": {"type": "category", "categoryorder": "array", "categoryarray": splits, "autorange": "reversed",
                        "title": {"text": "Split, equity/bonds"}, "showgrid": False},
              "xaxis": {"title": {"text": "Worst fall, per cent"}, "rangemode": "tozero"},
              "shapes": [_vline(35, "@status_breach"), _vline(40, "@status_breach")], "annotations": annotations,
              "margin": {"t": 24}}  # fmt: skip
    rows = [[s, _fall2(g["worst_fall"]), _fall2(u["worst_fall"]), fmt.pct(g["growth_per_year"]),
             fmt.pct(u["growth_per_year"]), g["within_limit"], u["within_limit"]]
            for s, (_, g), (_, u) in zip(splits, allocation.iterrows(), us.iterrows())]  # fmt: skip
    columns = ["Split", "Worst fall, deciding series", "Worst fall, US", "Growth per year, deciding series",
               "Growth per year, US", "Within 35%, deciding series", "Within 35%, US"]  # fmt: skip
    table = _table(columns, rows, numeric=tuple(columns[1:5]))
    g70, u70 = allocation.set_index("split").loc["70/30"], us.set_index("split").loc["70/30"]
    first, last, _ = period
    note = ("The allocation test run again with the US stock market in euro in place of the deciding series' equity returns, "
            "with the same bonds, the same band, the same splits and the same months. At 70/30 the deciding "
            f"series' worst fall runs from {_month_name(g70['peak'])} to {_month_name(g70['low'])}, and the US "
            f"series' from {_month_name(u70['peak'])} to {_month_name(u70['low'])}. Rule 1 sets the split on the deciding "
            "series alone, and the US series chooses nothing. The deciding series' "
            f"{held_split} bar, in the primary ink, is the split held.")  # fmt: skip
    asof = (f"Monthly euro returns, {_month_name(first)} to {_month_name(last)}, rebalanced by the band, splits from "
            "40/60 to 100/0")  # fmt: skip
    card = _card("c33", "The allocation test on the US stock market: the worst fall of each split beside the deciding series",
                 asof, ["mandate/allocation_check_results.csv", "mandate/allocation_check_us_results.csv"],
                 table=table, note=note, height=520,
                 anchor="method-united-states")  # fmt: skip
    return card, {"id": "c33", "view": "method", "traces": traces, "layout": layout}


def _alternative(daily: pd.DataFrame, fund: str) -> tuple:
    """The growth of 100 of reference portfolio A and of the S&P 500 alternative from the first purchase."""
    series = ((COMPARATOR_NAME["reference_a"][0], "growth_reference_a", "@reference_a"),
              ("S&P 500 alternative", "growth_sp500_alternative", "@sp500_alternative"))  # fmt: skip
    columns = ["date"] + [c for _, c, _ in series]
    data = daily[columns].dropna() if set(columns) <= set(daily.columns) else pd.DataFrame(columns=columns)
    traces = [{"type": "scatter", "mode": "lines+markers" if len(data) < 3 else "lines", "name": name,
               "x": list(data["date"]), "y": [fmt.rounded(v, 1) for v in data[column]],
               "line": {"color": role, "width": 2}, "marker": {"size": 8, "color": role},
               **_hover([f"{fmt.day_words(d)}<br>{name}: {fmt.index(v)}" for d, v in zip(data["date"], data[column])])}
              for name, column, role in series]  # fmt: skip
    rows = [[_start_label(r["date"], i), fmt.index(r["growth_reference_a"]), fmt.index(r["growth_sp500_alternative"]),
             _signed(r["growth_sp500_alternative"] - r["growth_reference_a"])] for i, (_, r) in enumerate(data.iterrows())]  # fmt: skip
    headers = ["Date", "Reference A", "S&P 500 alternative", "Alternative minus reference A, index points"]
    table = _table(headers, rows, numeric=tuple(headers[1:]))
    caption = ("Two rule sets on the same contributions from the first purchase, both without costs. The S&P 500 "
               f"alternative is {fund}, at its net asset value in euro. Over the record's months the gap says nothing "
               "about either rule set.")  # fmt: skip
    note = ("The portfolio's own line is not on the chart. Reference A stands for it, and the difference between the "
            "portfolio and reference A is the implementation cost, shown under Costs in the Performance view.")  # fmt: skip
    empty = None if len(data) >= 2 else "The S&P 500 alternative is drawn from the second valuation day."
    asof = _asof(data["date"].iloc[-1], "100 is the starting amount before the first trade") if len(data) else ""
    wide, narrow = _date_axes(data["date"])
    layout = {"showlegend": True, "legend": {"y": 1.02}, "yaxis": {"title": {"text": "Growth of 100"}}, **wide,
              "hovermode": "closest"}  # fmt: skip
    card = _card("c34", "Growth of 100: reference portfolio A and the S&P 500 alternative", asof,
                 "outputs/portfolio_daily.csv", table=None if empty else table,
                 note=(caption, note), height=320, empty=empty, anchor="method-alternative")  # fmt: skip
    chart = None if empty else {"id": "c34", "view": "method", "traces": traces, "layout": layout,
                                "layout_narrow": narrow}  # fmt: skip
    return card, chart


def _per_cent(x: float) -> str:
    """A return in words in a sentence, one decimal: minus 3.7 per cent, 29.6 per cent."""
    value = round(float(x) * 100, 1) + 0.0
    return f"minus {abs(value):.1f} per cent" if value < 0 else f"{value:.1f} per cent"


def _not_done(page, allocation: pd.DataFrame, us_test: pd.DataFrame, daily: pd.DataFrame, fund: str, period: tuple,
              added, periods: pd.DataFrame = None, split_gap: pd.DataFrame = None, us_share: str = "") -> None:  # fmt: skip
    """What the portfolio does not do, and why: a card of text across the Method view, with the US run of the
    allocation test and the S&P 500 alternative inside it. Every value in the text is read from a committed file."""
    first, last, months = period
    if periods is None:
        periods = _read("allocation_check_us_periods.csv", config.ROOT / "mandate")
    cumulative = periods.set_index(["series", "first_month"])["cumulative_return_usd"]
    test = allocation.set_index("split")
    error = test.loc["100/0", "volatility"] / (months / 12) ** 0.5 * 100
    # The gap between the 100/0 and the 40/60 split, with its standard error and 95 per cent interval from the
    # block bootstrap of the two splits' paired months (mandate/allocation_check_split_gap.csv).
    if split_gap is None:
        split_gap = _read("allocation_check_split_gap.csv", config.ROOT / "mandate")
    gap_row = split_gap.iloc[0]
    if (gap_row["first_split"], gap_row["second_split"]) != ("100/0", "40/60"):
        raise ValueError("mandate/allocation_check_split_gap.csv does not hold the 100/0 and the 40/60 split")
    if not gap_row["gap_lower_95"] < 0 < gap_row["gap_upper_95"]:
        raise ValueError("The gap's 95 per cent interval no longer includes zero, and the text says it does")
    bound = lambda x: f"{x * 100:+.1f}".replace("-", fmt.MINUS)  # noqa: E731
    within = us_test[us_test["within_limit"] == "yes"]
    u70 = us_test.set_index("split").loc["70/30"]
    costs = '<a href="#costs">Costs</a> in the Performance view'
    fields = {
        "test": _ref("c21"), "frontier": _ref("c32"), "growth": _ref("c3"), "us_test": _ref("c33"),
        "alternative": _ref("c34"), "costs": costs, "years": f"{months / 12:.0f}", "error": f"{error:.1f}",
        "gap": f"{gap_row['gap_per_year'] * 100:.1f}", "gap_error": f"{gap_row['gap_standard_error'] * 100:.1f}",
        "gap_low": bound(gap_row["gap_lower_95"]), "gap_high": bound(gap_row["gap_upper_95"]),
        "draws": f"{int(gap_row['draws']):,}", "block": f"{int(gap_row['block_months'])}", "us_share": us_share, "us_split": _esc(within.loc[within["equity_weight"].idxmax(), "split"]),
        "us_fall": f"{u70['worst_fall'] * 100:.1f}", "us_peak": _month_name(u70["peak"]),
        "us_low": _month_name(u70["low"]), "fund": _esc(fund), **{f"n{i}": _note(key) for i, key in enumerate(ESSAY_NOTES, start=1)},
        "us_after": _per_cent(cumulative[("US stock market", "2010-01")]),
        "rest_after": _per_cent(cumulative[("Developed markets outside the United States", "2010-01")]),
        "us_decade": _per_cent(cumulative[("US stock market", "2000-01")]),
        "rest_decade": _per_cent(cumulative[("Developed markets outside the United States", "2000-01")]),
    }  # fmt: skip
    parts = (
        ("No optimiser.",
         "The split is set by the risk limit: 70 per cent equity is the largest target weight whose worst fall on the "
         "test's history stayed within 35 per cent ({test}). An optimiser would need the expected return of each "
         "sleeve, and that is the input the data cannot supply. Over the test's {years} years the standard error of the "
         "equity series' mean yearly return is {error} percentage points, its yearly volatility over the square root of "
         "its years: the uncertainty of that input. On a circular block bootstrap of the two splits' paired months, "
         "which redraws the {years} years {draws} times in blocks of {block} months, no difference in growth per year "
         "between the 100/0 and the 40/60 split on the same history is detected at the 5 per cent level ({gap} points, "
         "standard error {gap_error}, 95 per cent interval {gap_low} to {gap_high} points a year, the table under {test}). "
         "DeMiguel, Garlappi and Uppal "
         "measured how much history a sample-based optimiser needs before its out-of-sample Sharpe ratio is above an "
         "equal split's: about 3,000 months for 25 assets and about 6,000 for 50.{n1} A replication of their study by the "
         "author of this page finds that, over the 261 months since the paper, none of the seven optimising rules it tests "
         "has a Sharpe ratio above the equal split's by a margin statistically significant at the 5 per cent level, on any "
         "of four sets of assets, and five are below it by such a margin, all of them minimum-variance rules on the two "
         "sets of assets that include factor portfolios.{n2} The frontier of the two sleeves is in the Risk view ({frontier}). With two assets it is a "
         "line, and the limit picks the point on it."),
        ("The benchmark, and why not the S&P 500.",
         "A benchmark is the portfolio a client would hold without the manager, so that the manager's contribution can "
         "be measured as the difference and bounded. This portfolio's benchmark is the blend of its two funds' own "
         "indices at the target weights, rebalanced at each month end to the target weights in force on that day, the "
         "policy the rules implement. The difference to it is the "
         "cost of implementing that policy: the funds' costs and tracking differences, the band's drift from the target weights, "
         "cash waiting for the cycle day, and trading. The rules take no position against the benchmark, so there is "
         "no active return to claim, and the difference is expected to be small and negative. The two reference "
         "portfolios split it into its parts: reference A, the same contributions under the same rules at net asset "
         "value, and reference B, the same contributions returned to the target weights on every cycle day ({growth}). No single "
         "market index is the benchmark. The question readers ask most is why the portfolio does not simply hold the "
         "S&P 500. The global equity fund already holds the "
         "index's companies at about {us_share} per cent of its weight, so holding the index alone sells the rest of the "
         "world's listed companies and puts the whole portfolio into one country and one currency. A weight on one "
         "country above its share of the world is a view, and the rules take none. The advice to hold the index alone "
         "grew popular in the years after 2009, when the US stock market returned {us_after} in dollars, dividends "
         "included, against {rest_after} for the developed markets outside the United States, and over the ten years "
         "from 2000 to 2009 the same two series returned {us_decade} and {rest_decade}.{n3} On the limit, {us_test} repeats the allocation test "
         "with the US stock market in euro in place of the deciding series' equity returns, with the same splits, the same band and "
         "the same months: the largest split within 35 per cent is {us_split}, and the worst fall at 70/30 is "
         "{us_fall} per cent, from {us_peak} to {us_low}. {alternative} shows what the same contributions on the same "
         "days would be in {fund}, the S&P 500 ETF that the selection criteria of the rules pick, at its net asset "
         "value in euro and without costs, beside reference A. The two lines are two rule sets over the record's "
         "months, a span on which the gap says nothing about either."),
        ("No views.",
         "A view is a statement that an asset's expected return differs from what its price implies, held with a "
         "stated confidence. The standard method for turning views into weights starts from the market portfolio and "
         "tilts it by each view in proportion to the confidence in it.{n4} With no views the method returns the market "
         "portfolio, and that is what the equity sleeve holds, at the weights of the world's listed companies. The one "
         "judgement in the rules is the one behind holding equity at all, that its return exceeds the return on bonds "
         "over five to ten years, and the limit sets how much of the portfolio rides on it."),
        ("No signal.",
         "A signal is a view produced by a rule applied to data and tested on history. None enters the portfolio. The "
         "value of a forecasting skill grows with the square root of the number of independent bets it is applied "
         "to,{n5} and a portfolio of two funds with one decision a year makes about one bet a year, so no skill would "
         "be detectable in its record and none would be worth its cost. At this portfolio's size the trades a signal "
         "calls for cost more than the signal could earn, and the cost of each trade is shown under {costs}. A portfolio "
         "that carries a signal also becomes a test of that signal, and a few years of one portfolio cannot run that "
         "test. Signals belong in a separate study on decades of data, and a signal that passes its test there can "
         "enter the portfolio only through the yearly review of the rules, as a dated amendment with its test fixed "
         "in advance.{n6} The first review is in October 2027 and its agenda is public."),
    )
    us_card, us_chart = _us_test(allocation, us_test, period, added)
    alt_card, alt_chart = _alternative(daily, fund)
    paragraphs = [f'<p class="part"><b>{_esc(label)}</b> {_esc(body).format(**fields)}</p>' for label, body in parts]
    dated = "The section answers the questions readers ask most, and it changes no rule."  # fmt: skip
    page.add("method", f'<article class="card wide essay" id="method-not-done"><h3>What the portfolio does not do, '
             f'and why</h3><p class="asof">{_esc(dated)}</p>{"".join(paragraphs[:2])}<div class="ch-pair">{us_card}{alt_card}</div>'
             f'{"".join(paragraphs[2:])}<p class="label">Notes</p><ol class="notes">{NOTE_LIST}</ol></article>', us_chart)  # fmt: skip
    if alt_chart:
        page.charts.append(alt_chart)


# History of the comparisons ------------------------------------------------------------------------

HISTORY_ROLE = {"100/0": "@comparator_5", "60/40": "@comparator_4", "the US stock market at 70/30": "@us_series"}
HISTORY_NAME = {"100/0": "100/0", "60/40": "60/40", "the US stock market at 70/30": "The US stock market at 70/30"}


def _pp(x) -> str:
    """A difference or an effect in points, two decimals, signed: +2.83, and n/a where it does not apply."""
    if pd.isna(x):
        return "n/a"
    value = round(float(x) * 100, 2) + 0.0
    return (f"{value:+.2f}" if value else "0.00").replace("-", fmt.MINUS)


def _history_band(row) -> str:
    inside = "inside the range" if row["inside_band"] == "yes" else "outside the range"
    return f"±{float(row['band']) * 100:.2f}, {inside}"


def _span_name(row) -> str:
    if row["kind"] == "year":
        return f"{row['span']}, from February" if int(row["months"]) < 12 else str(row["span"])
    first, last = str(row["first_month"]), str(row["last_month"])
    return f"{_month_name(first)} to {_month_name(last)}"


def _history_table(history: pd.DataFrame) -> str:
    """One table of every span of every comparator, in blocks by comparator: the whole test and the two periods per
    year, then each calendar year, each block headed by its unit."""
    columns = ["Span", "Difference", "Split effect", "Dollar effect", "US stock market effect", "Compounding", "Volatility",
               "Worst fall", "Range chance alone produces"]  # fmt: skip
    numeric = set(columns[1:])
    head = "".join(f'<th class="num">{_esc(c)}</th>' if c in numeric else f"<th>{_esc(c)}</th>" for c in columns)
    body = []
    for name in HISTORY_NAME:
        own = history[history["comparator"] == name]
        for kinds, unit in ((("whole", "period"), "points a year"), (("year",), "points")):
            rows = own[own["kind"].isin(kinds)]
            label = (f"{HISTORY_NAME[name]} against 70/30, " + ("the whole test and two periods" if unit == "points a year"
                     else "calendar years") + f", in {unit}, with volatility and worst fall in per cent")  # fmt: skip
            body.append(f'<tr class="group"><td colspan="{len(columns)}"><b>{_esc(label)}</b></td></tr>')
            for _, r in rows.iterrows():
                cells = [_span_name(r), _pp(r["difference"]), _pp(r["split"]), _pp(r["dollar"]), _pp(r["us_stock_market"]),
                         _pp(r["compounding"]), fmt.pct(r["volatility"]), fmt.pct(r["worst_fall"]), _history_band(r)]  # fmt: skip
                body.append("<tr>" + "".join(f'<td class="num">{_esc(v)}</td>' if c in numeric else f"<td>{_esc(v)}</td>"
                                             for c, v in zip(columns, cells)) + "</tr>")  # fmt: skip
    return (f'<div class="tw"><div class="tablewrap"><table class="history"><thead><tr>{head}</tr></thead>'
            f'<tbody>{"".join(body)}</tbody></table></div></div>')


def _history_windows(windows: pd.DataFrame) -> tuple:
    """The difference per year of each comparator over rolling windows of ten calendar years, at each window's
    last year, with the windows' effects, volatility, worst fall and range in its table."""
    traces, annotations, ends = [], [], {}
    for name, label in HISTORY_NAME.items():
        own = windows[windows["comparator"] == name]
        x, y = list(own["last_year"]), [fmt.rounded(v * 100, 2) for v in own["difference"]]
        hover = [f"{int(r['first_year'])} to {int(r['last_year'])}<br>{label}: {_pp(r['difference'])} points a year<br>"
                 f"Range: {_history_band(r)}<br>Volatility {fmt.pct(r['volatility'])}, worst fall {fmt.pct(r['worst_fall'])}"
                 for _, r in own.iterrows()]  # fmt: skip
        traces.append({"type": "scatter", "mode": "lines+markers", "name": label, "x": x, "y": y,
                       "line": {"color": HISTORY_ROLE[name], "width": 2}, "marker": {"size": 6, "color": HISTORY_ROLE[name]},
                       **_hover(hover)})  # fmt: skip
        ends[name] = float(own["difference"].iloc[-1]) * 100 if len(own) else 0.0
    values = [v * 100 for v in windows["difference"]] + [0.0]
    placed = _spread(ends, 0.065 * (max(values) - min(values)))
    for name, label in HISTORY_NAME.items():
        if len(windows[windows["comparator"] == name]):
            annotations.append({**_label(int(windows["last_year"].max()), fmt.rounded(placed[name], 2), label,
                                         role=HISTORY_ROLE[name]), "xshift": 6})  # fmt: skip
    layout = {"showlegend": False, "annotations": annotations, "shapes": [_hline(0, "@ink")], "margin": {"r": 200},
              "xaxis": {"title": {"text": "Last year of the ten-year window"}, "dtick": 2,
                        "range": [float(windows["last_year"].min()) - 0.5, float(windows["last_year"].max()) + 0.5]},
              "yaxis": {"title": {"text": "Points a year, comparator minus 70/30"}}}  # fmt: skip
    rows = [[f"{int(r['first_year'])} to {int(r['last_year'])}", HISTORY_NAME[r["comparator"]], _pp(r["difference"]),
             _pp(r["split"]), _pp(r["dollar"]), _pp(r["us_stock_market"]), _pp(r["compounding"]), fmt.pct(r["volatility"]),
             fmt.pct(r["worst_fall"]), _history_band(r)] for _, r in windows.iterrows()]  # fmt: skip
    columns = ["Window", "Comparator", "Difference, points a year", "Split effect", "Dollar effect", "US stock market effect",
               "Compounding", "Volatility", "Worst fall", "Range chance alone produces"]  # fmt: skip
    table = _table(columns, rows, numeric=tuple(columns[2:]), wrap_head=True)
    # On a phone the longest label takes two lines, so that it fits beside the plot.
    narrow = [{**a, "text": a["text"].replace("stock market at", "stock market<br>at"), "align": "left"} for a in annotations]
    chart = {"id": "history-windows", "view": "method", "traces": traces, "layout": layout,
             "layout_narrow": {"margin": {"r": 130}, "annotations": narrow, "yaxis": {"title": {"text": "Points a year"}},
                               "xaxis": {"title": {"text": "Last year of the window"}, "dtick": 4}}}  # fmt: skip
    return chart, table


def history_pane(page, history: pd.DataFrame, windows: pd.DataFrame) -> None:
    """The pane "History, 1999 to 2025": the split and the dollar effects of 70/30 against 100/0, 60/40
    and the US stock market at 70/30 on the allocation test's own series, history and in-sample."""
    if not len(history):
        return
    whole = history[history["kind"] == "whole"].iloc[0]
    first, last = _month_name(str(whole["first_month"])), _month_name(str(whole["last_month"]))
    tracking = {r["comparator"]: r["tracking_error"] for _, r in history[history["kind"] == "whole"].iterrows()}
    errors = _and([f"{v * 100:.2f} points a year for {k}" for k, v in tracking.items()])
    notes = (
        f"History, in-sample: the allocation test's own monthly euro series from {first} to {last}, with no contributions "
        "and no costs, each split rebalanced by the band of rule 5 at month ends. The comparators are 100/0 and 60/40 on "
        "the deciding series and the US stock market at 70/30, the test's US run, with the same bonds and the same band and "
        "French's US stock market in place of the deciding series' equity returns. Each row is the comparator's return minus 70/30's.",
        "The split effect is the difference in equity weight at the previous month end times the deciding series' return "
        "in US dollars minus the bonds' return, and the dollar effect is the same difference times the gap between that series' return "
        "in euro and in US dollars. For the US stock market at 70/30, the US stock market effect is its equity weight "
        "at the previous month end times the US market's return in dollars less the deciding series'. Both equity series "
        "are converted at the same rate, so that comparator's dollar effect holds the drift term and the conversion's cross "
        "term only, and the currencies inside the deciding series' dollar return stay in that return, as on the record. "
        "The split effect of the US stock market at 70/30 is nonzero because the two paths' equity weights drift apart between "
        "rebalancings, and the band triggers on different month ends when the two equity series differ.",
        "Calendar years are cumulative, in points, and 1999 runs from February. The whole test and the two periods are "
        "per year, in points a year: the difference of the two growth rates per year, with each effect as its monthly sum "
        "divided by the span's years. Compounding is the difference less the sum of the effects. It includes the "
        "volatility drag of the more volatile path, which is why it can carry either sign.",
        "The range chance alone produces is twice the tracking error against the comparator, from monthly differences, "
        "times the square root of the years for a calendar year, and divided by it for a longer span. Each comparator's "
        "tracking error, from monthly differences, is the standard deviation of its monthly return less 70/30's over the "
        f"whole test, times the square root of 12: {errors}. Volatility and the worst fall are the "
        "comparator's own within each span.",
    )  # fmt: skip
    table_card = _card("history", "History, in-sample: the split and the dollar effects of 70/30 against three comparators",
                       f"Monthly euro returns, {first} to {last}", "mandate/allocation_check_history.csv", plot=False,
                       kind="table", wide=True,
                       extra=_history_table(history) + "".join(f'<p class="note">{_esc(n)}</p>' for n in notes))  # fmt: skip
    chart, chart_table = _history_windows(windows)
    chart_card = _card("history-windows", "History, in-sample: the difference per year over rolling ten-year windows",
                       f"Monthly euro returns, {first} to {last}. Points a year, comparator minus 70/30",
                       "mandate/allocation_check_history_windows.csv", table=chart_table, wide=True, height=320,
                       note=("Each point is a window of ten calendar years, from 2000 to 2009 to 2016 to 2025, at its last "
                             "year: the comparator's growth per year minus 70/30's, in points a year. The test's 27 calendar "
                             "years, 1999 from February, give 17 overlapping windows of ten full years, so the chart smooths "
                             "and adds no evidence. The table gives each window's effects per year, the comparator's "
                             "volatility and worst fall, and the range chance alone produces."))  # fmt: skip
    page.charts.append(chart)
    page.add("method", f'<div class="wide ch-panes">{_pane(HISTORY_PANE[2], HISTORY_PANE[0], HISTORY_PANE[1], table_card + chart_card)}</div>')


def _other_projects() -> str:
    """The links to the other projects, in the wording of their cards on the site."""
    entries = "".join(f'<p><b>{_esc(title)}</b> {_esc(text)} '
                      + ", ".join(f'<a href="{_esc(url)}">{_esc(word)}</a>' for word, url in links) + "</p>"
                      for title, text, links in OTHER_PROJECTS)  # fmt: skip
    return f'<article class="card wide projects" id="method-projects"><h3>Other projects</h3>{entries}</article>'


# Simulations -----------------------------------------------------------------------------------------

SIMULATION_BASIS = "This is not the portfolio's record, which starts in October 2026."
SAMPLE = "the allocation test's monthly euro returns from February 1999 to December 2025"


def _one_in(share: float) -> str:
    """A share of paths as "one in N", N in words up to nine."""
    n = int(round(1 / share)) if share > 0 else 0
    return NUMBER_WORD.get(n, str(n)).lower() if n else "none"


def _month_end(month: str) -> str:
    return pd.Period(month, freq="M").end_time.strftime("%Y-%m-%d")


def _longer_blocks(checks: pd.DataFrame) -> str:
    """The sentence on block lengths of more than a year, from the check rows of 70/30 over ten years."""
    longer = checks[(checks["split"] == "70/30") & (checks["block_months"] > 12)].sort_values("block_months")
    if not len(longer):
        return ""
    months = _and([str(int(m)) for m in longer["block_months"]])
    shares = _and([f"{v * 100:.1f}" for v in longer["share_above_35"]])
    return (f"Blocks of {months} months, which keep the long falls whole, give {shares} per cent, so among blocks of a "
            "year or more the twelve-month figure is the low side. ")  # fmt: skip


def _bootstrap(page, boot):
    """The bootstrap of the allocation test: the worst fall of every split over resampled ten-year paths."""
    main = boot[(boot["horizon_years"] == 10) & (boot["block_months"] == 12)]
    five = boot[(boot["horizon_years"] == 5) & (boot["block_months"] == 12)].set_index("split")
    checks = boot[(boot["horizon_years"] == 10) & (boot["block_months"] != 12)]
    splits = list(main["split"])
    held = [s == "70/30" for s in splits]
    traces = []
    for chosen, role in ((False, "@other"), (True, "@accent")):
        xs, ys = [], []
        for (_, r), h in zip(main.iterrows(), held):
            if h == chosen:
                xs += [fmt.rounded(r["median_worst_fall"] * 100, 1), fmt.rounded(r["p95_worst_fall"] * 100, 1), None]
                ys += [r["split"], r["split"], None]
        traces.append({"type": "scatter", "mode": "lines", "x": xs, "y": ys, "line": {"color": role, "width": 3},
                       "hoverinfo": "skip", "showlegend": False})  # fmt: skip
    marks = ["@accent" if h else "@ink2" for h in held]
    traces.append({"type": "scatter", "mode": "markers", "name": "Median", "y": splits,
                   "x": [fmt.rounded(v * 100, 1) for v in main["median_worst_fall"]],
                   "marker": {"size": 10, "color": marks},
                   **_hover([f"{s}: median worst fall {fmt.pct(v)}" for s, v in zip(splits, main["median_worst_fall"])])})  # fmt: skip
    traces.append({"type": "scatter", "mode": "markers", "name": "95th percentile", "y": splits,
                   "x": [fmt.rounded(v * 100, 1) for v in main["p95_worst_fall"]],
                   "marker": {"size": 10, "symbol": "circle-open", "color": marks, "line": {"width": 2, "color": marks}},
                   **_hover([f"{s}: 95th percentile {fmt.pct(v)}" for s, v in zip(splits, main["p95_worst_fall"])])})  # fmt: skip
    traces.append({"type": "scatter", "mode": "markers", "name": "Allocation test, one path", "y": splits,
                   "x": [fmt.rounded(v * 100, 1) for v in main["worst_fall_one_path"]],
                   "marker": {"size": 11, "symbol": "diamond", "color": "@ink"},
                   **_hover([f"{s}: allocation test {fmt.pct(v)}" for s, v in zip(splits, main["worst_fall_one_path"])])})  # fmt: skip
    shapes = [_vline(35, "@status_breach"), _vline(40, "@status_breach")]
    annotations = [_label(35, 1, "35%", yref="paper", anchor="right", role="@status_breach", xshift=-4, yshift=8),
                   _label(40, 1, "40%", yref="paper", anchor="left", role="@status_breach", xshift=4, yshift=8)]  # fmt: skip
    layout = {"showlegend": True, "legend": {"orientation": "h", "x": 0, "y": -0.12, "yanchor": "top"},
              "yaxis": {"type": "category", "categoryorder": "array", "categoryarray": splits, "autorange": "reversed",
                        "title": {"text": "Split, equity/bonds"}},
              "xaxis": {"title": {"text": "Worst fall over 10 years, per cent"}, "rangemode": "tozero"},
              "shapes": shapes, "annotations": annotations, "margin": {"t": 24}}  # fmt: skip
    rows = [[r["split"], fmt.pct(r["worst_fall_one_path"]), fmt.pct(r["median_worst_fall"]), fmt.pct(r["p95_worst_fall"]),
             fmt.pct(r["share_above_35"]), fmt.pct(r["share_above_40"]), fmt.pct(five.loc[r["split"], "median_worst_fall"]),
             fmt.pct(five.loc[r["split"], "share_above_35"]), fmt.pct(five.loc[r["split"], "share_above_40"])]
            for _, r in main.iterrows()]  # fmt: skip
    columns = ["Split", "Allocation test", "Median, 10 years", "95th percentile, 10 years", "Above 35%, 10 years",
               "Above 40%, 10 years", "Median, 5 years", "Above 35%, 5 years", "Above 40%, 5 years"]  # fmt: skip
    table = _table(columns, rows, numeric=tuple(columns[1:]))
    check_rows = [[f"{int(r['block_months'])} months", fmt.pct(r["median_worst_fall"]), fmt.pct(r["p95_worst_fall"]),
                   fmt.pct(r["share_above_35"]), fmt.pct(r["share_above_40"])]
                  for _, r in pd.concat([main[main["split"] == "70/30"], checks]).sort_values("block_months").iterrows()]  # fmt: skip
    check_columns = ["Block length", "Median", "95th percentile", "Above 35%", "Above 40%"]
    table += '<p class="label">70/30 over 10 years, by block length</p>' + _table(check_columns, check_rows,
                                                                                  numeric=tuple(check_columns[1:]))  # fmt: skip
    share = main.set_index("split")["share_above_35"]
    paths = int(main["paths"].iloc[0])
    note = (f"Simulation on index returns, monthly, in euro, gross of costs and without contributions: {paths:,} paths of ten "
            f"years, each joining twelve-month blocks of {SAMPLE} that start at random months, with the band of rule 5 "
            "at each month end. The paths are resampled from the same returns, so they say nothing about years unlike "
            "those, and the split is set on this sample. Over ten years, 70/30 falls more than 35 per cent in about "
            f"one path in {_one_in(share['70/30'])}, and 60/40 in about one in {_one_in(share['60/40'])}. The table adds "
            f"five years and block lengths of 6, 24 and 36 months. {_longer_blocks(checks)}The results are an input to the review of the rules "
            f"in October 2027 and change no rule. {SIMULATION_BASIS}")  # fmt: skip
    page.add("method", _card("c25", "Simulated worst fall of each split over resampled ten-year paths",
             "Bootstrap of the allocation test, 10,000 paths", "mandate/simulation_bootstrap.csv", table=table, note=note,
             height=480, wide=True, anchor="method-bootstrap"),
             {"id": "c25", "traces": traces, "layout": layout,
              "layout_narrow": {"xaxis": {"title": {"text": "Worst fall, per cent"}}}})  # fmt: skip


def simulations(page, history, paths, monthly):
    """The Simulations view: the rules on the allocation test's returns, and the resampled paths."""
    if not len(history) or not len(paths):
        page.add("simulations", _card("c26", "Simulations", "", None, plot=False, wide=True,
                 empty="The simulation tables are not in mandate/."))
        return
    data = history.iloc[1:]
    x = [_month_end(m) for m in data["month"]]
    low, high = config.BAND
    band = data[data["band_order"] == "yes"]
    traces = [{"type": "scatter", "mode": "lines", "name": "Equity weight at the month end", "x": x,
               "y": [fmt.rounded(v * 100, 1) for v in data["equity_weight_before_top_up"]],
               "line": {"color": "@equity", "width": 1.5},
               **_hover([f"{fmt.month_words(m)}: {fmt.pct(v)}" for m, v in zip(data["month"], data["equity_weight_before_top_up"])])},
              {"type": "scatter", "mode": "markers", "name": "Band trade", "x": [_month_end(m) for m in band["month"]],
               "y": [fmt.rounded(v * 100, 1) for v in band["equity_weight_before_top_up"]],
               "marker": {"size": 11, "symbol": "diamond", "color": "@status_breach"},
               **_hover([f"{fmt.month_words(m)}: band trade, rule 5" for m in band["month"]])}]  # fmt: skip
    layout = {"showlegend": True, "yaxis": {"title": {"text": "Equity weight, per cent"}, "range": [60, 80], "dtick": 5},
              "xaxis": {"type": "date", "tickformat": "%Y", "hoverformat": "%B %Y"},
              "shapes": [{"type": "rect", "xref": "paper", "yref": "y", "x0": 0, "x1": 1, "y0": low * 100,
                          "y1": high * 100, "fillcolor": "@band", "line": {"width": 0}, "layer": "below"},
                         _hline(70, "@ink")]}  # fmt: skip
    orders = data["orders"].astype(int)
    outside = ((data["equity_weight_before_top_up"] < low) | (data["equity_weight_before_top_up"] > high)).sum()
    rows = [["Cycle days", fmt.count(len(data))],
            ["Cycle days with one trade", fmt.count((orders == 1).sum())],
            ["Cycle days with two trades", fmt.count((orders == 2).sum())],
            ["Cycle days with a band trade", fmt.count(len(band))],
            ["Months of the band trades", ", ".join(fmt.month_short(m) for m in band["month"])],
            ["Months with the equity weight outside the band before the top-up", fmt.count(outside)],
            ["Most trades on a cycle day, against the budget of five", fmt.count(orders.max())]]  # fmt: skip
    table = _table(["Count", "Value"], rows)
    note = (f"Simulation on index returns, monthly, in euro, gross of costs, with a starting amount of 100 and a top-up of "
            f"5 a month: {SAMPLE}, with the cycle at each month end in place of the 5th. The line is the equity weight at "
            "each month end, before the top-up. Each top-up buys the sleeve "
            "furthest below its target weight up to that weight, and the remainder buys the other sleeve (rule 4). The band "
            "of rule 5 then applies. Every purchase counts as a trade, whatever its size. The split is set on this "
            f"sample. {SIMULATION_BASIS}")  # fmt: skip
    page.add("simulations", _section("Mechanics simulation", "simulations-mechanics",
             sub="The rules applied to the allocation test's returns, for the counts of their trades"))  # fmt: skip
    page.add("simulations", _card("c26", "Simulation: the equity weight in its band under the rules, 1999 to 2025",
             "Monthly, February 1999 to December 2025", "mandate/simulation_history.csv", table=table, note=note,
             height=320, wide=True), {"id": "c26", "traces": traces, "layout": layout})  # fmt: skip

    # The historical line: growth of 100 and the fall from the previous peak, beside the target weights restored each month.
    series = (("The rules", "growth_rules", "drawdown_rules", "@accent"),
              ("Back to 70/30 on every cycle day", "growth_every_cycle_day", "drawdown_every_cycle_day", "@reference_b"))
    xs = [_month_end(m) for m in history["month"]]
    growth_traces, fall_traces = [], []
    for name, g, d, role in series:
        growth_traces.append({"type": "scatter", "mode": "lines", "name": name, "x": xs,
                              "y": [fmt.rounded(v, 1) for v in history[g]], "line": {"color": role, "width": 2},
                              **_hover([f"{fmt.month_words(m)}<br>{name}: {fmt.index(v)}" for m, v in zip(history["month"], history[g])])})
        fall_traces.append({"type": "scatter", "mode": "lines", "name": name, "x": xs,
                            "y": [fmt.rounded(-v * 100, 1) for v in history[d]], "line": {"color": role, "width": 2},
                            **_hover([f"{fmt.month_words(m)}<br>{name}: {fmt.pct(-v)} below the previous peak" for m, v in
                                      zip(history["month"], history[d])])})  # fmt: skip
    year_axis = {"type": "date", "tickformat": "%Y", "hoverformat": "%B %Y"}
    growth_layout = {"showlegend": True, "yaxis": {"title": {"text": "Growth of 100"}}, "xaxis": year_axis}
    deepest = max(10.0, 1.3 * float(-history[["drawdown_rules", "drawdown_every_cycle_day"]].min().min()) * 100)
    shapes, annotations, short_labels = _limit_lines(deepest, x=1, anchor="right")
    fall_layout = {"showlegend": True, "xaxis": year_axis, "shapes": shapes, "annotations": annotations,
                   "yaxis": {"title": {"text": "Per cent below the previous peak"}, "range": [deepest * FALL_AXIS_ROOM, -1]}}  # fmt: skip
    year_ends = history[(history["month"].str.endswith("-12")) | (history.index == 0) | (history.index == len(history) - 1)]
    rows = [[fmt.month_short(r["month"]) + (", start" if i == 0 else ""), fmt.index(r["growth_rules"]), fmt.index(r["growth_every_cycle_day"]),
             fmt.pct(-r["drawdown_rules"]), fmt.pct(-r["drawdown_every_cycle_day"])]
            for i, (_, r) in enumerate(year_ends.iterrows())]  # fmt: skip
    columns = ["Month", "The rules", "Every cycle day", "Fall, the rules", "Fall, every cycle day"]
    table = _table(columns, rows, numeric=tuple(columns[1:]))
    note = ("A simulation on index returns, and not the portfolio's record, which starts in October 2026. Gross of costs, "
            "with the starting amount of 100 and the top-up of 5 a month, and the rules applied at each month end. The split "
            "is set on this sample, so the simulation is in-sample. The index series run back before the two ETFs "
            "existed: the equity share class since 21 October 2011 and the bond share class since 19 February 2019. "
            "Time-weighted, with contributions removed. The table gives the year ends, and the months are in the source file.")  # fmt: skip
    page.add("simulations", _section("Historical simulation", "simulations-history",
             sub="Growth of 100 and the fall from the previous peak on the allocation test's returns"))  # fmt: skip
    page.add("simulations", _card("c27a", "Simulation: growth of 100 under the rules and with the target weights restored on "
             "every cycle day, 1999 to 2025", "Monthly, February 1999 to December 2025", "mandate/simulation_history.csv",
             table=table, note=note, height=320), {"id": "c27a", "traces": growth_traces, "layout": growth_layout})  # fmt: skip
    page.add("simulations", _card("c27b", "Simulation: fall from the previous peak under the rules and with the target "
             "weights restored on every cycle day, 1999 to 2025", "Monthly, February 1999 to December 2025",
             "mandate/simulation_history.csv", note="The same simulation as the growth of 100, month by month. " + SIMULATION_BASIS,
             height=320), {"id": "c27b", "traces": fall_traces, "layout": fall_layout,
                                      "layout_narrow": {"annotations": short_labels}})  # fmt: skip

    # The resampled paths, with the record drawn inside them from the first month end.
    years = [fmt.rounded(v, 4) for v in paths["years"]]
    band_trace = {"type": "scatter", "mode": "lines", "x": years, "line": {"width": 0}, "hoverinfo": "skip"}
    traces = [{**band_trace, "y": [fmt.rounded(v, 1) for v in paths["p05"]], "showlegend": False},
              {**band_trace, "y": [fmt.rounded(v, 1) for v in paths["p95"]], "fill": "tonexty", "fillcolor": "@fan_outer",
               "name": "5th to 95th percentile"},
              {**band_trace, "y": [fmt.rounded(v, 1) for v in paths["p25"]], "showlegend": False},
              {**band_trace, "y": [fmt.rounded(v, 1) for v in paths["p75"]], "fill": "tonexty", "fillcolor": "@fan_inner",
               "name": "25th to 75th percentile"},
              {"type": "scatter", "mode": "lines", "name": "Median", "x": years,
               "y": [fmt.rounded(v, 1) for v in paths["p50"]], "line": {"color": "@reference_a", "width": 2},
               **_hover([f"Month {int(m)}: median {fmt.index(v)}" for m, v in zip(paths["month"], paths["p50"])])},
              {"type": "scatter", "mode": "lines", "name": "Money paid in", "x": years,
               "y": [fmt.rounded(v, 1) for v in paths["paid_in"]], "line": {"color": "@ink2", "width": 1.5, "dash": "dash"},
               "hoverinfo": "skip"}]  # fmt: skip
    record = monthly[monthly["complete"] == "yes"] if len(monthly) else monthly
    if len(record):
        months = list(range(1, len(record) + 1))
        traces.append({"type": "scatter", "mode": "lines+markers", "name": "The record", "x": [m / 12 for m in [0] + months],
                       "y": [100.0] + [fmt.rounded(v, 1) for v in record["value_in_units"]],
                       "line": {"color": "@accent", "width": 2}, "marker": {"size": 7, "color": "@accent"},
                       "hoverinfo": "skip"})  # fmt: skip
        record_text = ("The record's path is drawn against the paths the sample implies. Its position among them says "
                       "where the market's draw has taken it and is not evidence about the rules, which a record of this "
                       "length cannot give.")  # fmt: skip
    else:
        record_text = "From the first month end, 31 October 2026, the record's own path is drawn among the paths."
    layout = {"showlegend": True, "legend": {"traceorder": "normal"},
              "xaxis": {"title": {"text": "Years from the first purchase"}, "range": [0, 10], "dtick": 1},
              "yaxis": {"title": {"text": "Units of the starting amount"}, "rangemode": "tozero"}}  # fmt: skip
    yearly = paths[paths["month"] % 12 == 0]
    rows = [[f"{int(r['month']) // 12}", fmt.index(r["paid_in"]), fmt.index(r["p05"]), fmt.index(r["p25"]),
             fmt.index(r["p50"]), fmt.index(r["p75"]), fmt.index(r["p95"])] for _, r in yearly.iterrows()]  # fmt: skip
    columns = ["Year", "Paid in", "5th", "25th", "Median", "75th", "95th"]
    table = _table(columns, rows, numeric=tuple(columns[1:]))
    note = ("These are resampled paths and not the portfolio's record: 10,000 paths of the portfolio's value over ten years "
            f"from the first purchase that reuse {SAMPLE} in random twelve-month blocks and assume nothing beyond them, so "
            "the percentiles say what that sample implies and not what will happen. Gross of costs, with the top-up of 5 a month and "
            "the rules applied at each month end, in units of the starting amount, 100. The split is set on this sample, so "
            f"the paths are in-sample. {record_text} A record below the 5th percentile is a question for the review of the rules "
            "in October 2027.")  # fmt: skip
    page.add("simulations", _section("Resampled paths", "simulations-paths",
             sub="The portfolio's value over paths resampled from the allocation test's returns"))  # fmt: skip
    page.add("simulations", _card("c28", "Resampled paths of the portfolio's value over ten years from the first purchase",
             "The same 10,000 paths as the bootstrap of the allocation test", "mandate/simulation_paths.csv", table=table,
             note=note, height=360, wide=True), {"id": "c28", "traces": traces, "layout": layout})  # fmt: skip


def _move_note(moves) -> str:
    """The sentence beside the implementation cost on each change of account: the difference between the units sold and
    the units bought again, valued at the net asset values of the purchase day, as a share of the portfolio's value."""
    if moves is None or not len(moves):
        return ""
    out = []
    for day, rows in moves.groupby("purchase_date", sort=True):
        when = fmt.day_words(str(day)[:10])
        total = rows["total_bps"].iloc[0]
        figure = ("is given here once the net asset values of that day are published" if pd.isna(total) else
                  f"is {fmt.bps(float(total), signed=False)} of the portfolio's value")  # fmt: skip
        out.append(f" The change of account, the move of the portfolio to a new account with the same broker, ended with "
                   f"the purchases of {when}. The difference between the units it sold and the units it bought again with the proceeds of the sale, "
                   f"valued at the net asset values of that day, {figure}. The line also holds the days in cash between "
                   "the sale and the purchases.")  # fmt: skip
    return "".join(out)


def _history(path: str) -> str:
    return f'<a href="{config.REPOSITORY_URL}/commits/main/{path}">the commit of {_esc(path)}</a>'


def _report_html(text: str) -> tuple:
    """A cycle report as HTML: its title, and its body with each table in a frame that scrolls."""
    import markdown

    title, _, body = text.strip().partition("\n")
    html_body = markdown.markdown(body, extensions=["tables"])
    html_body = html_body.replace("<table>", '<div class="tw"><div class="tablewrap"><table>').replace("</table>", "</table></div></div>")
    return title.lstrip("# ").strip(), html_body


def _quarterly_issues(root: Path = None) -> list:
    """The issues of the quarterly report under quarterly/, newest first, each as (issue number, period in
    words, figures as of, commit, page path, [(print date, pdf path)])."""
    root = Path(root or config.ROOT)
    found = []
    for name, path, pdfs in quarterly_module.issues(root):
        text = path.read_text(encoding="utf-8")
        number = re.search(r"Issue (\d+) &middot; Figures as of (\d{4}-\d\d-\d\d)", text)
        period = re.search(r"<h1>(.*?)</h1>", text)
        commit = re.search(r'<meta name="commit" content="([0-9a-f]+)">', text)
        prints = [(pdf.stem.split("_", 1)[1], pdf.relative_to(root).as_posix()) for pdf in pdfs]
        found.append((int(number.group(1)), html.unescape(period.group(1)), number.group(2), commit.group(1),
                      path.relative_to(root).as_posix(), prints))  # fmt: skip
    return found


def _log_quarterly(page, issues, orders):
    page.add("log", _section("Quarterly reports", "log-quarterly",
             sub="One report a quarter, kept as issued, with the PDF printed from it"))  # fmt: skip
    if not issues:
        empty = "The first report follows the first quarter end after the first purchase."
        if len(orders):
            first = pd.Timestamp(orders["date"].min())
            end = pd.Period(first, "Q").end_time.normalize()
            after = end + pd.Timedelta(days=1)
            day = trading_days.cycle_day(after.year, after.month)
            empty = (f"The first report covers {quarterly_module._period_words(first, end)} and is published after the "
                     f"cycle day of {fmt.day_words(day)}.")  # fmt: skip
        page.add("log", _card("quarterly", "Quarterly reports", "", None, plot=False, wide=True, empty=empty))
        return
    items = []
    for number, period, as_of, commit, path, prints in issues:
        pdfs = "".join(f' &middot; <a href="{_esc(pdf)}">PDF, printed {_esc(fmt.day_words(day))}</a>' for day, pdf in prints)
        items.append(f'<li><a href="{_esc(path)}">Issue {number}, {_esc(period)}</a>{pdfs}'
                     f'<span class="asof">Figures as of {_esc(fmt.day_words(as_of))}, from commit {_esc(commit)}</span></li>')  # fmt: skip
    page.add("log", '<article class="card wide quarterly"><h3>Quarterly reports</h3><p class="note">Each issue is built '
             "once from the tables at the commit it names and is never rebuilt."
             f'</p><ul class="issues">{"".join(items)}</ul>{_source_line("quarterly", "quarterly/")}</article>')  # fmt: skip


def _log_dated(page, dated):
    page.add("log", _section("Dated notes", "log-dated",
             sub="Each written and committed before a step the rules do not provide for, newest first"))  # fmt: skip
    if not dated:
        page.add("log", _card("dated", "Dated notes", "", None, plot=False, wide=True, empty="No dated note so far."))
        return
    for n in dated:
        path = f"notes/dated/{n.path.name}"
        body = "".join(f"<p>{_esc(para)}</p>" for para in n.body.split("\n\n"))
        page.add("log", f'<article class="card wide notebody"><h3>{_esc(n.title)}</h3>'
                 f'<p class="asof">Written {_esc(fmt.day_words(n.day))}. Committed in {_history(path)}</p>'
                 f'{body}{_source_line("dated", path)}</article>')  # fmt: skip


def _log_notes(page, notes_list, next_cycle):
    page.add("log", _section("Monthly notes", "log-notes", sub="Written after each cycle day, newest first"))
    if not notes_list:
        page.add("log", _card("notes", "Monthly notes", "", None, plot=False, wide=True,
                 empty=f"The first note follows the first cycle day, {next_cycle}."))  # fmt: skip
        return
    for n in notes_list:
        path = f"notes/{n.month}.md"
        body = "".join(f"<p>{_esc(para)}</p>" for para in n.body.split("\n\n"))
        page.add("log", f'<article class="card wide notebody"><h3>{_esc(pd.Period(n.month, "M").strftime("%B %Y"))}</h3>'
                 f'<p class="asof">Cycle day {_esc(fmt.day_words(n.cycle_day))}. Committed in {_history(path)}</p>'
                 f'<p class="figures">{_esc(n.figures)}</p>{body}{_source_line("notes", path)}</article>')  # fmt: skip


def _log_reports(page, reports, orders, next_cycle):
    page.add("log", _section("Cycle reports", "log-cycles",
             sub="Each rule that bears on the proposed trades, written before the trades, and the line after them"))  # fmt: skip
    if not reports:
        page.add("log", _card("cycles", "Cycle reports", "", None, plot=False, wide=True,
                 empty=f"The first cycle report is written on the first cycle day, {next_cycle}, before its trades."))  # fmt: skip
        return
    for month, text in sorted(reports.items(), reverse=True):
        path = f"cycles/{month}.md"
        title, body = _report_html(text)
        day = trading_days.cycle_day(int(month[:4]), int(month[5:]))
        on_day = orders[pd.to_datetime(orders["date"]).dt.date == day] if len(orders) else orders
        rows = [[r["sleeve"].capitalize(), r["side"], r["rule"], r["inside_rule_7_window"], r["bid_and_ask_recorded"]]
                for _, r in on_day.iterrows()]  # fmt: skip
        placed = (_table(["Sleeve", "Side", "Rule", "Inside 15:45 to 17:00", "Bid and ask recorded"], rows)
                  if rows else '<p class="note">No trade is in the record for this day.</p>')  # fmt: skip
        page.add("log", f'<article class="card wide report"><h3>{_esc(title)}</h3><p class="asof">Committed in {_history(path)}</p>'
                 f'<div class="reportbody">{body}</div><p class="label">The trades of {_esc(fmt.day_words(day))} in the record</p>{placed}'
                 f'{_source_line("cycles", (path, "outputs/orders.csv"))}</article>')  # fmt: skip


def _log_register(page, register):
    page.add("log", _section("Departures register", "log-departures", sub="Each departure from the rules, kept as it happened"))
    rows = [[fmt.day_short(r["date"]), r["rule"], r["what_happened"], r["consequence"]] for _, r in register.iterrows()] if len(register) else []
    table = _table(["Date", "Rule", "What happened", "Consequence"], rows, prose=True)
    page.add("log", _card("departures", "Departures register", "Every departure since the first purchase",
             "outputs/departures.csv", plot=False, wide=True, kind="table",
             empty=None if rows else "The register has no entry so far.").replace('<p class="source">', (table if rows else "") + '<p class="source">', 1))  # fmt: skip


def log(page, monthly, notes_list=(), reports=None, orders=pd.DataFrame(), register=pd.DataFrame(), next_cycle="",
        issues=(), now=None, dated=()):  # fmt: skip
    _log_dated(page, list(dated))
    _log_quarterly(page, list(issues), orders)
    _log_notes(page, list(notes_list), next_cycle)
    _log_reports(page, reports or {}, orders, next_cycle)
    _log_register(page, register)
    page.add("log", _section("Monthly table", "log-table", sub="Every figure behind the tiles and charts, by month"))
    if not len(monthly):
        page.add("log", _card("c24", "The monthly table", "", None, plot=False, wide=True, kind="table",
                 empty="The first row appears with the first valuation day."))
        return
    month = ("Month", lambda r: fmt.month_short(r["month"]) + ("" if r["complete"] == "yes" else " to date"))
    groups = [
        ("Returns and risk", [month, ("Last day", lambda r: fmt.day_short(r["last_day"])),
         ("Return", lambda r: fmt.pct(r["return_month"], True)),
         ("Since the first purchase", lambda r: fmt.pct(r["return_since_start"], True)),
         ("Money-weighted, cumulative", lambda r: fmt.pct(r["money_weighted_since_start"], True)),
         ("Money-weighted, per year", lambda r: fmt.pct(r.get("money_weighted_per_year"), True)),
         ("Drawdown", lambda r: fmt.pct(-r["drawdown"])),
         ("Worst fall to date", lambda r: fmt.pct(r["worst_fall_to_date"])),
         ("Volatility, 12 months", lambda r: fmt.pct(r["volatility_12m"]))]),
        ("Weights, trades and contributions", [month, ("Equity", lambda r: fmt.pct(r["weight_equity"])),
         ("Bonds", lambda r: fmt.pct(r["weight_bonds"])), ("Cash", lambda r: fmt.pct(r["weight_cash"])),
         ("Drift", lambda r: fmt.points(r["drift_points"])), ("Trades", lambda r: fmt.count(r["orders"])),
         ("Paid in, units", lambda r: fmt.index(r["contributions_in_units"])),
         ("Value, units", lambda r: fmt.index(r["value_in_units"])),
         ("Market effect", lambda r: fmt.pct(r["market_effect"], True)),
         ("Contribution", lambda r: fmt.pct(r["contribution_effect"], True))]),
        ("Costs, in basis points", [month, ("Commissions", lambda r: fmt.bps(r["commissions_bps"], False)),
         ("Half-spread", lambda r: fmt.bps(r["half_spread_bps"], False)),
         ("Price paid against net asset value", lambda r: fmt.bps(r["execution_against_nav_bps"], False)),
         ("Implementation cost of the month", lambda r: fmt.bps(r["implementation_cost_month_bps"], False)),
         ("Implementation cost, cumulative", lambda r: fmt.bps(r["implementation_cost_bps"]))]),
    ]  # fmt: skip
    tables = []
    for heading, columns in groups:
        names = [c for c, _ in columns]
        rows = [[f(r) for _, f in columns] for _, r in monthly.iterrows()]
        numeric = tuple(n for n in names[1:] if n != "Last day")
        tables.append(f'<p class="label">{_esc(heading)}</p>' + _table(names, rows, numeric=numeric,
                      rounding=heading.startswith("Weights")).replace("<table>", '<table class="headwrap">', 1))  # fmt: skip
    note = "Each chart's own table is under it, and every key figure is a cell of these tables or of outputs/portfolio_daily.csv."
    if len(_later_orders(orders, now)):
        note = ("Each chart's own table is under it, and every key figure is a cell of these tables or of outputs/portfolio_daily.csv, "
                "except that the trades figure also counts the trades placed after the last net asset values.")
    pending = _after_record(orders, now)
    if pending:
        note += f" {pending}"
    page.add("log", _card("c24", "The monthly table", "Months since the first purchase. Drawdown and worst fall are "
             "per cent below the previous peak. Volatility from month 12", "outputs/metrics_monthly.csv", plot=False, kind="table",
             wide=True, table=None, note=note).replace('<p class="note">', "".join(tables) + '<p class="note">', 1))  # fmt: skip


# The page ------------------------------------------------------------------------------------------


def _next_cycle_day(now_row) -> str:
    """The first cycle day after the date of the holdings, or on it."""
    day = _built(now_row).date()
    cycle = trading_days.cycle_day(day.year, day.month)
    if cycle < day:
        following = pd.Period(day, "M") + 1
        cycle = trading_days.cycle_day(following.year, following.month)
    return fmt.day_words(cycle)

TERM_LINE = re.compile(r"^- \*\*(.+?)\*\*: (.+)$")
TERMS_FILE = Path("guide") / "terms.md"


def terms_from(text: str, name: str) -> list:
    """The entries of a list of terms, each line reading '- **term**: definition'."""
    lines = [line.strip() for line in text.splitlines() if line.strip().startswith("- ")]
    found = [TERM_LINE.match(line) for line in lines]
    if not found or not all(found):
        raise ValueError(f"{name}: every entry must read '- **term**: definition'")
    return [(m.group(1)[0].upper() + m.group(1)[1:], m.group(2).replace("`", "")) for m in found]


def terms() -> list:
    """The full list of terms, guide/terms.md, which the page's footer and the guide's Terms show. The README's Terms
    section holds a short list, each entry the opening of the same term's entry here."""
    return terms_from((config.ROOT / TERMS_FILE).read_text(encoding="utf-8"), str(TERMS_FILE))


# Each view opens with the question it answers.
VIEW_LEADS = {
    "overview": "Where the portfolio stands against its rules.",
    "performance": "What the portfolio has returned since the first purchase, how that sets against its comparators, "
                   "what was paid in and what running it costs.",
    "portfolio": "What the portfolio holds, and how the rules keep the equity weight in its band.",
    "risk": "How far the portfolio could fall, estimated on index returns and simulated under the rules.",
    "method": "How the split and the two ETFs were chosen, the terms the dashboard uses, and the record of each month.",
}


def _part_leads() -> dict:
    """The line under each part's heading, as HTML, some with links to the part's sections."""
    leads = {
        "comparisons": _esc("The record beside comparators that receive the same contributions on the same days, each "
                            "with its volatility, its worst fall and the range chance alone produces over the same span."),
        "contributions": _esc("Money paid in against gains and losses, in units of the starting amount."),
        "costs": _esc("What running the portfolio costs, measured against reference portfolio A, which follows the same "
                      "rules at net asset value without costs."),
        "rebalancing": _esc("The equity weight against its band, and every trade against the rules."),
        "lookthrough": "The holdings of the two ETFs, weighted by each sleeve's weight in the portfolio, in three parts: "
                       + _link("lookthrough-equity", "the equity sleeve") + ", " + _link("lookthrough-bonds", "the bond sleeve")
                       + " and " + _link("lookthrough-portfolio", "the whole portfolio") + ", where currency exposure "
                       "combines both. " + _link("lookthrough-risk-section", "The risk of the whole portfolio")
                       + ", estimated on index returns, opens the Risk view.",
        "factors": _esc("The equity ETF's loadings on Kenneth French's developed-market factors."),
        "method": "How the split and the two ETFs were chosen, what the portfolio does not do, the data behind the charts, "
                  "the controls and the rules, in eight parts: " + _link("method-allocation", "the allocation test") + ", "
                  + _link("method-bootstrap", "its bootstrap") + ", "
                  + _link("method-correlation", "the correlation of the two sleeves") + ", "
                  + _link("method-not-done", "what the portfolio does not do and why") + ", "
                  + _link("method-selection", "the ETF selection") + ", " + _link("method-sources", "the data sources")
                  + ", " + _link("method-controls", "the controls") + " and " + _link("method-rules", "the rules") + ".",
        "glossary": _esc("The terms the dashboard uses, each with its definition."),
        "simulations": "The rules applied to the allocation test's returns and to paths resampled from them, in three parts: "
                       + _link("simulations-mechanics", "the mechanics simulation") + ", "
                       + _link("simulations-history", "the historical simulation") + " and "
                       + _link("simulations-paths", "the resampled paths")
                       + ". Every chart here is a simulation on index returns, gross of costs. None is the portfolio's "
                       "record, which starts in October 2026.",
        "log": "The record of each quarter and month, in five parts: " + _link("log-quarterly", "the quarterly reports")
               + ", " + _link("log-notes", "the monthly notes") + ", "
               + _link("log-cycles", "the cycle reports") + ", " + _link("log-departures", "the departures register")
               + " and " + _link("log-table", "the monthly table") + ", which holds every figure behind the key figures "
               "and charts.",
    }  # fmt: skip
    return leads


def _description() -> str:
    """The page's description and its preview's, with the target weights in force."""
    return (f"A real-money portfolio run under written rules, {_split_in_force()} equity and euro government bonds: "
            "allocation, rebalancing, costs, look-through and factor exposures.")
PREVIEW_IMAGE = config.PREVIEW_IMAGE


def _link_preview() -> str:
    """The tags that give a link to the page a title, a description and a picture, once the picture is in the root."""
    if not (config.ROOT / PREVIEW_IMAGE).exists():
        return ""
    width, height = quarterly_module.image_size(config.ROOT / PREVIEW_IMAGE)
    tags = [("property", "og:type", "website"), ("property", "og:title", "Rules-based portfolio"),
            ("property", "og:description", _description()), ("property", "og:url", config.DASHBOARD_URL),
            ("property", "og:image", config.DASHBOARD_URL + PREVIEW_IMAGE), ("property", "og:image:width", str(width)),
            ("property", "og:image:height", str(height)), ("name", "twitter:card", "summary_large_image")]  # fmt: skip
    return "".join(f'<meta {kind}="{key}" content="{_esc(value)}">\n' for kind, key, value in tags)


def _palette_css(palette: dict) -> str:
    """The palette's page colours as CSS variables. The page has one theme, light."""
    keys = ["plane", "surface", "ink", "ink2", "muted", "grid", "axis", "ring", "accent", "equity", "bonds"]
    return ":root { color-scheme: light; " + " ".join(f"--{k}: {palette['light'][k]};" for k in keys) + " }\n"


def _check_roles(charts: list, palette: dict) -> None:
    text = json.dumps(charts)
    if HEX.search(text):
        raise ValueError(f"a chart names a colour by value: {HEX.search(text).group(0)}")
    for role in set(re.findall(r'"@([a-z_0-9]+)"', text)):
        if role not in palette["light"]:
            raise ValueError(f"a chart asks for the colour role {role}, which site/palette.json does not define")


def _rules_html() -> str:
    """The rules as rules/RULES.md holds them. A date in a table cell, such as an amendment's day of commit, is
    written as 7 Oct 2026, as every date on the page is, and the file keeps its own form."""
    import markdown

    text = (config.ROOT / "rules" / "RULES.md").read_text()
    body = markdown.markdown(text, extensions=["tables"])
    body = re.sub(r"<h1>.*?</h1>", "", body, count=1)
    body = re.sub(r"<td>(\d{4}-\d{2}-\d{2})</td>", lambda m: f"<td>{fmt.day_short(m.group(1))}</td>", body)
    return body.replace("<table>", '<div class="tw"><div class="tablewrap"><table>').replace("</table>", "</table></div></div>")


# Source lines ---------------------------------------------------------------------------------------

SOURCE_MARK = re.compile("⸨source:([a-z0-9_-]+)⸩")
LEDGER = "the portfolio's ledger"
HELD = "the two ETFs' net asset values from iShares and Vanguard"
FX = "the ECB's euro reference rate"
BLEND = "MSCI ACWI and Vanguard's monthly factsheet for the index blend"
CALC = "author's calculations"
TEST = ("Kenneth French's data library, the ECB's euro reference rate, its yield curve and its ten-year government "
        "bond yield")
# The issuer of a comparator's fund, from the first words of the fund's name in method/comparator_funds.csv, and the
# order the source lines name the issuers in.
ISSUER_PREFIX = (("iShares", "iShares"), ("Vanguard", "Vanguard"), ("State Street", "State Street"), ("SPDR", "State Street"),
                 ("HSBC", "HSBC"), ("Xtrackers", "DWS"), ("HANetf", "HANetf"))  # fmt: skip
ISSUER_ORDER = ("iShares", "Vanguard", "State Street", "HSBC", "DWS", "HANetf")


def _issuer(fund: str) -> str:
    for prefix, issuer in ISSUER_PREFIX:
        if fund.startswith(prefix):
            return issuer
    raise ValueError(f"The fund {fund} has no issuer in site.ISSUER_PREFIX.")


def _count_word(n: int) -> str:
    return NUMBER_WORD.get(n, str(n)).lower()


def _source_line(key: str, files, before: str = "") -> str:
    """A source line in two parts: for readers, where the data come from, how they were calculated, how often and over
    which dates, what they cover and the currency, written in by the build from the tables (_bases); then the files
    that hold the numbers."""
    return f'<p class="source">{before}Source: ⸨source:{key}⸩ {_files(files)}.</p>'


def _fill_sources(sections: dict, bases: dict) -> None:
    """Write each source line's first part in its place. A source line without one stops the build."""
    def basis(match):
        key = match.group(1)
        if key not in bases:
            raise ValueError(f"The source line of {key} has no first part in site._bases.")
        return _esc(bases[key]) + "."
    for view, blocks in sections.items():
        sections[view] = [SOURCE_MARK.sub(basis, block) for block in blocks]


def _bases(out: dict, simulated: dict, correlation: tuple) -> dict:
    """The first part of every source line, from the tables the exhibit draws: the sources, the calculation, the
    frequency and dates, what the exhibit covers and the currency."""
    def day(x) -> str:
        return fmt.day_words(str(x)[:10])

    def month(x) -> str:
        return fmt.month_words(str(x)[:7])

    daily = out["portfolio_daily.csv"]
    base, last = daily["date"].iloc[0], daily["date"].iloc[-1]
    blend_days = daily.loc[daily["growth_index_blend"].notna(), "date"] if "growth_index_blend" in daily else pd.Series(dtype=str)
    blend = f", the index blend monthly from {day(blend_days.iloc[0])}" if len(blend_days) else ""
    summary = out.get("comparisons.csv", pd.DataFrame())
    first = (summary.set_index("comparator").loc["portfolio", "first_day"] if len(summary) else base)
    bench = summary.set_index("comparator").loc["benchmark", "first_day"] if "benchmark" in set(summary.get("comparator", [])) else None
    bench = f", the benchmark monthly from {day(bench)}" if isinstance(bench, str) else ""
    mag7 = summary.set_index("comparator").loc["mag7", "first_day"] if "mag7" in set(summary.get("comparator", [])) else None
    now = out["allocation_now.csv"].iloc[0]
    held_days = f"Daily from {day(base)}"
    monthly = out.get("metrics_monthly.csv", pd.DataFrame())
    months = f"Monthly from {month(monthly['month'].iloc[0])}" if len(monthly) and monthly["month"].notna().any() else "Monthly"
    orders = out["orders.csv"]
    impl = out["implementation_cost.csv"]
    own = out.get("cost_of_ownership.csv", pd.DataFrame())
    kids = _and([day(d) for d in sorted(set(own["document_date"].dropna()))]) if len(own) else ""
    fees = out.get("comparison_fees.csv", pd.DataFrame())
    bank = fees.loc[fees["comparator"] == "bank_offensief", "dated"] if len(fees) else pd.Series(dtype=str)
    vanguard_sheets = fees.loc[fees["comparator"].str.startswith("lifestrategy"), "dated"] if len(fees) else pd.Series(dtype=str)
    market = out.get("comparison_market.csv", pd.DataFrame())
    region = out["lookthrough_equity_region.csv"]
    bond_country = out["lookthrough_bonds_country.csv"]
    rating = out["lookthrough_bonds_rating.csv"]
    equity_at, bonds_at, sheet_at = (day(region["holdings_as_of"].iloc[0]), day(bond_country["holdings_as_of"].iloc[0]),
                                     day(rating["holdings_as_of"].iloc[0]))  # fmt: skip
    weights_at = day(now["weights_as_of"])
    loadings, rolling = out["factor_loadings.csv"], out["factor_rolling.csv"]
    weekly = loadings[loadings["method"] == "weekly"].iloc[0]
    components = out.get("risk_components.csv", pd.DataFrame())
    window = (f"{month(components['window_start'].iloc[0])} to {month(components['window_end'].iloc[0])}"
              if len(components) else "")  # fmt: skip
    stress = out.get("stress.csv", pd.DataFrame())
    test_only = _and(list(stress.loc[stress["series"] != "the components", "episode"])) if len(stress) else ""
    path = simulated["history"]["month"] if len(simulated["history"]) else pd.Series(["1999-01", "1999-02", "2025-12"])
    test_span = f"{month(path.iloc[1])} to {month(path.iloc[-1])}"
    boot = simulated["bootstrap"]
    paths = f"{int(boot['paths'].iloc[0]):,}" if len(boot) else ""
    test_corr, etf_corr = correlation
    selection = pd.concat([pd.read_csv(config.METHOD_DIR / n) for _, n in SELECTIONS])
    sheets = selection["factsheet_date"].dropna()
    ranked = pd.read_csv(config.METHOD_DIR / "selection_tracking_difference.csv")
    attribution = out.get("attribution.csv", pd.DataFrame())
    look = (f"the iShares holdings of {equity_at}, {LEDGER}, {HELD}, {FX} and {CALC}. Holdings of {equity_at} at the "
            f"weights of {weights_at}, the equity ETF's holdings, per cent of the portfolio")  # fmt: skip
    bonds = (f"the Vanguard holdings of {bonds_at}, {LEDGER}, {HELD}, {FX} and {CALC}. Holdings of {bonds_at} at the weights "
             f"of {weights_at}, the bond ETF's holdings, per cent of the portfolio")  # fmt: skip
    risk_head = (f"MSCI's month-end levels of its four regional indices in euro, the ECB's yield curve, the look-through "
                 f"weights from the iShares and Vanguard holdings, and {CALC}")  # fmt: skip
    groups = "four equity regions and three bond maturity groups"
    risk = f"{risk_head}. Monthly, {window}, {groups}, EUR"
    risk_summary = out.get("risk_summary.csv", pd.DataFrame())
    both_windows = (f"{risk_head}. Monthly, {month(risk_summary['earlier_window_start'].iloc[0])} to "
                    f"{month(risk_summary['earlier_window_end'].iloc[0])} and {month(risk_summary['window_start'].iloc[0])} "
                    f"to {month(risk_summary['window_end'].iloc[0])}, {groups}, EUR"
                    if len(risk_summary) and "earlier_window_start" in risk_summary
                    and risk_summary["earlier_window_start"].notna().iloc[0] else risk)  # fmt: skip
    test = f"{TEST}, and {CALC}. Monthly, {test_span}"
    # Figures 4, 5 and 11 name the providers of the comparators they show, which enter by date.
    funds = pd.read_csv(config.METHOD_DIR / "comparator_funds.csv", dtype=str)
    fund_of = {k: list(g["fund"]) for k, g in funds.groupby("comparator")}
    equity_fund_of = {k: list(g["fund"]) for k, g in funds[funds["sleeve"] == "equity"].groupby("comparator")}
    alternative = references.alternative_fund()
    if alternative:
        fund_of["sp500"] = equity_fund_of["sp500"] = [alternative[0]]

    def issuers(names) -> str:
        return _and(sorted({_issuer(n) for n in names}, key=ISSUER_ORDER.index))

    by_comparator = summary.set_index("comparator") if len(summary) else pd.DataFrame(columns=["band"])

    def ends(keys) -> str:
        """For each comparator of a table whose net asset values stop before the record's last day, the date of its
        last value, after the table's period."""
        out = []
        for k in keys:
            status = by_comparator.loc[k, "status"] if k in by_comparator.index and "status" in by_comparator else None
            if isinstance(status, str) and re.fullmatch(r"net asset values (?:of \S+ )?only to \d{4}-\d{2}-\d{2}", status):
                name = re.sub(r"^The ", "the ", str(by_comparator.loc[k, "name"]))
                out.append(f"{name} to {day(status.split()[-1])}")
        return "".join(f", {x}" for x in out)

    shown = [k for k in by_comparator.index if k != "portfolio" and not pd.isna(by_comparator.loc[k, "band"])]
    benchmark_shown = "benchmark" in shown
    differences = (f"{LEDGER}, the net asset values of the funds held and compared from "
                   + issuers(["iShares", "Vanguard"] + [f for k in shown for f in fund_of.get(k, [])])
                   + (", MSCI ACWI and Vanguard's monthly factsheet for the benchmark" if benchmark_shown else "")
                   + ", the ECB's euro reference rate" + (" and euro short-term rate" if "savings" in shown else "")
                   + (", the weights of Doeswijk, Lam and Swinkels (2024)" if "market_portfolio" in shown else "")
                   + f", and {CALC}. Daily from the first purchase on {day(first)}" + (bench if benchmark_shown else "")
                   + ", each comparator with a range, EUR")  # fmt: skip
    effects = out.get("comparison_effects.csv", pd.DataFrame())
    with_effects = set(effects.loc[effects["period"] == "record", "comparator"]) if len(effects) else set()
    in_effects = [k for k in by_comparator.index if k not in ("portfolio", "benchmark") and k in with_effects]
    lifestrategy = any(k.startswith("lifestrategy") for k in in_effects)
    # Region weights come from the holdings of the equity fund held and of the MSCI World and first-ranked funds; a
    # LifeStrategy fund's equity part takes the regions of the held fund and the MSCI World fund.
    holders = {k for k in in_effects if k in ("msci_world", "first_ranked")} | ({"msci_world"} if lifestrategy else set())
    effects_line = (f"{LEDGER}, the net asset values of the funds held and compared, MSCI's daily levels of its four "
                    "regional indices in euro, the holdings of "
                    + issuers(["iShares"] + [f for k in sorted(holders) for f in equity_fund_of.get(k, [])])
                    + (", Vanguard's monthly factsheets for the LifeStrategy funds" if lifestrategy else "")
                    + (", the weights of Doeswijk, Lam and Swinkels (2024)" if "market_portfolio" in in_effects else "")
                    + ", the ECB's euro reference rate" + (", euro short-term rate and" if "savings" in in_effects else " and")
                    + f" yield curve, and {CALC}. Daily from the first purchase on {day(first)}, summed by month, each "
                    "comparator with a range, EUR")  # fmt: skip
    classes = pd.read_csv(config.METHOD_DIR / "market_portfolio_weights.csv")["asset_class"].nunique()
    in_funds = (f"{_count_word(classes)} asset classes in "
                f"{_count_word(market['isin'].nunique() if len(market) else 0)} funds")  # fmt: skip
    currency = out.get("lookthrough_currency.csv", pd.DataFrame())
    currency_at = day(currency["holdings_as_of"].iloc[0]) if len(currency) else equity_at
    currency_weights = day(currency["weights_as_of"].iloc[0]) if len(currency) else weights_at
    daily_loadings = loadings[loadings["method"].str.startswith("daily")]
    in_table = (f", and in the table daily returns from {day(daily_loadings['window_start'].iloc[0])}, "
                f"{int(daily_loadings['observations'].iloc[0])} days" if len(daily_loadings) else "")  # fmt: skip
    if len(boot):
        main_horizon, main_block = boot["horizon_years"].iloc[0], boot["block_months"].iloc[0]
        horizons = sorted(set(boot["horizon_years"]) - {main_horizon})
        other_blocks = boot[boot["block_months"] != main_block]
        boot_extra = (", with paths of " + _and([f"{_count_word(int(h))}" for h in horizons]) + " years" if horizons else "")
        if len(other_blocks):
            boot_extra += ((" and, for " if horizons else ", for ") + _and(sorted(set(other_blocks["split"]))) + ", blocks of "
                           + _and([str(int(b)) for b in sorted(set(other_blocks["block_months"]))]) + " months")
        boot_extra += " in the table" if boot_extra else ""
    else:
        boot_extra = ""
    bases = {
        "key-figures": f"{LEDGER}, {HELD}, {FX} and {CALC}. {held_days}, two UCITS ETFs and cash, EUR",
        "c2": f"{LEDGER}, {HELD}, {FX} and {CALC}. At the close of {weights_at}, two UCITS ETFs and cash, EUR",
        "c4": f"{LEDGER}, {HELD}, {FX}, {BLEND}, and {CALC}. {held_days}{blend}, two UCITS ETFs, EUR",
        "c3": f"{LEDGER}, {HELD}, {FX}, {BLEND}, and {CALC}. {held_days}{blend}, two UCITS ETFs, EUR",
        "comparisons": (f"{LEDGER}, the net asset values of the funds held and compared from iShares, Vanguard, State "
                        "Street, HSBC, DWS and HANetf, MSCI ACWI and Vanguard's monthly factsheet for the benchmark, the "
                        "ECB's euro reference rate and euro short-term rate, the weights of Doeswijk, Lam and Swinkels "
                        f"(2024), Rabobank's cost overview, and {CALC}. Daily from the first purchase on {day(first)}{bench}, "
                        f"the portfolio and {len(summary) - 1} comparators, EUR"),
        "comparisons-differences": differences,
        "comparisons-same-rules": (f"{LEDGER}, {HELD}, State Street's for the first-ranked equity fund, {FX}, MSCI ACWI "
                                   f"and Vanguard's monthly factsheet for the benchmark, and {CALC}. {held_days}{bench}"
                                   + ends(["first_ranked"]) + ", the benchmark and three comparators, EUR"),
        "comparisons-splits": f"{LEDGER}, {HELD}, {FX} and {CALC}. {held_days}, the two ETFs at four other splits, EUR",
        "comparisons-one-fund": (f"{LEDGER}, {HELD}, the six funds' net asset values from HSBC, State Street, Vanguard, "
                                 f"DWS and HANetf, {FX} and {CALC}. {held_days}"
                                 + (f", the Mag7 fund from {day(mag7)}" if isinstance(mag7, str) else "")
                                 + ends(["sp500", "msci_world", "lifestrategy_60", "lifestrategy_80", "nasdaq100", "mag7"])
                                 + ", six single funds, EUR"),
        "comparisons-selection": (f"the issuers' factsheets of {month(sheets.min())} to "
                                  f"{month(sheets.max())} and {CALC}. Calendar years "
                                  f"{selection['year'].min()} to {selection['year'].max()}, UCITS ETFs on the S&P 500, "
                                  "the MSCI World and the Nasdaq-100, percentage points"),
        "comparisons-market": (f"{LEDGER}, {HELD}, the class funds' net asset values from iShares and State Street, "
                               "with the distributions of the aggregate fund, the weights of Doeswijk, Lam and Swinkels "
                               f"(2024), {FX} and {CALC}. {held_days}" + ends(["market_portfolio"]) + f", {in_funds}, EUR"),
        "comparisons-market-weights": ((f"the weights of Doeswijk, Lam and Swinkels (2024), version 6, the class funds' "
                                        f"factsheets and net asset values from iShares and State Street, {FX} and {CALC}. "
                                        f"Weights of {day(market['published_as_of'].iloc[0])}, carried to "
                                        f"{day(market['start_as_of'].iloc[0])} and held to {day(market['current_as_of'].iloc[0])}, "
                                        f"{in_funds}, EUR") if len(market) else ""),
        "comparisons-savings": (f"{LEDGER}, {HELD}, the ECB's euro short-term rate and euro reference rate, and {CALC}. "
                                f"{held_days}, the contributions held at the rate, EUR"),
        "comparisons-managed": ((f"Rabobank's cost overview of Rabo Beheerd Beleggen Basis of {month(bank.iloc[0])}, "
                                 f"Vanguard's monthly factsheets of {day(vanguard_sheets.iloc[0])}, the two ETFs' key "
                                 f"information documents of {kids}, {LEDGER}, {HELD}, {FX} and {CALC}. Costs a year at the "
                                 "latest documents, the implementation cost since the first purchase, four portfolios, "
                                 "basis points") if len(bank) and len(vanguard_sheets) else ""),
        "comparisons-effects": effects_line,
        "c9": f"{LEDGER}, {HELD}, {FX} and {CALC}. {held_days}, two UCITS ETFs and cash, units of the starting amount",
        "c10": f"{LEDGER}, {HELD}, {FX} and {CALC}. {months}, two UCITS ETFs and cash, EUR",
        "c7": (f"{LEDGER}, with each trade's price and fee from the broker's confirmation and the Tradegate bid and ask "
               f"saved before it, {HELD}, {FX} and {CALC}. {months}, every trade, basis points of the portfolio"),
        "c8": (f"{LEDGER}, {HELD}, {FX} and {CALC}. Daily from {day(impl['date'].iloc[0])}, the portfolio against "
               "reference portfolio A, basis points"),
        "ownership": (f"the two ETFs' key information documents of {kids}, {LEDGER}, {HELD}, {FX} and {CALC}. Ongoing "
                      f"costs at the weights of {weights_at}, the implementation cost from {day(impl['date'].iloc[0])}, "
                      "two UCITS ETFs, basis points"),
        "c5": f"{LEDGER}, {HELD}, {FX} and {CALC}. {held_days}, with every trade, two UCITS ETFs and cash, EUR",
        "c6": (f"{LEDGER} and {CALC}. Every trade since {day(orders['date'].min())}, counted by month"
               if len(orders) else f"{LEDGER}. Every trade, counted by month"),
        "c11a": look.replace(f"{FX} and {CALC}.", f"{FX}, MSCI's market classification and {CALC}.", 1),
        "c11b": look,
        "c12": look,
        "c14": look,
        "c13": (f"the iShares holdings of {currency_at}, {LEDGER}, {HELD}, {FX} and {CALC}. Holdings of {currency_at} at "
                f"the weights of {currency_weights}, the equity ETF's holdings by currency with the bond ETF and cash in "
                "euro, per cent of the portfolio by sleeve"),
        "c15": bonds,
        "c16": bonds.replace(f"{FX} and {CALC}.", f"{FX}, Vanguard's monthly factsheet of {sheet_at} for the "
                             f"duration, and {CALC}.", 1),
        "c17": (f"Vanguard's monthly factsheet of {sheet_at}, {LEDGER}, {HELD}, {FX} and {CALC}. Ratings of {sheet_at} at the "
                f"weights of {weights_at}, the bond ETF, per cent of the portfolio"),
        "c18": (f"the daily developed-market five factors and momentum of Kenneth French's data library, the equity ETF's "
                f"net asset values from iShares, and {CALC}. Weekly returns, {day(weekly['window_start'])} to "
                f"{day(weekly['window_end'])}, {int(weekly['observations'])} weeks{in_table}, the equity ETF, USD"),
        "c19": (f"the daily developed-market five factors and momentum of Kenneth French's data library, the equity ETF's "
                f"net asset values from iShares, and {CALC}. Weekly returns in 36-month windows ending "
                f"{month(rolling['window_end'].min())} to {month(rolling['window_end'].max())}, the equity ETF, USD"),
        "attribution": (f"{LEDGER}, {HELD}, {FX}, {BLEND}, and {CALC}. Month ends"
                        + (f", {day(attribution['period_start'].iloc[0])} to {day(attribution['period_end'].iloc[0])}"
                           if len(attribution) else "") + ", two UCITS ETFs, EUR"),
        "c30": risk, "c31": risk, "c32": both_windows,
        "risk-tiles": (risk_head.replace(f", and {CALC}", ", the target weights of rule 1 for the benchmark, the "
                                         f"bootstrap of the allocation test, and {CALC}", 1)
                       + f". Monthly, {window}, {groups}, and for the bootstrap {test_span} on the allocation test's two "
                       "series, EUR"),
        "risk-tail": risk,
        "stress": ((f"MSCI's month-end levels of its four regional indices in euro and the ECB's yield curve, the "
                    f"allocation test's two series for {test_only}, the look-through weights of {weights_at}, and {CALC}. "
                    f"Monthly, {NUMBER_WORD[len(stress)].lower()} episodes from {month(stress['from_month_end'].min())} to "
                    f"{month(stress['to_month_end'].max())}, today's portfolio, EUR") if len(stress) else ""),
        "c26": f"{test}, the allocation test's deciding series and euro government bond series, EUR",
        "c27a": f"{test}, the allocation test's deciding series and euro government bond series, EUR",
        "c27b": f"{test}, the allocation test's deciding series and euro government bond series, EUR",
        "c28": (f"{TEST}, and {CALC}. Monthly returns of {test_span} resampled in blocks of 12 months into {paths} paths "
                "of ten years from the first purchase, with the top-up and the rules, units of the starting amount"),
        "c21": f"{test}, the deciding series and the US series beside euro government bonds, EUR",
        "c33": f"{test}, the deciding series and the US series beside euro government bonds, EUR",
        "c25": (f"{TEST}, and {CALC}. Monthly returns of {test_span} resampled in blocks of 12 months into {paths} paths "
                f"of ten years, every split from 40/60 to 100/0{boot_extra}, EUR"),
        "c29": ((f"{TEST}, {HELD}, and {CALC}. Monthly, 36-month windows ending {month(test_corr['window_end'].iloc[0])} "
                 f"to {month(test_corr['window_end'].iloc[-1])} on the allocation test's series and "
                 f"{month(etf_corr['window_end'].iloc[0])} to {month(etf_corr['window_end'].iloc[-1])} on the two ETFs, EUR")
                if len(test_corr) and len(etf_corr) else ""),
        "c34": (f"{LEDGER}, {HELD}, HSBC's net asset values for the S&P 500 fund, {FX} and {CALC}. {held_days}, "
                "reference portfolio A and the S&P 500 alternative, EUR"),
        "history": f"{test}, 70/30 against 100/0, 60/40 and the US stock market at 70/30, EUR",
        "history-windows": f"{test}, 70/30 against 100/0, 60/40 and the US stock market at 70/30, EUR",
        "c22": (f"the issuers' factsheets of {month(ranked['factsheet_date'].dropna().min())} to "
                f"{month(ranked['factsheet_date'].dropna().max())} and {CALC}. Calendar years {ranked['year'].min()} to "
                f"{ranked['year'].max()}, the equity and bond ETFs that pass the rules' criteria, percentage points"),
        "sources": "each provider's own publication, read on the date shown. At each build, every source of the record",
        "controls": "the controls the portfolio is run with, in a fixed table. Each control at its own frequency, with its evidence",
        "departures": f"{LEDGER} checked against the rules, and {CALC}. Each departure since the first purchase",
        "c24": f"{LEDGER}, {HELD}, {FX} and {CALC}. {months}, two UCITS ETFs and cash, EUR",
        "quarterly": "each issue, built once from the tables of the commit it names. Quarterly",
        "notes": "the monthly note, written by hand after each cycle day, with its line of figures from the record. Monthly",
        "dated": "the dated note, written by hand and committed before the step it fixes. On the day written",
        "cycles": ("the cycle report, which the program writes on the cycle day before any trade, and the trades from "
                   f"{LEDGER}. Monthly, on each cycle day"),
    }
    bases["comparisons-ladder"] = bases["comparisons-differences"]
    return {k: v for k, v in bases.items() if v}


def _us_share(out: dict) -> str:
    """The United States' share of the equity sleeve in the look-through, in whole per cent, for the sentences of the
    dashboard and the guide that give it."""
    country = out.get("lookthrough_equity_country.csv", pd.DataFrame())
    row = country[country["country"] == "United States"] if len(country) else country
    if not len(row):
        raise ValueError("outputs/lookthrough_equity_country.csv has no row for the United States")
    return f"{float(row['share_of_sleeve'].iloc[0]) * 100:.0f}"


def build(out_dir: Path = None) -> Path:
    out = {p.name: pd.read_csv(p) for p in sorted(config.OUTPUTS_DIR.glob("*.csv"))}
    palette = json.loads((config.SITE_DIR / "palette.json").read_text())
    daily, monthly = out["portfolio_daily.csv"], out.get("metrics_monthly.csv", pd.DataFrame())
    if "month" in monthly and monthly["month"].isna().all():
        monthly = pd.DataFrame()
    orders = out["orders.csv"]
    page = Page()
    overview(page, daily, monthly, out["allocation_now.csv"], orders, out.get("cost_of_ownership.csv", pd.DataFrame()))
    now_row = out["allocation_now.csv"].iloc[0]
    rebalancing(page, daily, orders, out["band_events.csv"], out["compliance.csv"], monthly, now_row)
    costs(page, monthly, out["implementation_cost.csv"], daily, out.get("change_of_account.csv", pd.DataFrame()))
    _cost_of_ownership(page, out.get("cost_of_ownership.csv", pd.DataFrame()), out["implementation_cost.csv"], monthly, orders,
                       now_row)  # fmt: skip
    contributions(page, daily, monthly)
    comparisons_part(page, out.get("comparisons.csv", pd.DataFrame()), out.get("comparisons_daily.csv", pd.DataFrame()),
                     out.get("comparison_effects.csv", pd.DataFrame()), out.get("comparison_fees.csv", pd.DataFrame()),
                     out.get("comparison_regions.csv", pd.DataFrame()), out.get("comparison_market.csv", pd.DataFrame()))
    lookthrough(page, out)
    risk_view(page, out, _read("simulation_bootstrap.csv", config.ROOT / "mandate"), monthly)
    factor_view(page, out["factor_loadings.csv"], out["factor_rolling.csv"], daily["date"].iloc[-1])
    _attribution(page, out.get("attribution.csv", pd.DataFrame()), daily["date"].iloc[-1])
    allocation = pd.read_csv(config.ROOT / "mandate" / "allocation_check_results.csv")
    selection = pd.read_csv(config.METHOD_DIR / "selection_tracking_difference.csv")
    simulated = {name: _read(f"simulation_{name}.csv", config.ROOT / "mandate") for name in ("bootstrap", "history", "paths")}
    correlation = (_read("sleeve_correlation.csv", config.ROOT / "mandate"), out.get("etf_correlation.csv", pd.DataFrame()))
    us_test = _read("allocation_check_us_results.csv", config.ROOT / "mandate")
    not_done = None if not len(us_test) else {
        "us_test": us_test, "daily": daily, "fund": references.alternative_fund()[0], "period": _test_period(),
        "added": _first_commit_day(ADDED_WITH, _built(now_row)),
        "periods": _read("allocation_check_us_periods.csv", config.ROOT / "mandate"),
        "history": _read("allocation_check_history.csv", config.ROOT / "mandate"),
        "history_windows": _read("allocation_check_history_windows.csv", config.ROOT / "mandate"),
        "us_share": _us_share(out)}  # fmt: skip
    method(page, allocation, selection, _rules_html(), out["sources.csv"], simulated["bootstrap"], correlation,
           _read("controls.csv", config.METHOD_DIR), not_done)  # fmt: skip
    simulations(page, simulated["history"], simulated["paths"], monthly)
    reports = {p.stem: p.read_text(encoding="utf-8") for p in sorted(config.CYCLES_DIR.glob("*.md"))} if config.CYCLES_DIR.exists() else {}
    log(page, monthly, notes_module.read(), reports, orders, out.get("departures.csv", pd.DataFrame()),
        _next_cycle_day(now_row), _quarterly_issues(), now_row, notes_module.read_dated())  # fmt: skip
    _check_roles(page.charts, palette)
    glossary = "".join(f"<dt>{_esc(a)}</dt><dd>{_esc(b)}</dd>" for a, b in terms())
    page.add("glossary", f'<div class="wide"><dl class="terms">{glossary}</dl></div>')
    page.views(_part_leads())
    _fill_sources(page.sections, _bases(out, simulated, correlation))
    numbers = _number(page.sections)
    _number_notes(page.sections)
    # The guide to the dashboard is built with it, and the build stops when a part of the page has no entry in it.
    band_low, band_high = rule_11.current_band()
    guide_module.write(page.sections, numbers, VIEWS, terms(), _built(now_row), out_dir,
                       {"us_share": _us_share(out), "band_low": _whole(band_low), "band_high": _whole(band_high)})

    first = orders["date"].min() if len(orders) else None
    tabs = "".join(f'<button type="button" data-view="{v}" aria-selected="false">{_esc(t)}</button>' for v, t in VIEWS)
    sections = []
    for v, t in VIEWS:
        sections.append(f'<section class="view" id="view-{v}" aria-label="{_esc(t)}"><p class="ch-view-lead">{_esc(VIEW_LEADS[v])}</p>'
                        f'<div class="grid">{"".join(page.sections[v])}</div></section>')  # fmt: skip
    data = {"palette": palette, "charts": page.charts, "views": [{"id": v, "title": t} for v, t in VIEWS]}
    payload = json.dumps(data, separators=(",", ":"), ensure_ascii=False).replace("</", "<\\/")
    css = _palette_css(palette) + (config.SITE_DIR / "style.css").read_text()
    script = (config.SITE_DIR / "app.js").read_text()
    since = f" since {fmt.day_words(first)}" if first else ""
    held = rule_11.current_target()
    lead = (f"A real-money portfolio run under written rules{since}, with a target of {_whole(held[config.EQUITY])} per "
            f"cent in a global equity ETF and {_whole(held[config.BONDS])} per cent in a euro government bond ETF, funded "
            "by a starting amount and a fixed monthly top-up. Every figure is computed from the ledger, the private list of "
            "every contribution and trade, and from the issuers' published data.")  # fmt: skip
    menu = quarterly_module.site_menu()
    documents = (f'<a href="{config.REPOSITORY_URL}/blob/main/rules/RULES.md">Rules</a>'
                 f'<a href="{config.REPOSITORY_URL}/blob/main/mandate/MANDATE.md">Mandate</a>'
                 '<a href="guide/guide.pdf">Guide to the dashboard (PDF)</a>'
                 f'<a href="{config.REPOSITORY_URL}">Code on GitHub</a>')  # fmt: skip
    document = f"""<!doctype html>
<html lang="en">
<head>
<meta charset="utf-8">
<meta name="viewport" content="width=device-width, initial-scale=1">
<title>Rules-based portfolio</title>
<link rel="icon" href="{FAVICON_URL}" type="image/svg+xml">
<meta name="description" content="{_esc(_description())}">
{_link_preview()}<style>
{css}</style>
<script src="{PLOTLY}" integrity="{PLOTLY_INTEGRITY}" crossorigin="anonymous" defer></script>
{config.COUNTER}
</head>
<body>
<header class="ch-band"><div class="ch-band__in">
<a class="ch-word" href="{SITE_URL}">Carlo Hofer</a>
<div class="ch-menu" role="navigation" aria-label="Site">{menu}</div>
</div></header>
<header class="ch-hero"><div>
<p class="ch-back"><a href="{PROJECT_PAGE_URL}">&larr; Rules-based portfolio</a></p>
<p class="ch-over">Portfolio in practice</p>
<h1>Rules-based portfolio</h1>
<p class="ch-lead">{_esc(lead)}</p>
<div class="ch-meta"><span>{_esc(_stamp(now_row))}</span><span>Last build: {_esc(fmt.day_words(_built(now_row)))}</span></div>
<div class="ch-docs">{documents}</div>
</div></header>
<div class="ch-tabs" role="navigation" aria-label="Views"><div>{tabs}</div></div>
<main class="wrap">
{"".join(sections)}
</main>
<footer><div class="wrap">
<p>Returns are in euro and valued at the issuers' net asset values, after costs. They are time-weighted, except the money-weighted return of the Overview and the monthly table. A record of five to ten years cannot show that one set of rules is better than another, so the returns are not offered as evidence for the rules. Past performance is no guide to future returns.</p>
{_colophon(now_row)}
</div></footer>
<script type="application/json" id="dashboard-data">{payload}</script>
<script>
{script}</script>
</body>
</html>
"""
    target = (out_dir or config.ROOT) / "index.html"
    target.write_text(document, encoding="utf-8")
    (target.parent / ".nojekyll").write_text("")
    return target
