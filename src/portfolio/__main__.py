"""Command line: python3 -m portfolio <command>, run from the repository root with PYTHONPATH=src.

Commands:
  check              read and check the ledger; list breaches of rule 7 and the fields rules 7 and 10
                     ask for that are missing or differ from the rule
  status [--date D]  units, values and weights at the last net asset values on or before D
  cycle  [--date D]  the orders rules 4 to 6 produce on the cycle day D (default: this month's); run on
                     the cycle day itself, before any order, it also saves them to private/orders/ and
                     writes the cycle report, cycles/YYYY-MM.md
  post   [--date D]  once the orders of the cycle day D are in the ledger, adds the line after the orders
                     to the cycle report
  note   [--date D]  a draft of the monthly note for the month of D, private/notes/YYYY-MM.md, with the
                     cycle day and the month's figures; the words are written by hand
  build  [--date D]  the public files in outputs/ and the dashboard, index.html at the root
  privacy            check that no figure in outputs/ is a private amount of the ledger
  regions [--month M] the equity ETF's weights by country for the allocation test, written to
                     mandate/allocation_check_regions.csv: from the cached holdings file, or with --month YYYY-MM
                     from the issuer's file of that month end as rule 11 reads it
  guide --print      print the guide to the dashboard, guide/guide.pdf, from its page, which build writes;
                     without --print, check that the PDF carries the page's words, title and author
Add --refresh to download every source again first.

Every command prints euro amounts and units, which are private: the output is for the terminal and for
files under private/, never for the repository. The cycle report and the monthly note are the exceptions:
they carry weights, shares and counts only, and they are public.
"""

from __future__ import annotations

import argparse
import sys
from datetime import date, datetime
from pathlib import Path
from zoneinfo import ZoneInfo

import pandas as pd

from . import config, cycle_report, ledger as ledger_module, notes, positions, prices, rule_11, rules_engine
from . import formatting as fmt, trading_days, valuations


def _pct(x: float) -> str:
    return f"{100 * x:.1f}%"


def _load(refresh: bool, end: date):
    records = ledger_module.read()
    held = positions.build(records, end)
    series = prices.load(refresh=refresh)
    return records, held, prices.navs_in_euro(series), series


def _stale(series: dict, day: pd.Timestamp) -> list:
    """A note for each fund whose last net asset value on or before day is from an earlier day."""
    out = []
    for sleeve, name in ((config.EQUITY, "equity_usd"), (config.BONDS, "bonds_eur")):
        last = series[name].loc[:day].index.max()
        if last < day:
            out.append(
                f"Note: the last net asset value of {config.TICKER[sleeve]} on or before {day:%Y-%m-%d} is "
                f"from {last:%Y-%m-%d}. If the fund has published one since, run again with --refresh."
            )
    return out


def _count(n: int, one: str, many: str) -> str:
    return f"{n} {one if n == 1 else many}"


def cmd_check(args) -> int:
    records = ledger_module.read()
    print(
        f"Ledger read: {_count(len(records.orders), 'order', 'orders')}, "
        f"{_count(len(records.contributions), 'contribution', 'contributions')}, "
        f"{_count(len(records.pre_book), 'row', 'rows')} recorded before the portfolio started."
    )
    breaches = records.breaches + ledger_module.late_quotes(records.orders)
    for line in breaches:
        print("  breach of rule 7:", line)
    for line in records.gaps:
        print("  not recorded:", line)
    if not breaches and not records.gaps:
        print("  No breach of rule 7 and nothing missing.")
    return 0


def cmd_status(args) -> int:
    day = args.date or date.today()
    records, held, navs, series = _load(args.refresh, day)
    v = valuations.at(held, navs, pd.Timestamp(day))
    total = v[config.EQUITY] + v[config.BONDS] + v["cash"]
    print(f"Values at the net asset values of {v['nav_date']:%Y-%m-%d} (positions at the end of {day}):")
    for sleeve in config.SLEEVES:
        units = held.loc[: pd.Timestamp(day)].iloc[-1][sleeve]
        print(
            f"  {config.TICKER[sleeve]:5} {units:16.10f} units x {v['navs'][sleeve]:9.4f} EUR = "
            f"{v[sleeve]:10.2f} EUR  {_pct(v[sleeve] / total):>6}"
        )
    print(f"  cash  {v['cash']:44.2f} EUR  {_pct(v['cash'] / total):>6}")
    print(f"  total {total:44.2f} EUR")
    return 0


def _stop_without_rows(day: date, record: pd.DataFrame = None) -> None:
    """From the cycle day of 7 December 2026, the cycle command stops when a month end it reads has no row in the
    record of rule 11: the row is written by the build, before the rules are applied."""
    if day < rule_11.cycle_day_after(rule_11.FIRST_MONTH_END):
        return
    missing = rule_11.missing_rows(day, rule_11.load_record() if record is None else record)
    if missing:
        ends = " and ".join(f"{m.to_timestamp(how='end').day} {m.to_timestamp(how='end'):%B %Y}" for m in missing)
        raise SystemExit(f"The record of rule 11, outputs/allocation_record.csv, has no row for the month end of {ends}. "
                         "Run the build first, which writes it before the rules are applied.")


def cmd_cycle(args) -> int:
    today = date.today()
    day = args.date or trading_days.cycle_day(today.year, today.month)
    expected = trading_days.cycle_day(day.year, day.month)
    if day != expected:
        print(f"Note: the cycle day of {day:%Y-%m} under rule 3 is {expected}, not {day}.")
    _stop_without_rows(day)
    records, held, navs, series = _load(args.refresh, day)
    # Units and cash as recorded up to the cycle day (a late top-up included), valued at the net asset
    # values of the last trading day before it: the latest published when the orders are placed.
    last_close = pd.Timestamp(trading_days.previous_trading_day(day))
    v = valuations.at(held, navs, pd.Timestamp(day), nav_day=last_close)
    month_top_ups = records.contributions[
        (records.contributions["kind"] == "top-up")
        & (records.contributions["moment"].dt.year == day.year)
        & (records.contributions["moment"].dt.month == day.month)
    ]
    used = positions.orders_in_month(records, day.year, day.month, moves=False)
    target, band, rule11 = rule_11.in_force(records, navs, day)
    plan = rules_engine.plan(v[config.EQUITY], v[config.BONDS], v["cash"], orders_used_this_month=used, target=target,
                             band=band)  # fmt: skip
    lines = [f"Cycle day {day} (rule 3). Values at the net asset values of {v['nav_date']:%Y-%m-%d}.", ""]
    stale = _stale(series, last_close)
    if not trading_days.us_market_open(day):
        stale.append(
            "Note: the US equity market is closed today. The orders are still placed today between "
            "15:45 and 17:00 Amsterdam time (rules/RULES.md, Amendments, rule 7)."
        )
    lines += stale + ([""] if stale else [])
    if month_top_ups.empty:
        lines.append(
            f"Warning: no top-up recorded in contributions.csv for {day:%Y-%m} (rule 2: by the 2nd)."
        )
    wb = plan.weights("before")
    lines.append(
        f"Before: equity {_pct(wb[config.EQUITY])}, bonds {_pct(wb[config.BONDS])}, "
        f"cash {_pct(wb['cash'])} ({plan.before['cash']:.2f} EUR not yet invested)."
    )
    if rule11:
        lines.append(f"Rule 11: {rule_11.line(rule11)}.")
    lines.append(
        f"Band of rule 5 ({round(band[0] * 100)} to {round(band[1] * 100)} per cent): "
        f"{'triggered' if plan.band_triggered else 'not triggered'}."
    )
    lines.append(f"Orders this month before today: {used} of {config.ORDERS_PER_MONTH}.")
    lines.append("")
    if not plan.orders:
        lines.append("No order today.")
    for k, o in enumerate(plan.orders, start=1):
        unit_value = v["navs"][o.sleeve]
        parts = ", ".join(f"rule {r}: {a:+.2f} EUR" for r, a in o.parts)
        lines.append(
            f"{k}. {o.side.upper()} {config.TICKER[o.sleeve]} ({config.ISIN[o.sleeve]}) "
            f"for {o.amount_eur:.2f} EUR  [{parts}]  "
            f"about {o.amount_eur / unit_value:.4f} units at the last net asset value"
        )
        lines.append(f"   Before placing it, screenshot the bid and ask: {config.QUOTE_PAGE[o.sleeve]}")
        if o.side == "sell":
            average = ledger_module.average_cost(records.orders, o.sleeve)
            lines.append(
                f"   Rule 10: average cost {average:.4f} EUR per unit, fees included. "
                f"Record cost_basis_eur = units sold x {average:.4f} "
                f"and realised_gain_eur = net proceeds minus cost_basis_eur."
            )
        if len(o.parts) == 2:
            share = {r: a / (o.amount_eur if o.side == "buy" else -o.amount_eur) for r, a in o.parts}
            lines.append(
                f"   Ledger: rule 4+5, and parts splits the executed units "
                f"{100 * share['4']:.2f} per cent to rule 4 and {100 * share['5']:.2f} per cent to rule 5, "
                f"written 4:units|5:units."
            )
        else:
            lines.append(f"   Ledger: rule {o.parts[0][0]}.")
    if plan.orders:
        wa = plan.weights("after")
        lines += [
            "",
            f"After: equity {_pct(wa[config.EQUITY])}, bonds {_pct(wa[config.BONDS])}, "
            f"cash {_pct(wa['cash'])}.",
            "Place the orders on this trading day between 15:45 and 17:00 Amsterdam time (rule 7), in the "
            "order listed: a sale comes first and the purchase uses its proceeds.",
        ]
    lines += plan.notes
    at = _now()
    values = {s: v[s] for s in (*config.SLEEVES, "cash")}
    checks = cycle_report.before_orders(records, day, at, values, plan.orders, target, band, rule11)
    lines += ["", "Cycle report, before the orders:"]
    lines += [f"  rule {c.rule}: {'pass' if c.passed else 'FAIL'}. {c.subject}: {c.figure}." for c in checks]
    text = "\n".join(lines)
    print(text)
    if day != today:
        print(f"\nNot saved: {day} is not today. The files of a cycle day are written only on that day.")
        return 0
    out = config.PRIVATE_DIR / "orders" / f"ORDERS_{day}.txt"
    out.parent.mkdir(parents=True, exist_ok=True)
    out.write_text(text + f"\n\nWritten {at:%Y-%m-%d %H:%M} by python3 -m portfolio cycle.\n")
    print(f"\nSaved to {out.relative_to(config.ROOT)}")
    if (records.orders["moment"].dt.date == day).any():
        print(
            "Cycle report not written: the ledger already holds orders of today, and the report comes before them."
        )
        return 0
    report = cycle_report.path_for(day)
    report.parent.mkdir(parents=True, exist_ok=True)
    report.write_text(
        cycle_report.write_before(records, day, at, values, plan.orders, v["nav_date"], target, band, rule11),
        encoding="utf-8"
    )
    print(f"Cycle report written to {report.relative_to(config.ROOT)}. After the orders are in the ledger, run: "
          "python3 -m portfolio post")  # fmt: skip
    return 0


def _now() -> datetime:
    """The time in Amsterdam, without the zone, as the ledger records times."""
    return datetime.now(ZoneInfo(config.TIMEZONE)).replace(tzinfo=None)


def _cycle_day_of(args) -> date:
    day = args.date or date.today()
    return trading_days.cycle_day(day.year, day.month)


def cmd_post(args) -> int:
    day = _cycle_day_of(args)
    report = cycle_report.path_for(day)
    if not report.exists():
        raise RuntimeError(
            f"no cycle report at {report.relative_to(config.ROOT)}; run the cycle command on the cycle day"
        )
    records, held, navs, series = _load(args.refresh, day)
    text = report.read_text(encoding="utf-8")
    values, plan = cycle_report.proposal_on(records, navs, day)
    line = cycle_report.after_orders(records, day, values, plan.orders, cycle_report.written_at(text))
    rows = cycle_report.proposal_rows(values, plan.orders)
    if any("| " + " | ".join(r) + " |" not in text for r in rows):
        line += " The proposal recomputed from the ledger differs from the one above, so the ledger changed after the report."
    report.write_text(cycle_report.add_after(text, line), encoding="utf-8")
    print(line)
    print(f"Added to {report.relative_to(config.ROOT)}.")
    return 0


def note_figures(records, navs, day: date, outputs_dir: Path = None) -> str:
    """The monthly note's line of figures for the cycle day day, each a figure the page shows. The weight after the
    cycle day is the one the proposed trades give when at least one trade was placed; when none was, the line says
    it is the weight the proposed trades give."""
    outputs_dir = Path(outputs_dir or config.OUTPUTS_DIR)
    month = pd.Period(day, "M")
    values, plan = cycle_report.proposal_on(records, navs, day)
    total = sum(values.values())
    on_day = records.orders["moment"].dt.date == day
    placed = records.orders[on_day & records.orders["rule"].isin(["4", "5", "4+5"])]
    after = values[config.EQUITY] + sum(o.amount_eur if o.side == "buy" else -o.amount_eur
                                        for o in plan.orders if o.sleeve == config.EQUITY)  # fmt: skip
    target_weights, band, _ = rule_11.in_force(records, navs, day)
    low, high = (round(x * 100) for x in band)
    month_top_ups = records.contributions[(records.contributions["kind"] == "top-up")
                                          & (records.contributions["moment"].dt.to_period("M") == month)]  # fmt: skip
    top_up = (f"Top-up (the fixed monthly contribution) recorded {month_top_ups['moment'].min().date()}"
              if len(month_top_ups) else "No top-up (the fixed monthly contribution) recorded this month")  # fmt: skip
    target = round(target_weights[config.EQUITY] * 100)
    weight_after = "after it" if len(placed) else "at the weights the proposed trades give"
    figures = [top_up,
               f"Equity weight {fmt.pct(values[config.EQUITY] / total)} before the cycle day and {fmt.pct(after / total)} "
               f"{weight_after}, against a target weight (the weight the rules aim for) of {target}%",
               f"Band ({low} to {high} per cent) {'triggered' if plan.band_triggered else 'not triggered'}",
               f"{len(placed)} trade{'' if len(placed) == 1 else 's'} placed against {len(plan.orders)} proposed"]  # fmt: skip
    monthly_path = outputs_dir / "metrics_monthly.csv"
    monthly = pd.read_csv(monthly_path) if monthly_path.exists() else pd.DataFrame()
    previous = str(month - 1)
    if "month" in monthly and (monthly["month"] == previous).any():
        row = monthly[monthly["month"] == previous].iloc[0]
        figures.append(f"Implementation cost of {previous}: {fmt.bps(row['implementation_cost_month_bps'])}")
    register = outputs_dir / "departures.csv"
    if register.exists():
        frame = pd.read_csv(register)
        n = int((pd.to_datetime(frame["date"]).dt.to_period("M") == month).sum()) if len(frame) else 0
        figures.append(f"Departures in {month}: {n if n else 'none'}")
    moved = outputs_dir / "change_of_account.csv"
    if moved.exists():
        frame = pd.read_csv(moved)
        if len(frame):
            frame = frame[pd.to_datetime(frame["purchase_date"]).dt.to_period("M") == month]
        for purchase_day, rows in (frame.groupby("purchase_date") if len(frame) else []):
            moved_bps = rows["total_bps"].iloc[0]
            figures.append(f"Change of account, purchases of {purchase_day}: the difference between the units sold and "
                           f"the units bought again with the proceeds of the sale, valued at the net asset values of "
                           f"that day, " + ("not yet valued" if pd.isna(moved_bps) else fmt.bps(moved_bps, signed=False)))  # fmt: skip
    return ". ".join(figures) + "."


def cmd_note(args) -> int:
    day = _cycle_day_of(args)
    month = pd.Period(day, "M")
    records, held, navs, series = _load(args.refresh, day)
    line = note_figures(records, navs, day)
    out = config.PRIVATE_DIR / "notes" / f"{month}.md"
    if out.exists():
        raise RuntimeError(f"{out.relative_to(config.ROOT)} exists already, and it is left as it is")
    out.parent.mkdir(parents=True, exist_ok=True)
    text = notes.draft(month, day, line)
    out.write_text(text, encoding="utf-8")
    print(text)
    print(f"Draft written to {out.relative_to(config.ROOT)}. Write the note in place of its last paragraph, then "
          f"move the file to notes/{month}.md in the repository.")  # fmt: skip
    return 0


def cmd_build(args) -> int:
    from . import outputs, site

    result = outputs.build(refresh=args.refresh, today=args.date)
    page = site.build()
    print(f"Outputs as of {result['as_of']:%Y-%m-%d}: {len(result['files'])} files in outputs/.")
    print(f"Dashboard written to {page.relative_to(config.ROOT)}.")
    # The guide's page quotes figures of the record, so its PDF is printed again when one of them moves.
    from . import guide

    reprinted = guide.keep_pdf_current(refresh=args.refresh)
    if reprinted:
        print(reprinted)
    return 0


def cmd_regions(args) -> int:
    from . import lookthrough

    if args.month:
        found = rule_11.holdings_at(pd.Period(args.month, "M"), date.today(), args.refresh)
        if found is None:
            raise ValueError(f"The issuer serves no holdings file for the month end of {args.month} yet.")
        path, as_of = found
    else:
        path = config.CACHE_DIR / "ishares" / "IE00B6R52259_holdings.csv"
        _, as_of = lookthrough.parse_ishares_holdings(path)
    frame, _ = lookthrough.parse_ishares_holdings(path)
    table = lookthrough.allocation_regions(lookthrough.equity_lines(frame), as_of)
    out = config.ROOT / "mandate" / "allocation_check_regions.csv"
    table.to_csv(out, index=False, float_format="%.6f", lineterminator="\n")
    print(f"Wrote {out.relative_to(config.ROOT)} from the holdings file of {pd.Timestamp(as_of):%Y-%m-%d}.")
    return 0


def cmd_privacy(args) -> int:
    from . import outputs

    outputs.privacy(ledger_module.read())
    print("No private figure in outputs/.")
    return 0


def cmd_quarterly(args) -> int:
    from . import quarterly

    if args.check:
        if not quarterly.issues():
            print(f"No issue in {quarterly.FOLDER}/ yet.")
            return 0
        faults = quarterly.check()
        for fault in faults:
            print(fault)
        print("Every issue rebuilds from its commit, and each PDF carries its page's words, title and author."
              if not faults else f"{len(faults)} fault(s) in the quarterly reports.")  # fmt: skip
        return 1 if faults else 0
    if not args.quarter:
        raise ValueError("name the quarter, for example 2026-Q4")
    quarter = quarterly.parse_quarter(args.quarter)
    root = Path(args.root) if args.root else config.ROOT
    if args.print:
        page = root / quarterly.FOLDER / f"{quarterly.label(quarter)}.html"
        printed = args.printed or date.today()
        out = quarterly.print_pdf(page, printed, Path(args.font) if args.font else None)
        print(f"Printed {quarterly.FOLDER}/{out.name}.")
        return 0
    if not args.commit:
        raise ValueError("name the commit whose tables the issue is built from, with --commit")
    if args.stdout:
        sys.stdout.write(quarterly.build(root, quarter, args.commit))
        return 0
    # The page is built from the commit's own tree, so the working tree cannot slip into it.
    path = quarterly.write(root, quarter, args.commit, quarterly.build_at(root, quarter, args.commit))
    print(f"Issue written to {quarterly.FOLDER}/{path.name}, from the tables of commit {args.commit}.")
    return 0


def cmd_guide(args) -> int:
    from . import guide

    if args.print:
        out = guide.print_pdf(font=Path(args.font) if args.font else None)
        print(f"Printed {guide.FOLDER}/{out.name}.")
        return 0
    faults = guide.check()
    for fault in faults:
        print(fault)
    print(f"{guide.FOLDER}/{guide.PDF} carries the words, title and author of {guide.FOLDER}/{guide.PAGE}."
          if not faults else f"{len(faults)} fault(s) in the guide's PDF.")  # fmt: skip
    return 1 if faults else 0


def main(argv=None) -> int:
    parser = argparse.ArgumentParser(prog="python3 -m portfolio")
    sub = parser.add_subparsers(dest="command", required=True)
    for name in ("check", "status", "cycle", "post", "note", "build", "privacy"):
        p = sub.add_parser(name)
        p.add_argument("--date", type=lambda s: datetime.strptime(s, "%Y-%m-%d").date())
        p.add_argument("--refresh", action="store_true")
    q = sub.add_parser("quarterly")
    q.add_argument("quarter", nargs="?")
    q.add_argument("--commit")
    q.add_argument("--root")
    q.add_argument("--stdout", action="store_true")
    q.add_argument("--check", action="store_true")
    q.add_argument("--print", action="store_true")
    q.add_argument("--printed", type=lambda s: datetime.strptime(s, "%Y-%m-%d").date())
    q.add_argument("--font")
    r = sub.add_parser("regions")
    r.add_argument("--month")
    r.add_argument("--refresh", action="store_true")
    g = sub.add_parser("guide")
    g.add_argument("--print", action="store_true")
    g.add_argument("--check", action="store_true")
    g.add_argument("--font")
    args = parser.parse_args(argv)
    try:
        commands = {"check": cmd_check, "status": cmd_status, "cycle": cmd_cycle, "post": cmd_post, "note": cmd_note,
                    "build": cmd_build, "privacy": cmd_privacy, "quarterly": cmd_quarterly, "guide": cmd_guide,
                    "regions": cmd_regions}  # fmt: skip
        return commands[args.command](args)
    except (
        ledger_module.LedgerError,
        rules_engine.BudgetError,
        notes.NoteError,
        RuntimeError,
        ValueError,
    ) as error:
        print(f"Stopped: {error}", file=sys.stderr)
        return 1


if __name__ == "__main__":
    sys.exit(main())
