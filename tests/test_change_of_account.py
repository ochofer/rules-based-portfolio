"""The change of account: both ETFs sold on one day and bought again on a new account with the proceeds of their sale,
here together with the cash a cycle day left uninvested. Each of the four trades is a departure under rule 8, the late
investment of that cash one under rule 3, rule 6 counts the trades, they never take the place of a trade the rules call
for, and the purchases give the difference between the units sold and the units bought again with the proceeds of the
sale. The ledgers are synthetic."""

from datetime import date, datetime

import pandas as pd
import pytest

from conftest import BD, EQ, contribution, order
from portfolio import config, cycle_report, ledger, metrics, notes, positions

E, B = config.EQUITY, config.BONDS


def _with_parts(o, parts):
    o["parts"] = parts
    return o


def _ledger(write_ledger, extra=(), top_ups=()):
    # 7 December 2026 is the cycle day, and its two purchases are not placed, so its cash of 5 waits.
    orders = [
        order("2026-10-08", "16:00", EQ, "buy", "70", "1.0"),
        order("2026-10-08", "16:01", BD, "buy", "30", "1.0"),
        order("2026-12-08", "16:00", EQ, "sell", "70", "1.0", rule="move"),
        order("2026-12-08", "16:01", BD, "sell", "30", "1.0", rule="move"),
        _with_parts(order("2026-12-11", "16:00", EQ, "buy", "73.4", "1.0", rule="move+4"), "move:69.9|4:3.5"),
        _with_parts(order("2026-12-11", "16:01", BD, "buy", "31.5", "1.0", rule="move+4"), "move:30|4:1.5"),
        *extra,
    ]
    for o in orders:
        if o["side"] == "sell":
            o["cost_basis_eur"], o["realised_gain_eur"] = o["gross_amount"], "0.00"
    contributions = [contribution("2026-10-08", "09:00", 100, "start"), contribution("2026-12-02", "10:00", 5, "top-up"),
                     *top_ups]
    return ledger.read(*write_ledger(orders, contributions))


def _navs():
    days = pd.bdate_range("2026-10-01", "2026-12-31")
    return pd.DataFrame({E: 1.0, B: 1.0}, index=days)


def test_the_ledger_takes_the_trades_of_a_change_of_account(write_ledger):
    records = _ledger(write_ledger)
    assert (records.orders["rule"] == config.MOVE).sum() == 2
    assert (records.orders["rule"] == config.MOVE_WITH_CASH).sum() == 2


def test_a_purchase_with_cash_needs_its_two_parts(write_ledger):
    wrong = _with_parts(order("2026-12-14", "16:00", EQ, "buy", "1", "1.0", rule="move+4"), "move:0.5|4:0.4")
    with pytest.raises(ledger.LedgerError):
        _ledger(write_ledger, extra=[wrong])


def test_the_trades_of_a_change_of_account_are_produced_by_no_rule(write_ledger):
    placed = metrics.orders(_ledger(write_ledger))
    moved = placed[placed["rule"].isin([config.MOVE_LABEL, config.MOVE_WITH_CASH_LABEL])]
    assert len(moved) == 4 and set(moved["produced_by_rules"]) == {"no"}
    equity = placed[(placed["rule"] == config.MOVE_WITH_CASH_LABEL) & (placed["sleeve"] == E)].iloc[0]
    assert equity["parts"] == "change of account: 0.9523, rule 4: 0.0477"


def test_the_move_is_four_rule_8_departures_and_its_late_cash_two_rule_3_ones(write_ledger):
    records = _ledger(write_ledger)
    _, issues = metrics.compliance(records, _navs(), date(2026, 12, 14))
    kinds = list(issues["issue"])
    assert kinds.count(metrics.MOVE_SALE) == 2 and kinds.count(metrics.MOVE_PURCHASE_WITH_CASH) == 2
    assert kinds.count(metrics.LATE_CASH) == 2
    assert kinds.count("called for by the rules and not placed") == 2
    assert metrics.BEYOND_FIVE not in kinds


def test_a_sixth_trade_in_the_month_is_a_rule_6_departure(write_ledger):
    extra = [order("2026-12-07", "16:00", EQ, "buy", "3.5", "1.0", rule="4"),
             order("2026-12-07", "16:01", BD, "buy", "1.5", "1.0", rule="4")]
    records = _ledger(write_ledger, extra=extra, top_ups=[contribution("2026-12-09", "10:00", 5, "top-up")])
    _, issues = metrics.compliance(records, _navs(), date(2026, 12, 14))
    beyond = issues[issues["issue"] == metrics.BEYOND_FIVE]
    assert len(beyond) == 1 and beyond["date"].iloc[0] == pd.Timestamp("2026-12-11") and beyond["sleeve"].iloc[0] == B


def test_the_move_takes_the_place_of_no_trade_the_rules_call_for(write_ledger):
    records = _ledger(write_ledger)
    assert positions.orders_in_month(records, 2026, 12) == 4
    assert positions.orders_in_month(records, 2026, 12, moves=False) == 0
    assert cycle_report.orders_before(records, date(2026, 12, 31)) == 0
    assert cycle_report.orders_before(records, date(2026, 12, 31), moves=True) == 4
    check = cycle_report.check_rule_6(0, [], moved=4)
    assert check.passed and "The 4 trades of the change of account" in check.figure


def test_the_purchases_give_the_difference_in_units_bought_with_the_proceeds(write_ledger):
    records = _ledger(write_ledger)
    navs = _navs()
    values = pd.DataFrame({"value_eur": 105.0}, index=navs.index)
    moves = metrics.move_costs(records, navs, values)
    equity = moves[moves["sleeve"] == E].iloc[0]
    assert equity["sale_date"] == pd.Timestamp("2026-12-08") and equity["purchase_date"] == pd.Timestamp("2026-12-11")
    assert equity["cost_bps"] == pytest.approx((70 - 69.9) / 105 * 1e4)
    assert moves[moves["sleeve"] == B]["cost_bps"].iloc[0] == pytest.approx(0.0)
    assert moves["total_bps"].iloc[0] == pytest.approx((70 - 69.9) / 105 * 1e4)
    _, issues = metrics.compliance(records, navs, date(2026, 12, 14))
    register = metrics.departures(issues, metrics.orders(records), moves)
    sale = register[register["what_happened"].str.startswith("A sale of the equity ETF")].iloc[0]
    assert sale["rule"] == "8" and "because the account that held it had to close. The rules do not call for it." in sale["what_happened"]
    bought = register[register["what_happened"].str.startswith("A purchase of the equity ETF. Bought again")].iloc[0]
    assert bought["rule"] == "8"
    assert bought["what_happened"].endswith(
        "Bought again on the new account with the proceeds of its sale and its share of the cash not invested on "
        "7 December 2026.")
    assert ("with the proceeds of the sale, valued at the net asset values of 11 December 2026, is 10 bp of the "
            "portfolio's value") in bought["consequence"]
    late = register[register["what_happened"].str.contains("after that cycle day")]
    assert set(late["rule"]) == {"3"} and len(late) == 2
    assert late["what_happened"].iloc[0] == ("A purchase of the equity ETF invested its share of the cash not invested "
                                             "on 7 December 2026, after that cycle day.")


def test_the_move_s_figure_waits_for_the_net_asset_values_of_the_purchase_day(write_ledger):
    records = _ledger(write_ledger)
    navs = _navs().loc[:"2026-12-10"]
    values = pd.DataFrame({"value_eur": 105.0}, index=navs.index)
    moves = metrics.move_costs(records, navs, values)
    assert moves["cost_bps"].isna().all() and moves["total_bps"].isna().all()
    assert "is given here once the net asset values of 11 December 2026 are published" in metrics.move_cost_sentence(moves, "2026-12-11", E)


def test_a_cycle_day_with_no_trade_says_so_after_the_trades(write_ledger):
    records = _ledger(write_ledger)
    written = datetime(2026, 12, 7, 11, 16)
    assert (cycle_report.after_orders(records, date(2026, 12, 7), {}, [object(), object()], written)
            == "After the trades: none of the 2 proposed trades was placed.")
    assert (cycle_report.after_orders(records, date(2026, 12, 7), {}, [object()], written)
            == "After the trades: the proposed trade was not placed.")


def test_a_dated_note_reads_and_one_out_of_form_stops_the_build(tmp_path):
    folder = tmp_path / "dated"
    folder.mkdir()
    (folder / "2026-12-07.md").write_text("# The change of account\n\nBoth ETFs are sold on 8 December 2026.\n", encoding="utf-8")
    read = notes.read_dated(folder)
    assert read[0].day == date(2026, 12, 7) and read[0].title == "The change of account"
    (folder / "note.md").write_text("# x\n\ny\n", encoding="utf-8")
    with pytest.raises(notes.NoteError):
        notes.read_dated(folder)
