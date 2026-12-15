"""Step 3 of the pipeline: values to returns, drawdowns, weights, costs, orders and the monthly table.

Every figure here is in euro or in units until outputs.py turns it into a share, a percentage or basis
points. The time-weighted return treats each contribution as arriving at the end of its day:
r_d = (V_d - C_d) / V_(d-1) - 1. The base is the starting amount before the first order, set at 100 on
the last valuation day before the first purchase, so that the first day's return includes the cost of
the first orders.
"""

from __future__ import annotations

from datetime import date

import numpy as np
import pandas as pd

from . import config, rule_11, rules_engine, trading_days
from .ledger import Ledger
from .references import _cycle_days

E, B = config.EQUITY, config.BONDS


def start_amount(ledger: Ledger) -> float:
    return float(ledger.contributions.iloc[0]["amount_eur"])


def base_day(ledger: Ledger, navs_eur: pd.DataFrame) -> pd.Timestamp:
    """The last day with net asset values before the first purchase: the base of every index."""
    first = pd.Timestamp(ledger.contributions.iloc[0]["moment"].date())
    earlier = navs_eur.index[navs_eur.index < first]
    return earlier[-1] if len(earlier) else first - pd.Timedelta(days=1)


def flows_on_days(ledger: Ledger, days: pd.DatetimeIndex) -> pd.Series:
    """Top-ups by valuation day: each is assigned to the first valuation day on or after its date."""
    out = pd.Series(0.0, index=days)
    for c in ledger.contributions.iloc[1:].itertuples():
        later = days[days >= pd.Timestamp(c.moment.date())]
        if len(later):
            out[later[0]] += c.amount_eur
    return out


def growth_index(values: pd.Series, flows: pd.Series, base_value: float, base: pd.Timestamp) -> pd.Series:
    """Growth of 100, time-weighted, from the base."""
    level, previous, out = 100.0, base_value, {base: 100.0}
    for day, value in values.items():
        level *= (value - flows.get(day, 0.0)) / previous
        out[day] = level
        previous = value
    return pd.Series(out, dtype=float)


def drawdown(index: pd.Series) -> pd.Series:
    return index / index.cummax() - 1


def money_weighted(ledger: Ledger, day: pd.Timestamp, value: float) -> float:
    """The internal rate of return of the contributions to day and the value on day, per year."""
    # By date: a contribution made during day is in the value at its close.
    flows = [(c.moment.date(), -c.amount_eur) for c in ledger.contributions.itertuples()
             if c.moment.date() <= day.date()]  # fmt: skip
    flows.append((day.date(), value))
    first = flows[0][0]
    t = np.array([(d - first).days / 365.25 for d, _ in flows])
    a = np.array([x for _, x in flows])
    if t[-1] <= 0:
        return float("nan")

    def npv(g):  # g is the rate per year, continuously compounded
        with np.errstate(over="ignore", invalid="ignore"):
            return float(np.sum(a * np.exp(-g * t)))

    # The bracket widens until it holds the root: over the first days a small move is a large rate per year.
    low, high = -1.0, 1.0
    while npv(high) > 0 and high < 1e4:
        high *= 2
    while npv(low) < 0 and low > -1e4:
        low *= 2
    for _ in range(200):
        mid = (low + high) / 2
        if npv(mid) > 0:
            low = mid
        else:
            high = mid
    return float(np.expm1(mid))


def money_weighted_cumulative(ledger: Ledger, day: pd.Timestamp, value: float) -> float:
    """The money-weighted return from the first contribution to day, not per year.

    On the day of the first contribution no time has passed and the rate per year is not defined; the
    cumulative return is then the value over the contributions, the limit of the rate compounded over the
    time passed.
    """
    paid = sum(c.amount_eur for c in ledger.contributions.itertuples() if c.moment.date() <= day.date())
    years = _years(ledger, day)
    if years <= 0:
        return value / paid - 1
    return (1 + money_weighted(ledger, day, value)) ** years - 1


def money_weighted_between(ledger: Ledger, start_day, start_value: float, end_day: pd.Timestamp, end_value: float) -> float:
    """The money-weighted return over a period, not per year: the value at the start of the period as the first
    flow, the contributions made after its close, and the value at the end. With no start day the period opens
    with the first contribution, and the figure is money_weighted_cumulative's."""
    if start_day is None:
        return money_weighted_cumulative(ledger, end_day, end_value)
    flows = [(pd.Timestamp(start_day).date(), -float(start_value))]
    flows += [(c.moment.date(), -c.amount_eur) for c in ledger.contributions.itertuples()
              if pd.Timestamp(start_day).date() < c.moment.date() <= end_day.date()]  # fmt: skip
    flows.append((end_day.date(), float(end_value)))
    years = (flows[-1][0] - flows[0][0]).days / 365.25
    if years <= 0:
        return float("nan")
    t = np.array([(d - flows[0][0]).days / 365.25 for d, _ in flows])
    a = np.array([x for _, x in flows])

    def npv(g):  # g is the rate per year, continuously compounded
        with np.errstate(over="ignore", invalid="ignore"):
            return float(np.sum(a * np.exp(-g * t)))

    low, high = -1.0, 1.0
    while npv(high) > 0 and high < 1e4:
        high *= 2
    while npv(low) < 0 and low > -1e4:
        low *= 2
    for _ in range(200):
        mid = (low + high) / 2
        if npv(mid) > 0:
            low = mid
        else:
            high = mid
    return float(np.expm1(mid * years))


def _years(ledger: Ledger, day: pd.Timestamp) -> float:
    return (day.date() - ledger.contributions.iloc[0]["moment"].date()).days / 365.25


def daily(
    ledger: Ledger,
    values: pd.DataFrame,
    reference_a: pd.DataFrame,
    reference_b: pd.DataFrame,
    blend: pd.Series,
    base: pd.Timestamp,
    alternative: pd.DataFrame = None,
) -> pd.DataFrame:
    """One row per valuation day, with the base row first. alternative, when given, is the S&P 500 alternative's
    daily value, whose growth of 100 follows reference portfolio A's convention."""
    start = start_amount(ledger)
    flows = flows_on_days(ledger, values.index)
    out = pd.DataFrame({"growth_portfolio": growth_index(values["value_eur"], flows, start, base)})
    for name, ref in (("growth_reference_a", reference_a), ("growth_reference_b", reference_b),
                      ("growth_sp500_alternative", alternative)):  # fmt: skip
        if ref is not None and len(ref):
            out[name] = growth_index(ref["value"], flows_on_days(ledger, ref.index), start, base).reindex(out.index)
        elif ref is not None or name != "growth_sp500_alternative":
            out[name] = np.nan
    out["growth_index_blend"] = blend.reindex(out.index)
    out["drawdown_portfolio"] = drawdown(out["growth_portfolio"])
    known = out["growth_index_blend"].dropna()
    out["drawdown_index_blend"] = drawdown(known).reindex(out.index)
    for column in ("weight_equity", "weight_bonds", "weight_cash"):
        out[column] = values[column].reindex(out.index)
    out.loc[base, ["weight_equity", "weight_bonds", "weight_cash"]] = [np.nan, np.nan, 1.0]
    out["value_in_units"] = values["value_eur"].reindex(out.index) / start * 100
    out.loc[base, "value_in_units"] = 100.0
    out["contributions_in_units"] = values["contributions_eur"].reindex(out.index) / start * 100
    out.loc[base, "contributions_in_units"] = 100.0
    ref = out["growth_reference_a"]
    # Reference portfolio A's value relative to the portfolio's, positive when the portfolio's value is below A's.
    out["implementation_cost_bps"] = (ref / out["growth_portfolio"] - 1) * 1e4
    out.index.name = "date"
    return out.sort_index()


def _produced_on_cycle_day(ledger: Ledger, navs_eur: pd.DataFrame, o, plans: dict) -> str:
    """yes when a cycle-day order is one the rules give on its day: the same sleeve and side, at the proposed
    amount within one euro, the proposal recomputed as the cycle command computed it. no otherwise, and empty
    while no net asset value before the day exists."""
    from . import cycle_report

    day = o.moment.date()
    if trading_days.cycle_day(day.year, day.month) != day:
        return "no"
    if not len(navs_eur.loc[: pd.Timestamp(trading_days.previous_trading_day(day))]):
        return ""
    if day not in plans:
        plans[day] = cycle_report.proposal_on(ledger, navs_eur, day)[1]
    amount = {(p.sleeve, p.side): p.amount_eur for p in plans[day].orders}
    if (o.sleeve, o.side) not in amount:
        return "no"
    paid = o.gross + o.fee if o.side == "buy" else o.gross
    return "yes" if abs(paid - amount[(o.sleeve, o.side)]) <= 1.0 else "no"


STARTING_AMOUNT = "starting amount"  # produced_by_rules of a first purchase that invested its target weight


def orders(ledger: Ledger, navs_eur: pd.DataFrame = None) -> pd.DataFrame:
    """The portfolio's orders with what the public record shows of them: no amount and no units. Each order's
    price against the net asset value of its day is below, above or at it, and empty until that value is
    published."""
    rows = []
    plans = {}
    start = start_amount(ledger)
    for o in ledger.orders.itertuples():
        parts = ""
        if o.parts:
            split = dict(p.split(":") for p in o.parts.split("|"))
            total = sum(float(v) for v in split.values())
            parts = ", ".join(f"{config.MOVE_LABEL if k == config.MOVE else 'rule ' + k}: {float(v) / total:.4f}"
                              for k, v in split.items())  # fmt: skip
        if o.rule == "start":
            # No rule names the day of the first purchases, so they carry a value of their own: the starting amount
            # invested once at the target weights (the reading of rule 2 of 19 November 2026).
            gross = o.gross + o.fee
            produced = STARTING_AMOUNT if abs(gross - config.TARGET[o.sleeve] * start) <= 1.0 else "no"
        elif o.rule in ("4", "5", "4+5") and navs_eur is not None:
            produced = _produced_on_cycle_day(ledger, navs_eur, o, plans)
        elif o.rule in config.MOVES:
            produced = "no"
        else:
            produced = ""
        day = o.moment.date()
        start_w, end_w = config.ORDER_WINDOW
        against = ""
        if navs_eur is not None and pd.Timestamp(day) in navs_eur.index:
            close = float(navs_eur.loc[pd.Timestamp(day), o.sleeve])
            against = "below" if o.price < close else ("above" if o.price > close else "at")
        rows.append(
            {
                "date": pd.Timestamp(day),
                "sleeve": o.sleeve,
                "side": o.side,
                "rule": {config.MOVE: config.MOVE_LABEL, config.MOVE_WITH_CASH: config.MOVE_WITH_CASH_LABEL}.get(o.rule, o.rule),
                "parts": parts,
                "produced_by_rules": produced,
                "inside_rule_7_window": "yes" if start_w <= o.moment.time() <= end_w else "no",
                "on_a_trading_day": "yes" if trading_days.is_trading_day(day) else "no",
                "bid_and_ask_recorded": "no" if (pd.isna(o.bid) or pd.isna(o.ask)) else "yes",
                "price_against_nav": against,
                "_fee": o.fee,
                "_half_spread": (
                    np.nan if pd.isna(o.bid) or pd.isna(o.ask) else abs(o.units) * (o.ask - o.bid) / 2
                ),
            }
        )
    return pd.DataFrame(rows)


def _state_before(ledger: Ledger, day: date) -> dict:
    """Units and cash after every contribution to the end of day and every order before day."""
    units = {E: 0.0, B: 0.0}
    cash = sum(c.amount_eur for c in ledger.contributions.itertuples() if c.moment.date() <= day)
    for o in ledger.orders.itertuples():
        if o.moment.date() < day:
            units[o.sleeve] += o.units
            cash += o.cash_change
    return {"units": units, "cash": cash}


def compliance(ledger: Ledger, navs_eur: pd.DataFrame, today: date) -> tuple:
    """Band events and every departure from the rules, one row each, without amounts."""
    first = ledger.contributions.iloc[0]["moment"].date()
    events, issues = [], []
    placed = orders(ledger)
    for o in placed.itertuples():
        if o.rule == config.MOVE_LABEL:
            issues.append({"date": o.date, "sleeve": o.sleeve, "side": o.side,
                           "issue": MOVE_SALE if o.side == "sell" else MOVE_PURCHASE})  # fmt: skip
        elif o.rule == config.MOVE_WITH_CASH_LABEL:
            issues.append({"date": o.date, "sleeve": o.sleeve, "side": o.side, "issue": MOVE_PURCHASE_WITH_CASH})
            issues.append({"date": o.date, "sleeve": o.sleeve, "side": o.side, "issue": LATE_CASH})
    # Rule 6 counts every trade of a calendar month, those of a change of account included.
    if len(placed):
        month = placed["date"].dt.to_period("M")
        for i in range(len(placed)):
            if int((month.iloc[: i + 1] == month.iloc[i]).sum()) > config.ORDERS_PER_MONTH:
                r = placed.iloc[i]
                issues.append({"date": r["date"], "sleeve": r["sleeve"], "side": r["side"], "issue": BEYOND_FIVE})
    for o in placed.itertuples():
        if o.inside_rule_7_window == "no":
            issues.append(
                {"date": o.date, "sleeve": o.sleeve, "side": o.side, "issue": "outside the rule 7 window"}
            )
        if o.on_a_trading_day == "no":
            issues.append(
                {"date": o.date, "sleeve": o.sleeve, "side": o.side, "issue": "on a day Xetra is closed"}
            )
    for q in late_quotes(ledger).itertuples():
        issues.append({"date": q.date, "sleeve": q.sleeve, "side": q.side, "issue": QUOTE_AFTER})
    cycle_days = set(_cycle_days(first, today))
    for day in sorted(cycle_days):
        last_close = pd.Timestamp(trading_days.previous_trading_day(day))
        if last_close < navs_eur.index.min():
            continue
        state = _state_before(ledger, day)
        unit_value = navs_eur.loc[:last_close].iloc[-1]
        values = {s: state["units"][s] * unit_value[s] for s in (E, B)}
        ruled = placed[~placed["rule"].isin([config.MOVE_LABEL, config.MOVE_WITH_CASH_LABEL])] if len(placed) else placed
        used = int((ruled["date"].dt.to_period("M") == pd.Period(day, "M")).sum() if len(ruled) else 0)
        used -= int(((ruled["date"] == pd.Timestamp(day))).sum() if len(ruled) else 0)
        plan = rules_engine.plan(values[E], values[B], state["cash"], orders_used_this_month=used,
                                 target=rule_11.target_on(day), band=rule_11.band_on(day))  # fmt: skip
        on_day = ruled[ruled["date"] == pd.Timestamp(day)] if len(ruled) else ruled
        done = {(o.sleeve, o.side) for o in on_day.itertuples()}
        wanted = {(o.sleeve, o.side) for o in plan.orders}
        for sleeve, side in sorted(wanted - done):
            issues.append({"date": pd.Timestamp(day), "sleeve": sleeve, "side": side,
                           "issue": "called for by the rules and not placed"})  # fmt: skip
        for sleeve, side in sorted(done - wanted):
            issues.append({"date": pd.Timestamp(day), "sleeve": sleeve, "side": side,
                           "issue": "placed without the rules calling for it"})  # fmt: skip
        if plan.band_triggered:
            events.append(
                {
                    "date": pd.Timestamp(day),
                    "equity_weight_before": plan.weights("before")[E],
                    "band_orders_placed": "yes" if wanted <= done else "no",
                }
            )
    for o in placed.itertuples():
        if o.rule in ("4", "5", "4+5") and o.date.date() not in cycle_days:
            issues.append({"date": o.date, "sleeve": o.sleeve, "side": o.side,
                           "issue": "placed on a day that is not a cycle day"})  # fmt: skip
    columns = ["date", "sleeve", "side", "issue"]
    band = pd.DataFrame(events, columns=["date", "equity_weight_before", "band_orders_placed"])
    return band, pd.DataFrame(issues, columns=columns).sort_values("date", kind="stable")


def _value_on(values: pd.DataFrame, day) -> float:
    """The portfolio's value at the close of day, or of the first valuation day after it."""
    later = values.index[values.index >= pd.Timestamp(day)]
    return float(values.loc[later[0] if len(later) else values.index[-1], "value_eur"])


def monthly(
    ledger: Ledger, table: pd.DataFrame, values: pd.DataFrame, placed: pd.DataFrame, today: date
) -> pd.DataFrame:
    """The monthly table: one row per month since the first purchase, the current month to date."""
    rows = []
    start = start_amount(ledger)
    days = table.index[1:]
    if len(days) == 0:
        return pd.DataFrame()
    base = table.index[0]
    current = pd.Timestamp(today).to_period("M")
    months = sorted(set(days.to_period("M")))
    previous_day = base
    flows = flows_on_days(ledger, values.index)
    for month in months:
        in_month = days[days.to_period("M") == month]
        last = in_month.max()
        value_end = float(values.loc[last, "value_eur"])
        value_start = start if previous_day == base else float(values.loc[previous_day, "value_eur"])
        flow = float(flows.loc[in_month].sum())
        # An order enters the record with the net asset values of its day: one placed after the last valuation
        # day is left out of the month until they are published.
        month_orders = (placed[(placed["date"].dt.to_period("M") == month) & (placed["date"] <= days.max())]
                        if len(placed) else placed)  # fmt: skip
        # Costs in basis points of the portfolio's value at the close of each order's day, the unit of the
        # implementation cost, so that the sources of a month add up to the month's implementation cost.
        value_on = [_value_on(values, d) for d in month_orders["date"]] if len(month_orders) else []
        fees = sum(f / v for f, v in zip(month_orders["_fee"], value_on)) if len(month_orders) else 0.0
        measured = [h / v for h, v in zip(month_orders["_half_spread"], value_on) if not pd.isna(h)]
        not_measured = int(month_orders["_half_spread"].isna().sum()) if len(month_orders) else 0
        years = _years(ledger, last)
        row = {
            "month": str(month),
            "last_day": last,
            "complete": "yes" if month < current else "to date",
            "return_month": table.loc[last, "growth_portfolio"] / table.loc[previous_day, "growth_portfolio"]
            - 1,
            "return_since_start": table.loc[last, "growth_portfolio"] / 100 - 1,
            "money_weighted_since_start": (
                money_weighted_cumulative(ledger, last, value_end) if years < 1 else np.nan
            ),
            "money_weighted_per_year": money_weighted(ledger, last, value_end) if years >= 1 else np.nan,
            "weight_equity": table.loc[last, "weight_equity"],
            "weight_bonds": table.loc[last, "weight_bonds"],
            "weight_cash": table.loc[last, "weight_cash"],
            "drift_points": (table.loc[last, "weight_equity"] - rule_11.target_on(last)[E]) * 100,
            "drawdown": table.loc[last, "drawdown_portfolio"],
            "worst_fall_to_date": -table.loc[:last, "drawdown_portfolio"].min(),
            "orders": len(month_orders),
            "contributions_in_units": flow / start * 100 + (100.0 if previous_day == base else 0.0),
            "value_in_units": value_end / start * 100,
            "market_effect": (value_end - value_start - flow) / value_start,
            "contribution_effect": flow / value_start,
            "commissions_bps": fees * 1e4,
            "half_spread_bps": sum(measured) * 1e4 if measured else np.nan,
            "orders_without_bid_and_ask": not_measured,
            "currency_conversion_bps": 0.0,
            "implementation_cost_bps": table.loc[last, "implementation_cost_bps"],
        }
        # The month's implementation cost is the rise in the cumulative one over the month. What the
        # commissions, the measured half-spread and the conversion leave of it is the execution price
        # against the day's net asset value (an unmeasured half-spread included), so the four sum to it.
        before = table.loc[previous_day, "implementation_cost_bps"]
        row["implementation_cost_month_bps"] = row["implementation_cost_bps"] - (0.0 if pd.isna(before) else before)
        itemised = row["commissions_bps"] + (
            0.0 if pd.isna(row["half_spread_bps"]) else row["half_spread_bps"]
        )
        row["execution_against_nav_bps"] = (
            row["implementation_cost_month_bps"] - itemised - row["currency_conversion_bps"]
        )
        rows.append(row)
        previous_day = last
    frame = pd.DataFrame(rows)
    frame["volatility_12m"] = np.nan
    if len(frame) >= 12:
        r = frame["return_month"]
        frame["volatility_12m"] = r.rolling(12).std(ddof=1) * np.sqrt(12)
    return frame


def quarters(ledger: Ledger, table: pd.DataFrame, values: pd.DataFrame, placed: pd.DataFrame, today: date) -> pd.DataFrame:
    """One row per calendar quarter since the first purchase, the figures of the quarterly report: the
    quarter's returns from the last valuation day of the quarter before (or the base) to its own last one, and
    the record since the first purchase to the same day. Shares, basis points and counts only."""
    days = table.index[1:]
    if not len(days):
        return pd.DataFrame()
    base = table.index[0]
    first_month = pd.Period(ledger.contributions.iloc[0]["moment"].date(), "M")
    blend = table["growth_index_blend"]
    rows = []
    for quarter in pd.period_range(pd.Period(days[0], "Q"), pd.Period(days[-1], "Q"), freq="Q"):
        in_quarter = days[days.to_period("Q") == quarter]
        if not len(in_quarter):
            continue
        end = in_quarter.max()
        before = days[days < in_quarter.min()]
        start = before.max() if len(before) else base

        def ret(column, a=start, b=end):
            return table.loc[b, column] / table.loc[a, column] - 1

        quarter_blend = blend.loc[start:end].dropna()
        to_date_blend = blend.loc[:end].dropna()
        months = [m for m in pd.period_range(quarter.asfreq("M", "s"), quarter.asfreq("M", "e"), freq="M") if m >= first_month]
        since_months = len(pd.period_range(first_month, quarter.asfreq("M", "e"), freq="M"))
        value_end = float(values.loc[end, "value_eur"])
        start_value = None if start == base else float(values.loc[start, "value_eur"])
        dated = placed["date"][placed["date"] <= days.max()] if len(placed) else pd.Series(dtype="datetime64[ns]")
        years = _years(ledger, end)
        rows.append({
            "quarter": str(quarter), "first_day": in_quarter.min(), "last_day": end,
            "complete": "yes" if quarter.end_time.date() < today else "to date", "months": len(months),
            "return_time_weighted": ret("growth_portfolio"),
            "return_money_weighted": money_weighted_between(ledger, None if start == base else start, start_value, end, value_end),
            "return_reference_a": ret("growth_reference_a"), "return_reference_b": ret("growth_reference_b"),
            "return_index_blend": quarter_blend.iloc[-1] / quarter_blend.iloc[0] - 1 if len(quarter_blend) > 1 else np.nan,
            "index_blend_from": quarter_blend.index[0] if len(quarter_blend) > 1 else pd.NaT,
            "worst_fall": -float(table.loc[in_quarter, "drawdown_portfolio"].min()),
            "implementation_cost_bps": table.loc[end, "implementation_cost_bps"] - table.loc[start, "implementation_cost_bps"],
            "orders": int(((dated >= quarter.start_time) & (dated <= quarter.end_time)).sum()),
            "allowance": config.ORDERS_PER_MONTH * len(months),
            "return_time_weighted_since_start": table.loc[end, "growth_portfolio"] / 100 - 1,
            "return_money_weighted_since_start": money_weighted_cumulative(ledger, end, value_end),
            "money_weighted_per_year_since_start": money_weighted(ledger, end, value_end) if years >= 1 else np.nan,
            "return_reference_a_since_start": table.loc[end, "growth_reference_a"] / 100 - 1,
            "return_reference_b_since_start": table.loc[end, "growth_reference_b"] / 100 - 1,
            "return_index_blend_since_start": to_date_blend.iloc[-1] / to_date_blend.iloc[0] - 1 if len(to_date_blend) > 1 else np.nan,
            "index_blend_since": to_date_blend.index[0] if len(to_date_blend) > 1 else pd.NaT,
            "worst_fall_to_date": -float(table.loc[:end, "drawdown_portfolio"].min()),
            "implementation_cost_since_start_bps": table.loc[end, "implementation_cost_bps"],
            "orders_since_start": int((dated <= quarter.end_time).sum()),
            "allowance_since_start": config.ORDERS_PER_MONTH * since_months,
        })  # fmt: skip
    return pd.DataFrame(rows)


# The departures register: each departure from the rules, one row, with the rule, what happened and what
# follows. The record keeps every order as it was placed, so the consequence never corrects an order.
MOVE_SALE = "sold to move the portfolio to a new account"
MOVE_PURCHASE = "bought again on the new account"
MOVE_PURCHASE_WITH_CASH = "bought again on the new account with cash left by a cycle day"
LATE_CASH = "invested cash left by an earlier cycle day"
BEYOND_FIVE = "beyond five trades in the month"
QUOTE_AFTER = "bid and ask saved after the trade executed"

_DEPARTURE = {
    MOVE_SALE: (
        "8",
        "{what}. Sold to move the portfolio to a new account with the same broker, because the account that held it "
        "had to close. The rules do not call for it",
        "Kept in the record. The proceeds are the portfolio's cash until the purchase on the new account",
    ),
    MOVE_PURCHASE: (
        "8",
        "{what}. Bought again on the new account with the proceeds of its sale",
        "Kept in the record",
    ),
    MOVE_PURCHASE_WITH_CASH: (
        "8",
        "{what}. Bought again on the new account with the proceeds of its sale and its share of the cash not invested "
        "on {cycle}",
        "Kept in the record",
    ),
    LATE_CASH: (
        "3",
        "{what} invested its share of the cash not invested on {cycle}, after that cycle day",
        "Kept in the record as placed",
    ),
    BEYOND_FIVE: (
        "6",
        "{what} took the month's trades beyond the allowance of five",
        "Kept in the record. The trades of the change of account are counted, and they took the place of no trade "
        "the rules call for",
    ),
    "outside the rule 7 window": (
        "7",
        "{what} was placed outside 15:45 to 17:00 Amsterdam time",
        "Kept in the record as placed",
    ),
    QUOTE_AFTER: (
        "7",
        "The bid and ask of {what_lower} were saved {seconds} after the trade executed, not before it was placed",
        "Kept in the record as placed",
    ),
    "on a day Xetra is closed": (
        "7",
        "{what} was placed on a day Xetra was closed",
        "Kept in the record as placed",
    ),
    "called for by the rules and not placed": (
        "3",
        "{what} that the rules called for on this cycle day was not placed",
        "The next cycle day applies the rules to the weights as they stand",
    ),
    "placed without the rules calling for it": (
        "8",
        "{what} was placed without the rules calling for it",
        "Kept in the record as placed. The next cycle day applies the rules to the weights as they stand",
    ),
    "placed on a day that is not a cycle day": (
        "3",
        "{what} was placed on a day that is not a cycle day",
        "Kept in the record as placed. The next cycle day applies the rules to the weights as they stand",
    ),
}


def late_quotes(ledger: Ledger) -> pd.DataFrame:
    """The orders whose bid and ask were saved after the order executed, by the time the ledger records: the
    seconds between the execution and the quote, and the side of the quote the execution price equals, if any."""
    rows = []
    for o in ledger.orders.itertuples():
        if pd.isna(o.quote_moment) or o.quote_moment <= o.moment:
            continue
        side_of_quote = "ask" if o.side == "buy" else "bid"
        quoted = o.ask if o.side == "buy" else o.bid
        rows.append({"date": pd.Timestamp(o.moment.date()), "sleeve": o.sleeve, "side": o.side,
                     "seconds": int((o.quote_moment - o.moment).total_seconds()),
                     "price_at": side_of_quote if pd.notna(quoted) and abs(o.price - quoted) < 1e-9 else ""})  # fmt: skip
    return pd.DataFrame(rows, columns=["date", "sleeve", "side", "seconds", "price_at"])


def departures(issues: pd.DataFrame, placed: pd.DataFrame, moves: pd.DataFrame = None,
               quotes: pd.DataFrame = None) -> pd.DataFrame:
    """The departures register from the compliance rows: date, rule, what happened and the consequence. moves is
    the table of move_costs(), whose difference in units each purchase on the new account gives; quotes is the
    table of late_quotes()."""
    rows = []
    kinds = issues.groupby(["date", "sleeve", "side"])["issue"].apply(set).to_dict() if len(issues) else {}
    for r in issues.itertuples():
        on_day = placed[
            (placed["date"] == r.date) & (placed["sleeve"] == r.sleeve) & (placed["side"] == r.side)
        ]
        first = len(on_day) and (on_day["rule"] == "start").all()
        noun = "purchase" if r.side == "buy" else "sale"
        etf = "equity ETF" if r.sleeve == E else "bond ETF"
        what = f"The first {noun} of the {etf}" if first else f"A {noun} of the {etf}"
        rule, happened, consequence = _DEPARTURE.get(
            r.issue, ("", "{what}: " + r.issue, "Kept in the record")
        )
        if first:
            # The rules name no day for the first purchases (the reading of rule 2 of 19 November 2026).
            day = pd.Timestamp(r.date).date()
            cycle = trading_days.cycle_day(day.year, day.month) == day
            consequence += (". No rule names the day on which the starting amount is invested, and it was invested "
                            f"on {day.day} {day:%B %Y}, " + ("a cycle day" if cycle else "which is not a cycle day"))
        elif r.issue in (MOVE_PURCHASE, MOVE_PURCHASE_WITH_CASH):
            consequence += ". " + move_cost_sentence(moves, r.date, r.sleeve)
        elif r.issue in ("outside the rule 7 window", "on a day Xetra is closed"):
            alone = kinds.get((r.date, r.sleeve, r.side), set()) <= {r.issue}
            produced = len(on_day) and (on_day["produced_by_rules"] == "yes").all()
            if alone and produced:
                consequence += ". The order is the one the rules call for, and only its time departed"
        seconds = ""
        if r.issue == QUOTE_AFTER:
            q = quotes[(quotes["date"] == r.date) & (quotes["sleeve"] == r.sleeve) & (quotes["side"] == r.side)]
            n = int(q["seconds"].iloc[0])
            seconds = f"{n} second{'' if n == 1 else 's'}"
            at = q["price_at"].iloc[0]
            consequence += (f". The execution price equals the saved {at}, and the" if at else ". The") + \
                " trade's half-spread is measured against that quote"
        cycle = _last_cycle_day_before(pd.Timestamp(r.date).date())
        rows.append({"date": r.date, "rule": rule, "what_happened": happened.format(
                         what=what, what_lower=what[0].lower() + what[1:], seconds=seconds,
                         cycle=f"{cycle.day} {cycle:%B %Y}") + ".",
                     "consequence": consequence + "."})  # fmt: skip
    return pd.DataFrame(rows, columns=["date", "rule", "what_happened", "consequence"])


def _last_cycle_day_before(day: date) -> date:
    """The last cycle day before day: this month's, or last month's when this month's is not yet past."""
    cycle = trading_days.cycle_day(day.year, day.month)
    if cycle >= day:
        last = (pd.Timestamp(day).replace(day=1) - pd.Timedelta(days=1)).date()
        cycle = trading_days.cycle_day(last.year, last.month)
    return cycle


def _units_from_proceeds(o) -> float:
    """The units a purchase on the new account bought with the sale's proceeds: all of them, or the move part."""
    if o.rule == config.MOVE_WITH_CASH:
        split = {k: float(v) for k, v in (p.split(":") for p in str(o.parts).split("|"))}
        return split[config.MOVE]
    return float(o.units)


MOVE_COLUMNS = ["sale_date", "purchase_date", "sleeve", "cost_bps", "total_bps", "nav_date"]


def move_costs(ledger: Ledger, navs_eur: pd.DataFrame, values: pd.DataFrame) -> pd.DataFrame:
    """For each change of account, per ETF and in all: the difference between the units sold and the units bought again
    with the proceeds of the sale, valued at the net asset values of the purchase day, as a share of the portfolio's
    value at the close of that day, in basis points. A purchase that also invests cash left by a cycle day counts
    only its part bought with the proceeds. A positive figure means fewer units came back than went out. It is part of the implementation
    cost, which also counts the days in cash. Empty figures until the net asset values of the purchase day are
    published."""
    moves = ledger.orders[ledger.orders["rule"].isin(config.MOVES)]
    rows = []
    for sleeve in (E, B):
        own = moves[moves["sleeve"] == sleeve]
        sales, buys = own[own["side"] == "sell"], own[own["side"] == "buy"]
        for buy in buys.itertuples():
            before = sales[sales["moment"] < buy.moment]
            if not len(before):
                continue
            day = pd.Timestamp(buy.moment.date())
            sold = -float(before["units"].sum())
            cost = np.nan
            if day in navs_eur.index and day in values.index:
                bought = _units_from_proceeds(buy)
                cost = (sold - bought) * float(navs_eur.loc[day, sleeve]) / float(values.loc[day, "value_eur"]) * 1e4
            rows.append({"sale_date": pd.Timestamp(before["moment"].max().date()), "purchase_date": day,
                         "sleeve": sleeve, "cost_bps": cost, "nav_date": day if not np.isnan(cost) else pd.NaT})  # fmt: skip
    frame = pd.DataFrame(rows, columns=[c for c in MOVE_COLUMNS if c != "total_bps"])
    if len(frame):
        frame["total_bps"] = frame.groupby("purchase_date")["cost_bps"].transform(lambda s: s.sum(min_count=len(s)))
    else:
        frame["total_bps"] = pd.Series(dtype=float)
    return frame[MOVE_COLUMNS]


def move_cost_sentence(moves: pd.DataFrame, day, sleeve: str) -> str:
    """The purchase row's sentence: the difference between the units sold and the units bought again with the
    proceeds of the sale."""
    when = pd.Timestamp(day)
    row = moves[(moves["purchase_date"] == when) & (moves["sleeve"] == sleeve)] if moves is not None and len(moves) else []
    if not len(row) or pd.isna(row["cost_bps"].iloc[0]):
        return ("The difference between the units sold and the units bought again with the proceeds of the sale is "
                f"given here once the net asset values of {when.day} {when:%B %Y} are published")  # fmt: skip
    from . import formatting as fmt

    return (f"The difference between the units sold and the units bought again with the proceeds of the sale, valued "
            f"at the net asset values of {when.day} {when:%B %Y}, is "
            f"{fmt.bps(float(row['cost_bps'].iloc[0]), signed=False)} of the portfolio's value")  # fmt: skip


def sleeve_correlation(navs_eur: pd.DataFrame, months: int = 36) -> pd.DataFrame:
    """The correlation of the two ETFs' monthly returns in euro over rolling windows of 36 months, from the
    net asset values at each month end. The month of the last net asset value counts only once it is
    complete."""
    values = navs_eur[[E, B]].dropna()
    if not len(values):
        return pd.DataFrame(columns=["window_end", "correlation"])
    last = values.index.max()
    month_end = values.groupby(values.index.to_period("M")).last()
    later = pd.date_range(last + pd.Timedelta(days=1), last.to_period("M").end_time.normalize(), freq="D")
    if any(trading_days.is_trading_day(d.date()) for d in later):
        month_end = month_end.iloc[:-1]
    returns = month_end.pct_change().iloc[1:]
    rolling = returns[E].rolling(months).corr(returns[B]).dropna()
    return pd.DataFrame({"window_end": [str(p) for p in rolling.index], "correlation": rolling.values})


def attribution(daily: pd.DataFrame, months: int = 12) -> pd.DataFrame:
    """The difference to the index blend in three parts that sum to it, from the first month end of the index
    blend to its last, once twelve months lie between: the portfolio against reference portfolio A (negative
    when the portfolio's value is below A's, as the implementation cost is then positive), the drift effect (reference A
    against reference B, the weights left to drift inside the band against restored on every cycle day) and
    the tracking difference of the two ETFs with the day mismatch (reference B against the index blend). Each
    is a difference of returns over the period, in shares."""
    columns = ["period_start", "period_end", "months", "portfolio_against_reference_a", "drift_effect", "tracking_difference",
               "total"]
    blend = daily[["date", "growth_index_blend"]].dropna() if "growth_index_blend" in daily else pd.DataFrame()
    if len(blend) < 2:
        return pd.DataFrame(columns=columns)
    dates = pd.Series(pd.to_datetime(blend["date"]).values)
    ends = dates.groupby(dates.dt.to_period("M")).max()
    later = pd.date_range(dates.max() + pd.Timedelta(days=1), dates.max().to_period("M").end_time.normalize(), freq="D")
    if any(trading_days.is_trading_day(d.date()) for d in later):
        ends = ends.iloc[:-1]  # the month of the last day is not complete
    span = len(ends) - 1
    if span < months:
        return pd.DataFrame(columns=columns)
    first, last = ends.iloc[0], ends.iloc[-1]
    rows = daily.set_index(pd.to_datetime(daily["date"]))
    growth = {c: rows.loc[last, c] / rows.loc[first, c] - 1 for c in
              ("growth_portfolio", "growth_reference_a", "growth_reference_b", "growth_index_blend")}  # fmt: skip
    p, a, b, i = (growth[c] for c in ("growth_portfolio", "growth_reference_a", "growth_reference_b", "growth_index_blend"))
    return pd.DataFrame([{"period_start": first, "period_end": last, "months": span, "portfolio_against_reference_a": p - a,
                          "drift_effect": a - b, "tracking_difference": b - i, "total": p - i}], columns=columns)  # fmt: skip

