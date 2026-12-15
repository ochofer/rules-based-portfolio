"""The monthly notes' form, the departures register and the rolling correlation of the two ETFs."""

import numpy as np
import pandas as pd
import pytest

from portfolio import config, metrics, notes

E, B = config.EQUITY, config.BONDS
BODY = " ".join(["The equity weight drifted down with the market and the top-up bought equity."] * 12)


def write(folder, name, text):
    path = folder / name
    path.write_text(text, encoding="utf-8")
    return path


def note_text(body=BODY, title="# November 2026", cycle=notes.CYCLE_DAY + ": 2026-11-05."):
    return (
        f"{title}\n\n{cycle}\n\nFigures: Band not triggered. 1 order placed against 1 proposed.\n\n{body}\n"
    )


def test_a_note_in_the_form_reads(tmp_path):
    note = notes.parse(write(tmp_path, "2026-11.md", note_text()))
    assert note.month == "2026-11" and str(note.cycle_day) == "2026-11-05"
    assert note.figures.startswith("Band not triggered") and 120 <= notes.words(note.body) <= 200


@pytest.mark.parametrize(
    "name, text, fault",
    [
        ("2026-11.md", note_text(body="Too short."), "words"),
        ("2026-11.md", note_text(body=BODY + " " + BODY), "words"),
        ("2026-11.md", note_text(title="# Note for November"), "first line"),
        ("2026-11.md", note_text(cycle=notes.CYCLE_DAY + ": 2026-12-07."), "is not in"),
        ("2026-11.md", note_text(body=BODY + " The band will hold."), "looks forward"),
        ("2026-11.md", note_text(body=BODY + " Each order was placed as the rules require."), "claims more than the record"),
        (
            "2026-11.md",
            notes.draft(pd.Period("2026-11", "M"), "2026-11-05", "Band not triggered."),
            "placeholder",
        ),
        ("november.md", note_text(), "file name"),
    ],
)
def test_a_note_out_of_form_stops_the_build(tmp_path, name, text, fault):
    with pytest.raises(notes.NoteError, match=fault):
        notes.parse(write(tmp_path, name, text))


def test_notes_are_read_newest_first(tmp_path):
    write(tmp_path, "2026-11.md", note_text())
    write(tmp_path, "2026-12.md", note_text(title="# December 2026", cycle=notes.CYCLE_DAY + ": 2026-12-07."))
    assert [n.month for n in notes.read(tmp_path)] == ["2026-12", "2026-11"]
    assert notes.read(tmp_path / "missing") == []


def test_the_departures_register_names_the_rule_and_the_consequence():
    day = pd.Timestamp("2026-10-08")
    issues = pd.DataFrame(
        [{"date": day, "sleeve": E, "side": "buy", "issue": "outside the rule 7 window"},
         {"date": day, "sleeve": B, "side": "buy", "issue": "outside the rule 7 window"},
         {"date": pd.Timestamp("2026-12-07"), "sleeve": B, "side": "buy", "issue": "called for by the rules and not placed"}]
    )  # fmt: skip
    placed = pd.DataFrame(
        [{"date": day, "sleeve": E, "side": "buy", "rule": "start", "produced_by_rules": metrics.STARTING_AMOUNT},
         {"date": day, "sleeve": B, "side": "buy", "rule": "start", "produced_by_rules": metrics.STARTING_AMOUNT}]
    )  # fmt: skip
    register = metrics.departures(issues, placed)
    assert list(register.columns) == ["date", "rule", "what_happened", "consequence"]
    assert list(register["rule"]) == ["7", "7", "3"]
    assert register["what_happened"].iloc[0] == (
        "The first purchase of the equity ETF was placed outside 15:45 to 17:00 Amsterdam time."
    )
    # The rules name no day for the first purchases, so the register says so and does not call their time the only
    # departure (the reading of rule 2 of 19 November 2026).
    assert register["consequence"].iloc[0] == (
        "Kept in the record as placed. No rule names the day on which the starting amount is invested, and it was "
        "invested on 8 October 2026, which is not a cycle day."
    )
    assert "only its time departed" not in " ".join(register["consequence"])
    assert (
        register["consequence"].iloc[2]
        == "The next cycle day applies the rules to the weights as they stand."
    )


def test_the_rolling_correlation_uses_complete_months_only():
    days = pd.bdate_range("2019-02-19", "2026-10-08")
    rng = np.random.default_rng(1)
    navs = pd.DataFrame({E: 100 * np.exp(np.cumsum(rng.normal(0, 0.01, len(days)))),
                         B: 50 * np.exp(np.cumsum(rng.normal(0, 0.003, len(days))))}, index=days)  # fmt: skip
    table = metrics.sleeve_correlation(navs)
    # Returns from March 2019 (the change from the end of February), the first window of 36 ends in
    # February 2022, and October 2026 is not complete on 8 October.
    assert table["window_end"].iloc[0] == "2022-02" and table["window_end"].iloc[-1] == "2026-09"
    month_end = navs.groupby(navs.index.to_period("M")).last().loc[:"2026-09"]
    r = month_end.pct_change().dropna().iloc[-36:]
    assert table["correlation"].iloc[-1] == pytest.approx(r[E].corr(r[B]))


def test_a_quote_saved_after_the_order_executed_is_a_rule_7_departure(tmp_path):
    from conftest import BD, EQ, contribution, order, write

    from portfolio import ledger

    late = order("2026-10-08", "16:00:00", EQ, "buy", 7, 10, bid="9.99", ask="10")
    early = order("2026-10-08", "16:01:00", BD, "buy", 10, 3, bid="2.99", ask="3.01")
    late[ledger.QUOTE_TIME_FIELD], early[ledger.QUOTE_TIME_FIELD] = "16:00:07", "16:00:50"
    t = write(tmp_path / "transactions.csv", ledger.TRANSACTION_FIELDS + [ledger.QUOTE_TIME_FIELD], [late, early])
    c = write(tmp_path / "contributions.csv", ledger.CONTRIBUTION_FIELDS,
              [contribution("2026-10-08", "before 15:59:00", 100, "start")])  # fmt: skip
    records = ledger.read(t, c)
    assert ledger.late_quotes(records.orders) == [
        "2026-10-08 16:00:00: bid and ask saved 7 seconds after the order executed (rule 7), transactions.csv line 2"]
    quotes = metrics.late_quotes(records)
    assert list(quotes["seconds"]) == [7] and list(quotes["price_at"]) == ["ask"]
    issues = pd.DataFrame([{"date": pd.Timestamp("2026-10-08"), "sleeve": E, "side": "buy", "issue": metrics.QUOTE_AFTER}])
    placed = pd.DataFrame([{"date": pd.Timestamp("2026-10-08"), "sleeve": E, "side": "buy", "rule": "4",
                            "produced_by_rules": "yes"}])  # fmt: skip
    row = metrics.departures(issues, placed, quotes=quotes).iloc[0]
    assert row["rule"] == "7"
    assert row["what_happened"] == ("The bid and ask of a purchase of the equity ETF were saved 7 seconds after the "
                                    "trade executed, not before it was placed.")  # fmt: skip
    assert row["consequence"] == ("Kept in the record as placed. The execution price equals the saved ask, and the "
                                  "trade's half-spread is measured against that quote.")  # fmt: skip
    # A ledger without the column, or a quote saved before the order, gives no such row.
    t = write(tmp_path / "plain.csv", ledger.TRANSACTION_FIELDS,
              [order("2026-10-08", "16:00:00", EQ, "buy", 7, 10), order("2026-10-08", "16:01:00", BD, "buy", 10, 3)])  # fmt: skip
    assert ledger.late_quotes(ledger.read(t, c).orders) == [] and not len(metrics.late_quotes(ledger.read(t, c)))


def _figures_of(path):
    return notes.parse(path).figures


@pytest.mark.skipif(not config.TRANSACTIONS.exists() or not config.CACHE_DIR.exists(),
                    reason="needs the private ledger and the price cache")  # fmt: skip
@pytest.mark.parametrize("month, day", [("2026-11", "2026-11-05"), ("2026-12", "2026-12-07")])
def test_the_note_command_prints_the_figures_line_each_published_note_gives(month, day):
    from datetime import date

    from portfolio import __main__ as cli, ledger, prices

    records = ledger.read()
    navs = prices.navs_in_euro(prices.load(refresh=False))
    line = cli.note_figures(records, navs, date.fromisoformat(day))
    published = _figures_of(config.NOTES_DIR / f"{month}.md")
    # Each note differs from the command's line in one place, written out here. November's note was written before
    # trades were called trades. December's note counts eight departures, and the register holds a ninth, the
    # equity purchase's bid and ask saved after it executed.
    difference = {"2026-11": (" orders placed against ", " trades placed against "),
                  "2026-12": ("Departures in 2026-12: 8.", "Departures in 2026-12: 9.")}[month]  # fmt: skip
    assert published.count(difference[0]) == 1
    assert line == published.replace(*difference)
    assert notes.parse(config.NOTES_DIR / f"{month}.md").cycle_day == date.fromisoformat(day)


def test_the_caption_of_the_departures_names_each_day_s_trades_in_plain_words():
    from portfolio import site

    day = pd.Timestamp
    rows = [("2026-12-07", E, "called for by the rules and not placed"), ("2026-12-07", B, "called for by the rules and not placed"),
            ("2026-12-08", E, metrics.MOVE_SALE), ("2026-12-08", B, metrics.MOVE_SALE),
            ("2026-12-11", E, metrics.MOVE_PURCHASE_WITH_CASH), ("2026-12-11", B, metrics.MOVE_PURCHASE_WITH_CASH),
            ("2026-12-11", E, metrics.LATE_CASH), ("2026-12-11", B, metrics.LATE_CASH),
            ("2026-12-11", E, metrics.QUOTE_AFTER)]  # fmt: skip
    compliance = pd.DataFrame([{"date": day(d), "sleeve": s, "side": "buy", "issue": i} for d, s, i in rows])
    orders = pd.DataFrame([{"date": day(d), "sleeve": s, "rule": "move"} for d in ("2026-12-08", "2026-12-11") for s in (E, B)])
    assert site._departures(compliance, orders) == (
        "The equity and bond trades of 7 December 2026 were called for by the rules and not placed. "
        "The equity and bond trades of 8 December 2026 sold both ETFs to move the portfolio to a new account. "
        "The equity and bond trades of 11 December 2026 bought both ETFs again on the new account with the proceeds of "
        "the sale. The equity and bond trades of 11 December 2026 were used to invest cash left by an earlier cycle day. "
        "Rule 7 asks for the bid and ask quoted when a trade is placed. The equity trade of 11 December 2026 was placed "
        "with its bid and ask saved after it executed. The record keeps every trade as it was placed.")
