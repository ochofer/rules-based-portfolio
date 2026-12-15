# Guide to the dashboard

## About the portfolio and this guide

I run the rules-based portfolio with real money under written rules, which I fixed, and tagged in the public repository, before its first trade. I hold two exchange-traded funds in it, or ETFs, which are funds whose shares are bought and sold on a stock exchange like the shares of a company: a global equity ETF and a euro government bond ETF. I paid in a starting amount before the first purchase, and I pay in a fixed contribution every month. The rules produce the trades I place, and I keep every departure from them, a trade placed or left unplaced other than as the rules require, in a register. A program in that repository computes every figure on the dashboard from the ledger, the private list of my contributions and trades, and from the data the ETFs' issuers publish.

I publish those figures on the dashboard, which I rebuild every Monday and on each day I apply the rules. Its views are Overview, Performance, Portfolio, Risk and Method. The Overview says where the portfolio stands against its rules. Performance gives what the portfolio has returned, what I have paid in and what running it costs, and Portfolio what it holds and how the rules keep its weights near their targets. Risk estimates how far the portfolio could fall and applies the rules to a longer history, and Method explains how I set up the portfolio and holds the terms and the written record of each month.

In this guide I explain every view, part, key figure and exhibit of the dashboard for readers with or without a background in finance: what each one shows, how to read it, where its numbers come from and what it cannot tell. The program builds the guide with the dashboard, so its figure and table numbers are the dashboard's. Each entry opens with a link to its place on the dashboard, and the references in the text link to the entry they name. I first set out the ideas the entries assume, in Before you start, and then how to find the entry for a question, in How to find what you need.

## Before you start

The entries assume thirteen ideas, which recur across the views of the dashboard.

**The portfolio, its sleeves and their weights.** The portfolio is the two ETFs I hold under the rules, plus any contribution not yet invested, which I hold as cash. A sleeve is the part of the portfolio held in one ETF: the equity sleeve holds the iShares MSCI ACWI UCITS ETF, whose index covers large and mid-sized companies in developed and emerging markets, and the bond sleeve holds the Vanguard EUR Eurozone Government Bond UCITS ETF, whose index covers euro area government bonds. A sleeve's weight is its value divided by the value of the portfolio, in per cent.

**Target weights, the split and the band.** A target weight is the weight the rules aim for in a sleeve. Rule 1 sets the target weights at 70 and 30 per cent for equity and bonds, rule 11 can change them, and the dashboard gives those in force. A split is the pair of target weights, written equity/bonds. The band is the interval five points either side of the equity target weight, from 65 to 75 per cent at the target weights of rule 1. Inside it I sell nothing, and when the equity weight is outside it on the day I apply the rules, I bring the portfolio back to its target weights that day.

**The cycle day, the top-up and the trades.** The cycle day is the day each month on which I apply the rules: the 5th, or the first trading day after it when the 5th is not one, a trading day being a day on which Xetra, the Frankfurt exchange where both ETFs are listed in euro, is open. The top-up is the fixed monthly contribution, 5 per cent of the starting amount, which I pay in by the 2nd and invest on the cycle day in the sleeve furthest below its target weight. A trade is a purchase or a sale of one ETF's shares on the account. The rules allow at most five trades a month, and I place each between 15:45 and 17:00 Amsterdam time.

**Net asset value.** An ETF's net asset value is the value of one of its shares at the close of a day, as its issuer publishes it, usually on the next working day. The program values the portfolio at these values, and converts the equity ETF's from US dollars at the reference rate of the European Central Bank (ECB). Because the values arrive a day late, the figures end at the last day for which both ETFs have published one, and the date under the dashboard's title is that day.

**Growth of 100, with contributions removed.** Most charts of returns start at 100 and show what 100 of the starting amount would have become. The program removes contributions from these lines, so a top-up does not count as a gain: each day's change is the return on the money the portfolio held that day, and the program chains the days together. This is the time-weighted return. The money-weighted return counts the timing of the contributions as well, since it is the rate at which the contributions, each from its own date, grow to the portfolio's value. The two differ when money arrives just before a rise or a fall.

**Reference portfolios A and B.** A reference portfolio is a portfolio computed from the same contributions and the same prices as the portfolio, without costs. Reference portfolio A follows the same rules and buys at net asset value, so it is the portfolio as the rules would have run it if placing a trade cost nothing. Reference portfolio B receives the same contributions and goes back to the target weights on every cycle day.

**The implementation cost.** The implementation cost is reference portfolio A's value relative to the portfolio's, with contributions removed: what running the portfolio has cost against the rules followed at no cost. A basis point is one hundredth of a percentage point, so 10 basis points are 0.1 per cent, and I give the implementation cost in basis points. The implementation cost is positive when the portfolio is worth less than reference portfolio A and negative when it is worth more, as when a purchase of mine filled below the day's net asset value.

**Drawdown, worst fall and the risk limit.** A drawdown is the fall in the portfolio's value below its previous peak on a given day, with contributions removed, in per cent. The worst fall is the largest drawdown over a period. The risk limit is the worst fall the mandate, the document that sets the portfolio's objective, aims to stay within: about one third, tested as 35 per cent, with 40 per cent as an outer bound.

**Look-through.** The look-through is the portfolio's exposure to the securities inside the two ETFs, each ETF's holdings weighted by the ETF's weight in the portfolio. It turns two funds into the companies, countries, sectors, currencies and bonds that the portfolio holds through them.

**The record, history and simulations.** The dashboard shows three kinds of numbers, and each exhibit says which kind it shows. The record is what the program computes from the ledger and from the prices, since the first purchase. The allocation test, from which I set the split, and the simulations use index returns from February 1999 to December 2025, which run back before the two ETFs existed, to show how the rules behave over a longer history, and they are never part of the record. A record of five to ten years cannot show that one set of rules gives a higher return than another, so I do not offer the record's returns as evidence for the rules.

**Growth per year, volatility and correlation.** Growth per year is the compound annual return, with contributions removed. Volatility is the standard deviation of returns, a measure of how widely they spread around their average, and the dashboard gives it for a year. A correlation runs from −1, when two returns always move in opposite directions, through 0, when they are unrelated, to 1, when they always move together.

**Exhibits and their parts.** Every chart is a figure, and every table that stands on its own is a table, and the program numbers each in page order across the views. Under the title, a line gives the unit or the dates and the basis of the numbers. A note explains what the exhibit shows. The source line gives where its data come from, how the program calculates them, how often and over which dates, what they cover and the currency, then the file in the repository that holds its numbers. A Table toggle opens the numbers behind the chart. Nothing depends on hovering over a chart, since every value is in its table.

**The index blend and the comparators.** The benchmark, the portfolio against which a manager's work is measured, is here the index blend: the indices of the two ETFs, MSCI ACWI net total return and the Bloomberg Euro-Aggregate Treasury index, in euro, at the target weights, rebalanced at each month end. A comparator is a portfolio that receives the same contributions on the same days, valued without costs, and differs from the portfolio in one choice, such as another split, a single fund, the global market portfolio, which holds every asset class at its share of the world's invested market value, or savings at the euro short-term rate, the rate at which banks borrow euro overnight without collateral.

Four of the terms defined above are also referred to by other names: a trade as an order, the word the rules and the mandate use; growth per year as the compound annual growth rate, or CAGR; the worst fall as the maximum drawdown; and the look-through as an x-ray of the portfolio.

## How to find what you need

I follow the dashboard view by view, in its own order, and each entry carries the dashboard's own figure or table number. Four aids lead to an entry:

- **Contents**, at the top of the guide: every view, part, figure and table, each a link to its entry.
- **Where to look**, just below: the things readers most often want to know, each with the entries that give it.
- **Index**, near the end: subjects from A to Z, each with the entries that cover it.
- **Terms**, at the very end: the definition of every term the dashboard uses in a sense of its own.

Each entry opens with a link to its place on the dashboard, and every figure or table named in the text, e.g., ⟦c3⟧, is a link to that exhibit's entry.

### Where to look

The entries named after each question below answer it.

**Where the portfolio stands today**

- The split between shares and bonds, against the target and the band: [The key figures](#the-key-figures), ⟦c2⟧
- How far the portfolio is below its last peak: [The key figures](#the-key-figures), ⟦c4⟧
- What the rules would do on the next cycle day: ⟦c2⟧, [Cycle reports](#log-cycles)
- The trades I placed this month, against the allowance of five: [The key figures](#the-key-figures), ⟦c6⟧
- The portfolio's terms in one place, i.e., the funds, the band, the contributions, the costs and the benchmark: [Key facts](#key-facts)

**Returns**

- What the portfolio has returned since the first purchase: [The key figures](#the-key-figures), ⟦c3⟧, ⟦c24⟧
- The portfolio against its benchmark, the index blend: ⟦c3⟧, ⟦comparisons-same-rules⟧, ⟦attribution⟧
- The portfolio against its comparators, e.g., another split, a single fund, the global market portfolio or savings: [Comparisons](#comparisons), ⟦comparisons⟧, ⟦comparisons-splits⟧, ⟦comparisons-one-fund⟧, ⟦comparisons-market⟧, ⟦comparisons-savings⟧
- Whether a difference is larger than chance alone would make it: ⟦comparisons-differences⟧
- Where a difference came from, effect by effect: ⟦comparisons-effects⟧, and on 27 years of history ⟦history⟧ and ⟦history-windows⟧
- The money I paid in, and what markets added to it: ⟦c9⟧, ⟦c10⟧

**Costs**

- What running the portfolio has cost since the first purchase, and month by month: ⟦c8⟧, ⟦c7⟧
- What the two ETFs cost each year: ⟦ownership⟧
- What a bank would charge for the same split: ⟦comparisons-managed⟧

**Holdings**

- The regions, countries, sectors and largest companies held through the equity ETF: ⟦c11a⟧, ⟦c11b⟧, ⟦c12⟧, ⟦c14⟧
- The governments the bond ETF lends to, for how long and at what credit quality: ⟦c15⟧, ⟦c16⟧, ⟦c17⟧
- The exposure to the US dollar and other currencies: ⟦c13⟧
- Whether the equity ETF leans towards a factor, i.e., a trait such as size or value by which stocks are grouped: [Factor exposures](#factors), ⟦c18⟧, ⟦c19⟧

**Risk**

- How volatile the portfolio is, and how much it could lose in a month: [The risk tiles](#the-risk-tiles)
- How far it could fall over years: ⟦c25⟧, ⟦c28⟧, ⟦stress⟧
- Which parts of the portfolio carry its risk: ⟦c30⟧, ⟦c31⟧, ⟦c32⟧
- How often the rules call for trades, and how they behaved over 1999 to 2025: ⟦c26⟧, ⟦c27a⟧, ⟦c27b⟧

**The design and the record**

- How I set the split: ⟦c21⟧, ⟦c25⟧, ⟦c33⟧
- Why these two ETFs: ⟦c22⟧
- Why the portfolio has no optimiser, no views and no signal, and does not hold the S&P 500 alone: [What the portfolio does not do, and why](#method-not-done), ⟦c34⟧
- The rules, and how a rule changes: [The rules](#method-rules)
- Where the numbers come from, and how they are checked: ⟦sources⟧, ⟦controls⟧
- Any departure from the rules: ⟦departures⟧
- What happened in a given month or quarter: [Monthly notes](#log-notes), [Cycle reports](#log-cycles), ⟦c24⟧, [Quarterly reports](#log-quarterly)

## The page around the views

The navy strip and the title block at the top, the bar of views and the footer stay the same on every view.

**The menu and the title block.** The navy strip at the top carries the site's menu. Under it, the title block gives a line on what the dashboard covers, the date of the figures and the day of the last build, and links to the rules, the mandate, this guide and the code. When the prices and the holdings have different dates, as after a cycle day whose trades are not yet valued, the title block gives both dates.

**The bar of views.** The five views are tabs in one bar, which stays at the top of the screen as the page scrolls, and each view opens with one line that says what it shows. On a narrow phone the bar scrolls sideways, and a fade marks each side beyond which more tabs lie. A link to a part of a view opens that view at that part, and a link to a part keeps working when the page is rearranged.

**The footer.** The footer states the basis of the returns: in euro, at the issuers' net asset values, after costs, time-weighted except where the money-weighted return is named, and no evidence for the rules, since past performance is no guide to future returns. It closes with the date of the last build and a link to the code.

## ⟦view:overview⟧ Overview

The Overview shows where the portfolio stands against its rules. Four key figures run across the top, a sentence on the returns sits under them, and two figures side by side follow. The key facts stand beside them, and after them on a phone.

### The key figures

The four key figures are the ones a reader checks first, each with a line under it that names what it is measured against.

**Equity weight.** The equity sleeve's weight on the record's date. The line under it gives the target weight and the band in force.

**Drift from target.** The equity weight minus its target weight, in percentage points. The band allows a drift from −5 to +5 points before the rules sell anything.

**Drawdown now.** The fall of the growth of 100 below its previous peak on the record's date, in per cent. Zero means that the portfolio is at a new peak.

**Trades this month.** The trades I placed in the current month, against the allowance of five set by rule 6. Unlike the record, this figure also counts trades I placed after the last net asset values, since the allowance applies to trades as I place them.

The sentence under the key figures gives the return since the first purchase in two forms, both in euro and after costs. The time-weighted return is the growth of 100 of ⟦c3⟧, less 100, in per cent, with contributions removed. The money-weighted return counts the timing of the contributions as well, which the time-weighted return removes. Within the first year both are cumulative and not annualised, and I show no annual figure, since I show past performance for complete twelve-month periods only. From the first full year on, I give both per year.

### ⟦c2⟧ Allocation against the target and the band

⟦c2⟧ shows the weights of the two sleeves on the record's date against their target weights. Each bar is a sleeve's weight, navy for equity and slate grey for bonds, with its value at its end, and the black tick on each bar is its target weight. The shaded interval behind the equity bar is the band, from ⟦value:band_low⟧ to ⟦value:band_high⟧ per cent, labelled above it. The bond sleeve has no band of its own, since its weight is what the equity weight and the cash leave. The note gives cash, the contributions not yet invested, and the table lists all three weights.

The figure shows what the rules would do on the next cycle day at these weights. When the equity bar ends inside the shaded interval, the rules sell nothing on that day and the top-up alone moves the weights towards their targets. When it ends outside, I bring the portfolio back to its target weights on the next cycle day (rule 5). A trade I place after the last net asset values enters the figure with the next ones, and the note names it.

### ⟦c4⟧ Drawdown against the mandate's risk limit

⟦c4⟧ shows how far the portfolio has been below its previous peak on each day since the first purchase. The filled navy area is the drawdown, drawn downwards, so the deeper the area, the larger the fall, and the end of the line carries the latest value. The axis runs to the mandate's outer bound of 40 per cent, or deeper once a fall passes it, and the dashed line is its risk limit, tested as 35 per cent. The grey line, from the second month end, is the index blend's drawdown at month ends, and the note gives the worst fall to date.

The figure and the mandate measure falls differently. The mandate's test used month-end values, which miss falls that reverse within a month, while the figure uses daily values, so the worst daily fall is at least as deep as the worst month-end fall. A drawdown is never a reason to act: under rule 8 a fall in prices neither pauses the cycle nor adds a trade.

### ⟦#key-facts⟧ Key facts

The key facts set out the portfolio's terms in ten rows: the two sleeves with the full names of their ETFs and their target weights, the band, the contributions, the rebalancing, the risk limit, the ongoing costs of the two ETFs at the sleeve weights with each ETF's own, the valuation in euro at the issuers' net asset values, the day of the first purchase, and the benchmark, the portfolio against which a manager's work is measured. Each ETF also has a distributing share class under another ISIN, so the full name identifies the fund held. An ETF's ongoing costs are its TER plus its transaction costs, which is why the equity ETF's figure here is above its TER of 0.20 per cent. The benchmark is the blend of the two funds' own indices at the target weights, rebalanced at each month end, which the dashboard calls the index blend, and the row links to the part of the Method view that explains it. The rules and the mandate, linked under the title, set out each of the terms in full.

## ⟦view:performance⟧ Performance

The Performance view shows what the portfolio has returned since the first purchase, how that sets against its comparators, what I have paid in and what running it costs. It opens with the growth of 100, followed by three parts, Comparisons, Contributions and Costs.

### ⟦c3⟧ Growth of 100: the portfolio, the reference portfolios and the index blend

⟦c3⟧ shows what 100 of the starting amount has become since I invested it, beside the two reference portfolios and the index blend, all with contributions removed. The navy line is the portfolio, labelled with its last value. The dark grey line is reference portfolio A, the same rules without costs: the same contributions, and the rules applied to its own values on the same cycle days, with its trades filled at the day's net asset value in fractional units and no commission or spread. The mid grey dotted line is reference portfolio B, back to the target weights on every cycle day. On a cycle day on which the top-up alone brings reference portfolio A back to the target weights, the two end the day alike, so the dotted line lies on the dark grey one until a month in which the top-up is not enough, and the note under the figure says so while it does. The light grey line is the index blend, the portfolio's benchmark: MSCI ACWI net total return and the Bloomberg Euro-Aggregate Treasury index, in euro, at the target weights, rebalanced at each month end to the target weights in force on that day. The target weights are 70 and 30 per cent until rule 11 changes them, and a change enters the blend at the first month end after the cycle day it applies from. The blend is monthly, starts at the portfolio's level on the first month end, and ⟦c3⟧ shows it once a second month's returns are published.

Three comparisons sit on this chart, and each measures one thing. The gap between the portfolio and reference portfolio A is the implementation cost, which ⟦c8⟧ follows. The gap between reference portfolio A and reference portfolio B is the drift effect: reference portfolio B's return minus reference portfolio A's, which measures going back to the target weights on every cycle day in place of letting the weights drift inside the band, before costs. The gap between the portfolio and the index blend adds the tracking difference of the two ETFs, each fund's calendar-year return minus its index's, and from the twelfth month end ⟦attribution⟧ splits it into these three parts. Over a record this short, none of the gaps says whether the rules are good ones.

The line under the figure links to the part of the Method view that explains [what the portfolio does not do](#method-not-done): why it has no optimiser, no single market index as its benchmark, no views and no signal.

### ⟦#comparisons⟧ Comparisons

The Comparisons part sets the record beside comparators: portfolios that receive the same contributions on the same days, valued in euro at the issuers' net asset values or at a published rate, without costs. Each comparator differs from the portfolio in one choice, and every return or difference in the part stands beside its volatility, its worst fall and the range chance alone produces over the same span. The part opens with a line of links, one to each pane by its headline, then a summary table and a pair of charts, always shown. Seven panes below them open on a tap and print open, each under a headline and a lighter line that names what it holds. The six panes of comparators sit under the label The comparators, and the pane that explains the differences sits apart under its own label, with a link to the same effects on history in the Method view. A link in the line at the top opens its pane and brings its headline to the top of the window. The benchmark, the index blend, has values at month ends only, so its statistics, its difference and its place on the charts start at the sixth month end. A daily comparator's volatility, correlation, difference and range start at its 20th daily return, about a month.

### ⟦comparisons⟧ The portfolio and its comparators since the first purchase

⟦comparisons⟧ gives one row for the portfolio and one for each comparator: the benchmark, the same rules with the first-ranked funds, reference portfolios A and B, the same two ETFs at 100/0, 90/10, 80/20 and 60/40 under the same rules, with 70/30 fixed from the first cycle day on which rule 11 changes the target weights, six single funds held in place of the two ETFs, the global market portfolio, savings at the euro short-term rate, and a bank's managed profile at 70 and 30 per cent, which has no return to show. The euro short-term rate is the rate at which banks borrow euro overnight without collateral, which the European Central Bank publishes each working day. For each row it gives the time-weighted return since the first purchase, cumulative and not annualised, the volatility, the worst fall, the difference to the portfolio's return in percentage points, the range chance alone produces, and the window of days both series cover. The volatility here is the standard deviation of daily returns times the square root of 252, so a figure for a year.

The range shows whether a difference is larger than chance alone would make it over the same span. The tracking error is the standard deviation of the difference between the portfolio's return and a named reference's, as a figure for a year. The tracking error against the comparator, from daily differences, is the standard deviation of the daily differences between the comparator's return and the portfolio's, times the square root of 252, and the range's half-width is twice that tracking error times the square root of the years. It ignores compounding and treats the daily differences as independent. A difference inside the range is one that chance alone produces often over a span this long. Volatility, worst falls and correlations become informative within months, and differences of return over years, so over the record's first months a difference says nothing about either rule set.

### ⟦comparisons-differences⟧ The difference of each comparator to the portfolio, and its range

⟦comparisons-differences⟧ shows each comparator's difference as a navy bar from zero, over a light bar for its range, centred on zero. A navy bar that ends inside its light bar is a difference chance alone would produce over the same span. The table gives each difference with its range, the comparator's volatility and its worst fall.

### ⟦comparisons-ladder⟧ Volatility against return since the first purchase

⟦comparisons-ladder⟧ places each comparator by its volatility on the horizontal axis and its return since the first purchase on the vertical axis. The splits under the same rules lie on one grey line, from 60/40 to 100/0 through reference portfolio A, the same rules at the target weights in force, and the navy dot is the portfolio. Once rule 11 has changed the target weights, the line runs through 70/30 fixed and reference portfolio A is a dot of its own. Each other comparator is a dot in its own colour, named in the legend. Savings sit near zero volatility. More equity always means more volatility, while the return of these few weeks can fall as equity rises, as it does when stock markets fall, so the chart shows the risk each split took and the return it earned over these days. The return to expect from a split is a question for decades of data, which the allocation test in the Method view holds. The table adds each worst fall and range.

### ⟦comparisons-same-rules⟧ The benchmark and the rules without costs

The first pane holds the benchmark, the same rules with the first-ranked funds, and reference portfolios A and B. ⟦comparisons-same-rules⟧ shows the return of each of the last three minus the portfolio's over time, in percentage points, with the portfolio at zero. Reference portfolio A's line is the implementation cost of ⟦c8⟧ with the opposite sign and in percentage points, and the gap between the lines of A and B is the drift effect. The same rules with the first-ranked funds holds the first equity fund of the rules' own ranking, SPDR MSCI ACWI, which the account does not offer, in place of the iShares fund held, and the bond fund held, which ranks first, under reference portfolio A's rules. Its two funds track the benchmark's two indices, and it has a value every day. Its line stays close to reference portfolio A's, since both equity funds track the same index. The benchmark remains the index blend. It has values at month ends only, so it has a row in the pane's table and no line in its chart. Its figures appear as the note under ⟦comparisons⟧ says, and its growth is in ⟦c3⟧. From the sixth month end the pane's note gives the realised tracking error, the standard deviation of the monthly differences between the portfolio's return and the benchmark's, times the square root of 12, with the number of differences it rests on. The rows under the chart give every measure, with the dates of each worst fall and each comparator's correlation of daily returns with the portfolio's.

### ⟦comparisons-splits⟧ Other splits of equity and bonds

The second pane runs the portfolio's own rules around other target weights: 100/0, 90/10, 80/20 and 60/40, each with the band of rule 5 five points either side of its target, which never binds for 100/0, on the same two ETFs, contributions and cycle days, without costs. From the first cycle day on which rule 11 changes the target weights, it also holds 70/30 fixed, 70 and 30 per cent with the band from 65 to 75 on every cycle day, where reference portfolio A holds the target weights in force, so that a change of the target weights stays visible beside the record. ⟦comparisons-splits⟧ shows each one's difference to the portfolio over time, and the rows under it give every measure. A split with more equity moves further from the portfolio whenever equities move.

### ⟦comparisons-one-fund⟧ One fund instead of two

The third pane shows what a single fund would have done with the same money. Each fund takes the same contributions on the same days at its net asset value in euro, and the program holds it throughout without costs: the S&P 500 alternative of the Method view, an MSCI World fund, Vanguard's LifeStrategy 60% and 80% Equity, which hold stocks and bonds in one fund, a Nasdaq-100 fund and the Mag7 fund, which holds seven large US companies. ⟦comparisons-one-fund⟧ shows each one's difference to the portfolio over time, and the rows under it give every measure. The Mag7 fund publishes net asset values from 4 November 2026, so its line starts on that day, with the portfolio's value at that close, and each of its figures runs over that window. A fund that holds only US companies moves with one market, so its line can move far from the portfolio's within weeks.

### ⟦comparisons-selection⟧ How the one-fund comparators' funds were chosen

⟦comparisons-selection⟧ lists the funds the rules' own criteria ranked for the S&P 500, the MSCI World and the Nasdaq-100, with the index in place of the global index, and the comparator takes the first one the account offers. Each row gives the fund's TER, its tracking difference in each of the three calendar years and their average, whether the account offers it and the date of its factsheet. I fixed the MSCI World and Nasdaq-100 funds with their ISINs on 10 November 2026, before I read any of their values, as I did for the two ETFs held in the ETF selection of the Method view. I fixed the S&P 500 fund on 6 November 2026 with the S&P 500 alternative.

### ⟦comparisons-market⟧ The global market portfolio

The fourth pane holds the global market portfolio, every asset class at its share of the world's invested market value, a comparator the portfolio's design names. The benchmark remains the index blend. Its weights are those of Doeswijk, Lam and Swinkels at the end of 2023, from version 6 of the data update of their 2014 paper on the global multi-asset market portfolio, for eight classes: equities, government bonds, investment-grade credits, private equity, real estate, emerging-market debt, inflation-linked bonds and high-yield bonds. The data update gives two cautions of its own: its private equity is Preqin's figure for private capital, and since the paper countries such as China have entered developed bond indices, so part of emerging debt is counted twice. The comparator takes the same contributions on the same days. It started from the published weights carried to the day before the first purchase by each class fund's return in euro, holds them as they move with prices, as the market holds them, and invests each top-up in proportion to what it holds. Carried weights are not the market's weights of that day, since issuance and repayment also move the market's. The comparator holds each class through one ETF at its net asset value in euro without costs, and government bonds and investment-grade credits share one global aggregate bond fund. ⟦comparisons-market⟧ shows its difference to the portfolio over time, and the rows under it give every measure. Its equity-like share, equities, private equity and real estate together, is about 55 per cent in the published weights and about 64 per cent once carried to the comparator's start, against the portfolio's 70, and nothing scales it to the portfolio's risk, so its line moves with equities as a split's does.

### ⟦comparisons-market-weights⟧ The global market portfolio's weights and funds, by asset class

⟦comparisons-market-weights⟧ gives each asset class with its fund, the fund's ISIN and TER, and the class's weight three times: as published for the end of 2023, carried to the comparator's start, and at the last close. Each fund is the first in its class's ranking under the rules' own criteria that the account offers (method/selection_market_portfolio.csv), and the comparator holds equities in the portfolio's own equity ETF. I fixed the funds with their ISINs on 10 November 2026, and the ranking's last column records each value I saw of a fund before I fixed it. The account offers the aggregate fund only in its distributing class, so the program adds its distributions back on their ex-dates. It offers no inflation-linked fund that passes the criteria, so the comparator holds that class in the aggregate fund. Listed private equity companies and listed property companies stand in for the private funds and the invested real estate the dataset counts. The last row gives the TERs weighted by the published weights, a cost the comparator does not carry, since every comparator is valued without costs.

### ⟦comparisons-savings⟧ Savings

The fifth pane holds the contributions at the euro short-term rate, compounded daily on calendar days at the rate divided by 360, the convention of the money market. ⟦comparisons-savings⟧ shows its difference to the portfolio over time. Its volatility is above zero only because interest lands in three-day steps over weekends, and I do not show its correlation with the portfolio, since the rate barely moves from day to day.

### ⟦comparisons-managed⟧ Not like for like: a bank's managed profile

The sixth pane sets the portfolio beside what a bank charges to run the same split. Rabobank's Rabo Beheerd Beleggen Basis manages index funds in four profiles, and its profile Offensief holds 70 and 30 per cent in equity and bonds. Rabobank publishes returns by calendar year only, after the funds' costs and before its own, and none over the record's dates, so the profile has no figures in the comparisons and is not like for like. Costs are therefore all this pane compares. ⟦comparisons-managed⟧ gives one row each for the portfolio, the two LifeStrategy funds and the profile, with the costs a year in basis points, what they are made up of, and their source and date. The program reads the profile's costs from Rabobank's published cost overview at each build. The portfolio's implementation cost since the first purchase is in a sentence under the table, since it is cumulative and not a cost a year.

### ⟦comparisons-effects⟧ Where each difference came from

The seventh pane splits each comparator's difference into named effects. ⟦comparisons-effects⟧ starts at the portfolio's money-weighted return, adds each effect as a bar to the right or to the left, and ends at the comparator's money-weighted return. The selector above it picks the comparator, and the table under it gives every comparator's effects side by side, with both returns of both and each comparator's difference, range, volatility and worst fall.

The program computes the effects day by day and sums them by month and over the record. The implementation effect is reference portfolio A's return minus the portfolio's, and it has the sign of the implementation cost. The drift effect is reference portfolio B's return minus reference portfolio A's. The invested part of a portfolio is its value less its cash. The split effect is the difference in the share of equity in the invested part times the equity ETF's return in US dollars minus the bond ETF's return, and the dollar effect is the same difference times the gap between the equity ETF's return in euro and in US dollars, so the two together are the effect of the split in euro. The cash effect is the difference in cash weight times the return of the invested part. For a comparator that holds other funds, the difference runs through the two ETFs held at the comparator's own equity share, which gives the cash, split and dollar effects by the same definitions. Regions is then the comparator's equity share times the sum over the four MSCI regions of its weight in the region minus the held ETF's, times the region's index return in euro, the allocation term of Brinson and Fachler. Within each region is the rest: which companies each fund holds inside a region, its costs and its timing against the indices. For the global market portfolio, the difference runs through the two ETFs held at its equity-like share. Equity classes is the weight of private equity and of real estate times each fund's return in euro minus the equity ETF's, and bond classes is the weight of each bond class times its fund's return in euro minus the bond ETF's. Each dollar fund's conversion to euro goes to the dollar effect, less the equity ETF's for an equity-like class, so the currencies inside a bond fund's dollar return stay in bond classes. For savings, the bond ETF's return against the rate is split three ways at the yield of the ECB's curve at the bond ETF's duration: the rate against the yield the bonds earn over the days, the duration times the change in that yield, and the rest of the bond return. The LifeStrategy funds hold global bonds hedged to the euro, which that curve does not price, so their bond rows are n/a. Timing of contributions is the comparator's money-weighted return minus its time-weighted return, less the portfolio's, and compounding is what the daily sums leave of the difference over the whole record. On each day the effects sum exactly to the difference of that day's returns. An effect that does not apply to a comparator is zero.

### ⟦#contributions⟧ Contributions

The Contributions part separates the money paid in from the gains and losses on it. Its figures are in units of the starting amount, which counts as 100, so the part shows the portfolio's money without publishing a euro amount.

### ⟦c9⟧ Money paid in and the value of the portfolio

⟦c9⟧ compares what I have paid into the portfolio with what it is worth. The starting amount counts as 100 units and each top-up adds 5. The grey line is the money paid in, which steps up with each top-up, the navy line is the portfolio's value, and the shaded area between them is the gain or loss on the money paid in. Unlike ⟦c3⟧, this figure keeps the contributions in, since it shows money and not returns.

### ⟦c10⟧ Market effect and contribution by month

⟦c10⟧ shows, for each month, how much the portfolio's value changed through markets and how much through new money. The upper panel is the market effect, the month's change in value that did not come from contributions, in per cent of the value at the start of the month. The lower panel is the contribution, the money paid in during the month, in the same unit, and the table gives both by month. Together the two make up the month's change in value. While the portfolio is young, a top-up of 5 per cent of the starting amount can be large against a month's market effect.

### ⟦#costs⟧ Costs

The Costs part measures what running the portfolio costs. It separates two kinds of cost: the cost of placing the portfolio's trades, measured against reference portfolio A, and the ETFs' own yearly costs, which the ETFs take inside their net asset values.

### ⟦c7⟧ Cost per month by source

⟦c7⟧ splits each month's implementation cost into four sources. Each bar is a month, in basis points of the portfolio's value on the day of each trade, and its four parts are shades of navy, from the darkest for the price paid against net asset value, through the currency conversion and the half-spread at execution, to the lightest for the commissions. A part below zero is a saving. The table adds the trades without a recorded bid and ask and the month's total.

The four sources have exact meanings. The half-spread is half the gap between the ask and the bid quoted when a trade is placed, which is what buying or selling at once costs at that moment. The commissions are the broker's fees, and the currency conversion is the cost of changing euro into another currency, which neither ETF needs, since I buy both in euro, so this part is zero. The price paid against net asset value is the gap between each trade's price and the ETF's net asset value of that day, beyond the half-spread. The program computes it as the month's implementation cost minus the other three, so the four parts of a month add up to that month's implementation cost in ⟦c8⟧. For a trade without a recorded bid and ask the program cannot measure the half-spread, and it stays inside the price paid against net asset value.

One month's sign says little. A trade fills at a price during the day while the net asset value is set at the close, so the price paid against net asset value can be negative as well as positive.

### ⟦c8⟧ Implementation cost, cumulative

⟦c8⟧ follows the implementation cost since the first purchase, cumulative, in basis points. The line is reference portfolio A's value relative to the portfolio's, with contributions removed, and it is positive when reference portfolio A is worth more, that is, when running the portfolio has cost money. The line at zero marks no cost at all, and the end of the line carries its last value.

The line and ⟦c7⟧ are two views of the same cost. A cost of 10 basis points in one month of ⟦c7⟧ moves this line up by 10 basis points in that month, so the slope of the line is the cost of each month. The ETFs' yearly costs are not in it, since reference portfolio A pays them too, inside the same net asset values.

### ⟦ownership⟧ What the portfolio costs a year

⟦ownership⟧ sets the ETFs' yearly costs beside the implementation cost. For each ETF it gives the ongoing costs, its TER, or total expense ratio, plus its transaction costs, as the ETF's key information document states them, with the document's date and the ETF's weight. The portfolio's row weights the two ETFs by their sleeve weights, and a cash row completes the weights.

The note sets the implementation cost of ⟦c8⟧ beside the ongoing costs and explains its sign trade by trade. The two numbers measure different things: the ongoing costs are what holding the ETFs costs every year, which the ETFs take inside their values, and the implementation cost is what placing the portfolio's own trades has cost since the first purchase.

## ⟦view:portfolio⟧ Portfolio

The Portfolio view shows what the portfolio holds and how the rules keep the equity weight in its band. Its three parts are Rebalancing, Look-through and Factor exposures, i.e., the equity ETF's exposures to the common factors.

### ⟦#rebalancing⟧ Rebalancing

The Rebalancing part shows the equity weight against its band and every trade against the rules. Rebalancing means moving the weights back towards the target weights, through the top-ups (rule 4) or through the band (rule 5).

### ⟦c5⟧ Equity weight in its band, with every trade

⟦c5⟧ follows the equity weight day by day since the first purchase and marks each trade on the day I placed it. The navy line is the equity weight, the shaded interval is the band in force, and the black line is the target weight in force. A navy dot marks a purchase of the equity ETF and a smaller slate dot a purchase of the bond ETF, drawn smaller so that a day with both purchases shows both. A red diamond labelled "Band trade" marks a day on which I brought the portfolio back to its target weights under rule 5, and an open orange circle marks a trade that the rules called for and that I did not place. A navy triangle pointing down marks a sale of the equity ETF and a smaller slate one a sale of the bond ETF. During a change of account, the days on which the portfolio held only cash are shaded grey, the line breaks over them, and the sales are drawn at the equity weight of the day before. The table gives each day's weights of equity, bonds and cash.

Between cycle days the line moves with markets alone, since I place no trade. On a cycle day the top-up moves it towards its target weight, and only when the weight has left the band do I bring it back to the target weight exactly. A trade I place after the last net asset values enters the figure with the next ones, and the note names it.

### ⟦c6⟧ Trades per month against the allowance of five

⟦c6⟧ counts the trades I placed in each month. Each bar is a month's trades, and the line at five is the allowance of rule 6, the number of trades a month that the account's plan carries without commission. The table lists every trade with its date, sleeve, side and the rule that called for it, whether I placed it inside rule 7's window of 15:45 to 17:00 Amsterdam time, and whether I recorded the bid and ask when I placed it.

The rules name no day for the first purchases, with which I invested the starting amount on 8 October 2026. Apart from them, the rules call for trades on the cycle day only, at most two, so any other trade, or a trade outside the window, departs from the rules. The note names each departure, and the departures register in the Method view's Log, ⟦departures⟧, keeps it with its consequence.

### ⟦#lookthrough⟧ Look-through

The Look-through part shows what the portfolio owns through its two ETFs, in three sections: the equity sleeve, the bond sleeve and the whole portfolio. The risk of the whole portfolio, estimated at the look-through weights, opens the Risk view. The program weights each holding by its weight in its ETF and by the ETF's weight in the portfolio, so the shares add up across the two sleeves. The "as of" line of each exhibit gives two dates, that of the issuer's holdings file and that of the sleeve weights.

### ⟦#lookthrough-equity⟧ Equity sleeve

The first section covers the equity sleeve, the iShares MSCI ACWI UCITS ETF, and its heading gives the sleeve's share of the portfolio on the record's date. iShares publishes the fund's holdings every day, so the holdings and the weights share a date. Every figure in this section gives shares of the whole portfolio, and its table adds the shares of the sleeve.

### ⟦c11a⟧ Equity by region

⟦c11a⟧ groups the equity holdings into MSCI's regions under its market classification: North America, Europe and the Middle East, the Pacific and emerging markets, with the fund's cash and derivatives on their own. Each bar is a region's share of the portfolio. The four regions are also the equity components of the risk estimates in ⟦c30⟧ to ⟦c32⟧.

### ⟦c11b⟧ Equity by country: the largest

⟦c11b⟧ gives the countries with the largest shares of the portfolio, by the location of each company as iShares reports it. Where the fund holds another iShares ETF that itself holds one market, that holding counts under its market, and the note names those markets.

### ⟦c12⟧ Equity by sector

⟦c12⟧ groups the equity holdings by sector under GICS, the industry classification that MSCI and S&P publish, as iShares reports it. The single-market ETFs that the fund holds have no single sector, so they form a bar of their own.

### ⟦c14⟧ The ten largest companies

⟦c14⟧ lists the ten companies with the largest shares of the portfolio, with the share classes of one company summed, so that a company with two listed classes of shares counts once. The title gives their combined share of the portfolio, which shows how much of it depends on ten companies.

### ⟦#lookthrough-bonds⟧ Bond sleeve

The second section covers the bond sleeve, the Vanguard EUR Eurozone Government Bond UCITS ETF, and its heading gives the sleeve's share of the portfolio. Vanguard publishes the fund's holdings and its factsheet once a month, so these exhibits are as of the last month end the issuer has published, while the sleeve weight is the record's.

### ⟦c15⟧ Bonds by issuing country

⟦c15⟧ groups the bonds by the government that issued them. Each bar is a country's share of the portfolio, and the table adds its share of the sleeve. The bars follow the size of each government's bond market in the fund's index, so they show which governments the portfolio lends to and in what proportion.

### ⟦c16⟧ Bonds by maturity, and duration

⟦c16⟧ groups the bonds by years to maturity, the time until each bond repays, measured from the date of the holdings file. Each bar is a group's share of the bond sleeve, and the grey bar is the cash the fund holds. A longer bond moves more when interest rates change, which the two tiles under the figure measure.

**Duration of the bond sleeve.** The duration is a bond's average time to its payments, weighted by their value, in years. It is also, approximately, the percentage fall in the bond's price when its yield rises by one percentage point. This tile gives the bond sleeve's average duration from Vanguard's factsheet, so a duration of 7 years means that a rise of one percentage point in yields would lower the sleeve's value by about 7 per cent.

**Duration contribution to the portfolio.** The sleeve weight times its duration: the same sensitivity to yields, measured for the whole portfolio.

### ⟦c17⟧ Credit quality of the bond sleeve

⟦c17⟧ gives the credit ratings of the bond sleeve as Vanguard's factsheet reports them, with each issue rated by the median of its Moody's, Fitch and S&P ratings. A rating grades the issuer's ability to repay, from AAA, the highest, down to BBB, the lowest grade still counted as investment grade. Each bar is a rating's share of the bond sleeve. The fund's index holds investment-grade bonds only, so no bar falls below BBB.

### ⟦#lookthrough-portfolio⟧ Whole portfolio

The third section puts both sleeves and cash together, for the one exposure that both sleeves carry: currency.

### ⟦c13⟧ Currency exposure, by sleeve

⟦c13⟧ gives the portfolio's exposure to each currency, each bar split by where the exposure comes from: navy from the equity sleeve, slate grey from the bond sleeve and a lighter grey from cash. Each holding counts in the currency of its market, as the issuers report it, so a US company's shares are an exposure to the US dollar whichever currency I bought them in. I buy the equity ETF in euro on Xetra, which therefore does not change the exposure. The figure names currencies until the rest is below 10 per cent of the portfolio, and groups the rest as Other. The share outside the euro is the part of the portfolio whose value in euro moves with exchange rates.

### ⟦#factors⟧ Factor exposures

The Factor exposures part describes the equity ETF by its factors. A factor is one of the return series in Kenneth French's data library for developed markets: the market's return minus the risk-free rate, the one-month US Treasury bill return in French's files, and the returns of long-short portfolios for size, value, profitability, investment and momentum. A long-short portfolio holds one group of stocks and sells another short, so its return is the difference between the two groups: small companies against large ones for size, companies whose shares are cheap relative to their accounting value against expensive ones for value, profitable against unprofitable ones for profitability, companies that invest little against those that invest heavily for investment, and recent winners against recent losers for momentum.

A loading is the coefficient of the ETF's return minus the risk-free rate on a factor's return, which says how far the ETF moves when the factor moves by one. A fund that holds the market at market weights should load close to 1 on the market and close to 0 on the other five factors.

### ⟦c18⟧ Factor loadings of the equity ETF

⟦c18⟧ gives the ETF's loading on each factor, estimated on weekly returns over the last three years. A standard error is the estimated standard deviation of an estimate, and each loading carries a horizontal line of two standard errors on either side, so a loading whose line crosses zero is not statistically significant at about the 5 per cent level, each on its own. Weeks run from Wednesday to Wednesday, to avoid effects at the start and the end of a week. The regression uses the ETF's net asset value in US dollars and French's factors, also in US dollars, so no exchange rate enters it, and its standard errors are Newey-West, which allow for returns that are correlated from one week to the next.

The table adds a daily estimate as a check, with each factor's return of the same day and of the day before (Dimson's correction), since the fund's valuation point and French's daily returns may not be timed alike. The program does not regress the bond sleeve on equity factors. A market loading close to 1 and loadings close to zero on the rest describe a fund that holds the market at its weights, which is what I hold the equity sleeve for.

### ⟦c19⟧ Rolling loadings

⟦c19⟧ repeats the estimate over rolling windows of 36 months of weekly returns, stepped at each month end, in one panel per factor, so that a reader can see whether the loadings have stayed stable. The five panels after the market share one scale, so their lines can be compared directly, and each has a line at zero. Small movements are expected, since 36 months of returns estimate a loading with error. A lasting move away from zero would indicate that the index itself had shifted towards a factor.

### ⟦c20⟧ Where the difference to the index blend came from

⟦c20⟧ will split the portfolio's monthly return against the index blend into its factor exposures times the factors' returns, and a residual. It starts at the October 2027 month end, when twelve months of returns exist, and until then it holds a line saying so.

### ⟦attribution⟧ The difference to the index blend in three parts

⟦attribution⟧ will split the difference between the portfolio and the index blend into three parts that sum to it, over the period of ⟦c20⟧: the portfolio against reference portfolio A, which is the implementation cost with the opposite sign, reference portfolio A against reference portfolio B, which is the drift effect with the opposite sign, and the tracking difference of the two ETFs. It starts at the October 2027 month end as well.

## ⟦view:risk⟧ Risk

The Risk view shows how far the portfolio could fall. Its first part, Risk of the whole portfolio, estimates the risk at today's weights on index returns, and its second, Simulations, applies the rules to the allocation test's history and to paths resampled from it. None of its figures is the portfolio's record.

### ⟦#lookthrough-risk-section⟧ Risk of the whole portfolio

This part estimates the risk of the whole portfolio at its look-through weights. The record is too short to measure risk, so the estimates use index returns over the last 120 months. These index returns price the components, the parts into which the look-through divides the portfolio: MSCI's regional indices in euro for the four equity regions, and three maturity groups of the bond sleeve, each priced as a zero-coupon euro area government bond from the European Central Bank's yield curve. Cash is a component with no return. None of the estimates is part of the record, and none is a limit, since the mandate binds on the worst fall over years.

### The risk tiles

Eight tiles give the risk estimates, each with its basis in the line under it.

**Estimated volatility.** The standard deviation of the portfolio's return over a year, estimated from the components' monthly returns over the last 120 months, at the latest look-through weights. The note under the tiles gives the duration the three maturity groups imply beside the fund's reported duration, and the same estimate with the groups scaled to the fund's duration, which the record keeps beside the first from the November 2026 month end.

**Estimated tracking error.** The active return is the portfolio's return less the benchmark's, and a component's active weight is its weight in the portfolio less its weight in the benchmark. The estimated tracking error against the benchmark is the standard deviation of the active return over a year that the components' covariance implies for today's active weights. The benchmark holds the target weights of rule 1. The figure covers the split between equity and bonds and the portfolio's cash. Inside each sleeve the program takes the benchmark's shares of the components as the fund's, so the figure leaves out the two funds' own tracking of their indices, and it leaves out all costs. The line under it gives the value at risk of the active return, the loss against the benchmark over one month at 95 per cent, from the normal distribution and from the 120 months. The note gives the figure at either end of the band, fully invested, and the day since the first purchase whose weights give the highest figure at today's covariance. It is no limit, and under rule 8 never a reason for a trade. The realised tracking error against the benchmark, from monthly differences, appears in the first pane of the comparisons from the sixth month end, and the two figures stand side by side without either testing the other.

**Estimated worst fall over ten years.** The median worst fall over ten years in the bootstrap of the allocation test (⟦c25⟧), at the split nearest the equity weight on the record's date. The line under it adds the 95th percentile, the fall exceeded in one path in twenty.

**The forecast's calibration.** The standard deviation, over the months that have a forecast, of each month's return divided by the volatility estimated for it at the end of the month before. A value of 1 means that the estimates matched the returns, and a value above 1 that they were too low. It needs twelve months of returns, so it starts at the October 2027 month end. The program keeps every estimate as first written, in `outputs/ex_ante_risk.csv`, so no estimate changes after the event.

**Value at risk, historical.** The loss over one month that the portfolio, at its weights on the record's date, reached or exceeded in six months of the 120-month window: the sixth worst of the 120 months.

**Expected shortfall, historical.** The mean of those six losses, which says how large a loss is once the value at risk is reached.

**Value at risk, normal.** The same loss read from the normal distribution with the estimated volatility and a mean of zero: 1.645 times the monthly volatility.

**Expected shortfall, normal.** The normal distribution's mean loss beyond that value at risk.

The historical figures depend on which crises the 120-month window holds, and the note under the tiles names them. ⟦stress⟧ adds the older crises. The program keeps each month end's value at risk as first written, so that it can count the months in which the loss passed it against the one in twenty expected. Twelve months give that count almost no power, and it starts to say something at about sixty.

### ⟦c30⟧ Correlation of the components' monthly returns

⟦c30⟧ gives the correlation of the monthly returns of each pair of components over the 120-month window. Each cell of the grid prints the correlation of its row and its column, coloured from blue for negative through white to red for positive. The table gives each component's weight, its volatility a year and the series that prices it. MSCI publishes an index of Europe and the Middle East, but its month-end levels in MSCI's public tool begin in May 2010, after the start of the earlier window and of the episode of 2007 to 2009, so MSCI Europe prices that region, and the note says so.

The grid shows where diversification comes from. The equity regions tend to move together, and the correlation between equity and bonds determines how much the bond sleeve offsets a fall in equity.

### ⟦c31⟧ Each component's share of the estimated variance

⟦c31⟧ sets each component's share of the portfolio's estimated risk beside its weight. The variance is the volatility squared, and a component's risk contribution is its weight times the covariance of its return with the portfolio's return (how far the two move together, in the units of variance), divided by the portfolio's variance, so the contributions sum to 100 per cent. The pale bars are the weights and the navy bars the risk contributions. Equity is far more volatile than government bonds, so its share of the risk is larger than its share of the weight, and the note gives the two shares for the equity regions and for the maturity groups.

### ⟦c32⟧ The efficient frontier of the components, and the portfolio's point

⟦c32⟧ places the portfolio among the portfolios that could be built from the components. The efficient frontier is the set of long-only, fully invested portfolios of the components with the lowest estimated volatility for each estimated return. The horizontal axis is the estimated volatility and the vertical axis the estimated return, both in per cent a year. The dark grey curve is the frontier of the 120-month window and the light grey curve that of the 120 months before it. The open circle is the minimum-variance portfolio, the portfolio on the frontier with the lowest estimated volatility, and the navy dot is the portfolio at its look-through weights.

The portfolio's point lies away from the curve because its two ETFs are cap-weighted, that is, they hold each security in proportion to its market value, and no optimiser chose the weights. The distance from the curve is how far the cap weights sat from the frontier estimated on that window. It is no cost that the portfolio paid, since the frontier rests on the window's own estimated mean returns, the least reliable input, and the two curves show how far it moves from one window to the next. The Method view's section on [what the portfolio does not do](#method-not-done) explains why the rules do not follow the curve.

### ⟦stress⟧ Today's portfolio in five historical episodes

⟦stress⟧ estimates what the portfolio, at its weights on the record's date, would have lost in five historical crises: 2000 to 2003, 2007 to 2009, the euro crisis of 2011, February to March 2020, and 2022. Each episode holds today's look-through weights from the end of its first month to the end of its last, without rebalancing, so the two sleeves' contributions add up to the total. The table gives each sleeve's part in per cent of the portfolio, the episode's month ends and the series used. The components' series start in 2001 and 2004, so the fall of 2000 to 2003 uses the allocation test's two series at the sleeve weights. These are estimates on index returns at today's weights and form no part of the record, and month-end values miss falls that reverse within a month.

### ⟦#simulations⟧ Simulations

The Simulations part applies the rules to the allocation test's returns and to paths resampled from them, to show how the rules behave over a longer history than the record. Every chart in it is a simulation on index returns, gross of costs, and none is the portfolio's record.

### ⟦#simulations-mechanics⟧ Mechanics simulation

The first section shows how often the rules act. It runs them on the allocation test's returns with a starting amount of 100 and a top-up of 5 a month, with the cycle at each month end in place of the 5th.

### ⟦c26⟧ Simulation: the equity weight in its band under the rules

⟦c26⟧ follows the equity weight at each month end from February 1999 to December 2025, before the top-up, with the band and the target. The simulation spends each top-up on the sleeve furthest below its target weight, and brings the portfolio back to 70/30 when the weight leaves the band. The red diamonds mark the months with a band trade. The table counts the cycle days with one and with two trades and the band trades, and gives the most trades on one cycle day against the allowance of five. Every purchase counts as a trade, whatever its size.

### ⟦#simulations-history⟧ Historical simulation

The second section runs the whole history as one path, from February 1999 to December 2025.

### ⟦c27a⟧ Simulation: growth of 100 under the rules

⟦c27a⟧ compares the growth of 100 under the rules, the navy line, with the same portfolio taken back to 70/30 on every cycle day, the grey line, with contributions removed. The gap between them is the drift effect over 27 years of history. The simulation is in-sample, that is, computed on the data on which I set the split, and its index series run back before the two ETFs existed. The table gives the year ends, and the months are in the source file.

### ⟦c27b⟧ Simulation: fall from the previous peak under the rules

⟦c27b⟧ shows the same two simulations as falls below the previous peak, month by month, with the risk limit, tested as 35 per cent, and the outer bound of 40 per cent.

### ⟦#simulations-paths⟧ Resampled paths

The third section carries the bootstrap's paths forward from the first purchase.

### ⟦c28⟧ Resampled paths of the portfolio's value over ten years

⟦c28⟧ shows the values the portfolio could reach over ten years from the first purchase if the future repeated the test's history, reshuffled in twelve-month blocks. Values are in units of the starting amount, with the top-up of 5 a month and the rules applied at each month end. The pale area holds the middle 90 per cent of the 10,000 paths, from the 5th to the 95th percentile, the darker area the middle half, and the grey line is the median. The dashed line is the money paid in, and the navy line, from the first month end, is the record itself.

The percentiles say what the test's sample implies and assume nothing beyond it. The record's place among the paths says where markets have taken it and is no evidence about the rules, which a record of this length cannot give. A record below the 5th percentile is a question for the review of the rules in October 2027.

## ⟦view:method⟧ Method

The Method view explains how I set up the portfolio: how I set the split and chose the two ETFs, and what the portfolio does not do, with the data sources, the controls and the rules. It then holds the terms the dashboard uses and the Log, the written record of each quarter and month. Its exhibits use history, and each says which history.

### ⟦c21⟧ The allocation test: growth per year against the worst fall of each split, on the deciding series and the US series

⟦c21⟧ shows how I set the split. The allocation test, in `mandate/allocation_check.py`, runs every split from 40/60 to 100/0, in steps of five points, through monthly euro returns from February 1999 to December 2025. The equity series is Kenneth French's market returns for five regions, North America, Europe, Japan, Asia Pacific ex Japan and emerging markets, at the equity ETF's weights by region in the holdings file of 13 November 2026, the same weights in every month, converted to euro. It shows what French's regional markets, at the weights by region the fund had on that date, would have lost, and not what the index lost with the weights it had then. The bond series is a seven-year euro area government bond priced from the European Central Bank's yields. The test rebalances each split by its band, and measures the growth per year and the worst fall of each.

Each grey dot is a split, placed by its worst fall on the horizontal axis and its growth per year on the vertical axis, and the curve joins the splits from 40/60 to 100/0. The navy dot is the split I hold, the target weights in force, and the red lines are the risk limit of 35 per cent and the outer bound of 40 per cent. The mandate's rule is the largest equity target weight whose worst fall stayed within 35 per cent, and on this history, at the weights by region of 13 November 2026, that is 70/30, with a worst fall of 34.55 per cent from August 2000 to March 2003. On MSCI's regional net returns at the same weights 70/30 fell 35.75 to 35.88 per cent, and on MSCI ACWI, the index the fund tracks, with the weights it had in each month, 36.39 to 36.53 per cent, so on those series the test gives 65/35, and across the two sources it does not decide between 70/30 and 65/35. French's series is the test's deciding series, and the two MSCI series choose nothing. The note under the figure gives the comparison and why the sources differ. From the cycle day of 5 January 2027, rule 11 runs the test again at each month end and moves the target weights when the test gives the same split, other than the target, at two month ends in a row, and the note gives the record's latest month end. With two assets every split lies on this one curve, so the limit picks the point and no estimate of future returns enters. The test is in-sample, that is, computed on the data on which I made the choice: I set the split on the returns the chart shows.

The teal curve repeats the test with the US stock market in euro in place of the deciding series' equity returns, with the same bonds, band, splits and months, and marks its point at the split I hold as well. On this history the US series grew more per year at every split, and fell further at every split from 60/40 to 100/0. Rule 1 sets the split on the deciding series alone.

### ⟦c25⟧ Simulated worst fall of each split over resampled ten-year paths

⟦c25⟧ shows how often each split could fall more than the limit over ten years if the test's history were reshuffled. The bootstrap, a resampling of the allocation test's returns, builds 10,000 paths of ten years, each joining blocks of twelve consecutive months that start at random months, and applies the band at each month end. A block keeps its twelve months in their order, so a fall and the correlation of the two sleeves within a year stay as they happened.

For each split, a line runs from the median worst fall over the paths, a filled dot, to the 95th percentile, an open circle, which is the fall exceeded in one path in twenty. The black diamond is the allocation test's single historical path, 70/30 is in navy, and the red lines are 35 and 40 per cent. The note gives how often 70/30 and 60/40 fall more than 35 per cent, and the table adds paths of five years and blocks of 6, 24 and 36 months. The paths reuse the same returns, so they say nothing about years unlike those, and I set the split on this sample. The results are an input to the review of the rules in October 2027 and change no rule.

### ⟦c29⟧ Rolling 36-month correlation of the two sleeves' monthly returns

⟦c29⟧ follows the correlation between the returns of equity and of bonds over rolling windows of 36 months. The grey line uses the allocation test's index series from 1999, and the navy line the two ETFs' net asset values from March 2019, the first full month of the bond ETF's share class. A negative correlation means that bonds tended to rise when equity fell, which keeps the worst fall of a portfolio of both sleeves below that of equity alone. The years in which the line turned positive are the ones in which bonds did not offset the falls of equity. The test's worst fall and the bootstrap's percentiles rest on this correlation, which the block resampling keeps within each block.

### ⟦#method-not-done⟧ What the portfolio does not do, and why

The section answers four questions readers ask about a portfolio like this one: why it has no optimiser, what its benchmark is and why it does not hold the S&P 500 alone, why it takes no views, and why it follows no signal. It changes no rule. Each answer is a paragraph with a run-in label, the program computes the values in the text from the repository's files, and two figures sit inside the section.

**No optimiser.** An optimiser chooses weights from estimates of each asset's expected return and risk. The section gives the standard error of the equity series' mean yearly return, the uncertainty of the input an optimiser would need. It then sets the gap in growth per year between the 100/0 and the 40/60 split beside its standard error and 95 per cent interval, from a circular block bootstrap of the two splits' paired months: the interval includes zero, so 27 years do not fix the sign of the gap. It cites the study of DeMiguel, Garlappi and Uppal (2009) on how much history an optimiser needs, and a replication of it.

**The benchmark, and why not the S&P 500.** A benchmark is the portfolio a client would hold without a manager, against which the manager's contribution is measured. This portfolio's benchmark is the blend of its two funds' own indices at the target weights, rebalanced at each month end to the target weights in force on that day, the policy its rules implement. The rules take no position against it, so the difference to it is the cost of implementing that policy, and the two reference portfolios split that difference into its parts. No single market index is the benchmark. The S&P 500 holds US companies only, which the global fund already holds at about ⟦value:us_share⟧ per cent of its weight, so holding the index alone puts the whole portfolio into one country and one currency.

**No views and no signal.** A view is a statement that an asset's expected return differs from what its price implies, and a signal is a view produced by a rule and tested on history. The rules take neither, and a signal could enter only through the yearly review of the rules, with its test fixed in advance.

The section's notes, numbered from 1, give the full reference for each source with a link.

### ⟦c33⟧ The allocation test on the US stock market

⟦c33⟧ repeats the allocation test with the US stock market in euro in place of the deciding series' equity returns, with the same bonds, the same band, the same splits and the same months. For each split, the upper bar is the deciding series, as in ⟦c21⟧, with the split held in navy and the other splits in grey, and the lower bar, in teal, is the US series. The red lines are 35 and 40 per cent, and the table gives both series' worst falls, their growth per year and whether each split stayed within 35 per cent.

Rule 1 sets the split on the deciding series alone, so this figure chooses nothing. It shows how a single-country equity sleeve would have fared under the same limit, and the section's second paragraph gives the largest US split within 35 per cent and the US worst fall at 70/30.

### ⟦c34⟧ Growth of 100: reference portfolio A and the S&P 500 alternative

⟦c34⟧ shows the S&P 500 alternative beside reference portfolio A, each as a growth of 100 since the first purchase. The S&P 500 alternative is the same contributions on the same days in one S&P 500 ETF at its net asset value in euro, in fractional units and without costs, starting as reference portfolio A starts. Its fund is the S&P 500 ETF that the rules' own selection criteria pick, named in the caption and ranked in `method/selection_sp500.csv`. The dark grey line is reference portfolio A, the teal line is the alternative, and the table gives the gap between them in points of the growth of 100, with its sign.

Both lines are rule sets without costs, so the comparison is like for like, and the portfolio's own line is left off because reference portfolio A stands for it. The difference between the portfolio and reference portfolio A is the implementation cost, shown under Costs in the Performance view. A record of months is far too short for the gap to say anything about either rule set, which is the same limit that applies to every return on the dashboard.

### ⟦history⟧ History, 1999 to 2025

The pane "History, 1999 to 2025" runs the split effect and the dollar effect of the Comparisons part on history. It is history and in-sample: the allocation test's own monthly euro series from February 1999 to December 2025, with no contributions and no costs, each split rebalanced by its band at month ends. 70/30 stands against three comparators: 100/0 and 60/40 on the deciding series, and the US stock market at 70/30, the test's US run, with the same bonds and the same band and the US stock market in place of the deciding series' equity returns, so that the comparison keeps the choice of region apart from the choice of split.

⟦history⟧ gives one block of rows per comparator: first the whole test and the two periods already used in the Method view, 2000 to 2009 and 2010 to 2024, then each calendar year. The split effect and the dollar effect are defined as on the record, from the equity weights at the previous month end. For the US stock market at 70/30 a third effect, the US stock market effect, is its equity weight times the US market's return in dollars less the deciding series'. Calendar years are in points, and the longer spans in points a year: the difference of the two growth rates per year, with each effect divided by the span's years. Over a decade, effects summed month by month leave a large remainder when they are set against cumulative returns, and the figures per year keep that remainder, compounding, small. Each row carries the comparator's volatility and worst fall within the span and the range chance alone produces, from each comparator's tracking error, from monthly differences over the whole test.

### ⟦history-windows⟧ The difference per year over rolling ten-year windows

⟦history-windows⟧ shows, for each comparator, its growth per year minus 70/30's over each window of ten calendar years, from 2000 to 2009 to 2016 to 2025, plotted at the window's last year. The 17 windows overlap, so the chart smooths the same 26 full years and adds no evidence. Its table gives each window's effects per year, the comparator's volatility and worst fall, and the range.

### ⟦c22⟧ The ETF selection: tracking difference by fund and year

⟦c22⟧ shows how I chose the two ETFs. For each sleeve I ranked the funds that meet the criteria of the rules, such as the index tracked, the costs and the fund size, in the order that the rules give as fixed before the funds were compared. Equity ETFs rank first by Irish domicile, which lowers the tax the fund pays on US dividends, then by the highest average tracking difference over 2023 to 2025, then by the lowest TER. Bond ETFs rank by the highest average tracking difference, then by the lowest TER. The tracking difference is a fund's calendar-year return minus its index's return, from the issuers' factsheets, so a negative figure closer to zero means a fund that fell short of its index by less, and a positive figure a fund that returned more than its index.

The 15 per cent is the treaty between the United States and Ireland of 1997: Article 10(2)(b) limits the tax on dividends to "15 percent of the gross amount of the dividends", and Article 4(1)(d) counts an Irish collective investment undertaking as a resident of Ireland. The treaty between the United States and Luxembourg of 1996 sets the same 15 per cent, but its Article 24 denies its benefits to Luxembourg companies with tax privileges like those of the holding companies of 1929, and its notes name the investment companies of the Luxembourg law of 30 March 1988 among them (US Senate, Executive Report 105-8, 1997). A Luxembourg fund that is such an investment company therefore pays the 30 per cent the United States charges on dividends without a treaty, so the Luxembourg rate turns on the fund's legal form. The law of 1988 has since been replaced, and I found no official source that applies the treaty's notes to the laws that replaced it.

Each row is a fund, numbered in rank order, and each mark is one calendar year: a circle for 2023, a square for 2024 and a diamond for 2025. The short vertical bar is the three-year average. The held funds are in navy and the others in grey, and hollow marks are funds the account does not offer. The held fund of each sleeve is the first in rank order that the account offers, and the table gives every value, the factsheet dates and which funds are offered and held.

### ⟦sources⟧ Data sources

⟦sources⟧ lists every source the program reads, with the last date each one covers and the day the program downloaded it: the issuers' net asset values, holdings, factsheets and key information documents, the European Central Bank's exchange rate and yield curve, MSCI's index levels and Kenneth French's factors. The program downloads every source when it builds the dashboard and caches it locally. I redistribute no source and publish only the figures computed from them.

### ⟦controls⟧ Controls

⟦controls⟧ lists the checks on the record, each with how often it runs and where its evidence is: the ledger against the broker's statements each month, the ledger against rules 7 and 10 at each build, the cycle report written before the trades, the departures register, the test that no private value appears in a public file, the fingerprint of the private values, the checks on the public text, and the rebuild of the page from the committed tables.

### ⟦#method-rules⟧ The rules

The rules card shows `rules/RULES.md`: the ten rules as I fixed them before the first trade and tagged them `rules-v1.0`, rule 11, which I added by an amendment and tagged `rules-v1.1` and which is in force from the cycle day of 5 January 2027, and the table of amendments. Rule 1 sets the target weights of 70 and 30 per cent and rule 2 the starting amount and the top-up. Rule 3 sets the cycle day, rule 4 how the top-up rebalances and rule 5 the band. Rule 6 sets the allowance of five trades a month and rule 7 the window for trades and what the ledger records for each. Rule 8 forbids any trade outside the rules, so news adds no purchase and a fall in prices does not pause the cycle. Rule 9 sets how a rule changes, by a dated amendment that applies from the first cycle day at least 30 days after its commit, with the first review in October 2027, and rule 10 how I record a sale. Rule 11 moves the target weights to the largest split within 35 per cent when the allocation test, run again at each month end on the equity ETF's weights by region, gives the same split, other than the target, at two month ends in a row. No trade follows from the change itself, and the top-ups move the weights towards the new target. The card also explains how I chose the two ETFs and how a fingerprint fixes the private euro amounts without publishing them.

### ⟦#method-projects⟧ Other projects

The card after the rules links to my other investment research projects, each with its page and its code, and its dashboard or note where it has one.

### ⟦#glossary⟧ Terms

The Terms part lists every term the dashboard uses in a sense of its own, with its definition. The same list closes this guide.

### ⟦#log⟧ Log

The Log keeps the written record of each quarter and month in six sections, newest first: the dated notes, the quarterly reports, the monthly notes, the cycle reports, the departures register and the monthly table.

### ⟦#log-dated⟧ Dated notes

A dated note fixes a step the rules do not provide for, such as a change of account, and I write and commit it before the step is taken. It gives the day of each trade it calls for, and each of those trades is a departure in the departures register.

### ⟦#log-quarterly⟧ Quarterly reports

One report covers each quarter. Each report is a page, with a PDF printed from it, which the program builds once from the tables of the commit it names and never rebuilds, so it stays as issued while the dashboard moves on. The first report covers 8 October to 31 December 2026, and I publish it after the cycle day of 5 January 2027.

### ⟦#log-notes⟧ Monthly notes

After each cycle day I write a note of 120 to 200 words that says what happened and why. Its first line gives the cycle day, and a line of figures written by the program gives the day I recorded the top-up, the equity weight before and after the cycle day, whether the band was triggered, the trades I placed against those proposed, the implementation cost of the month before and any departure from the rules.

### ⟦#log-cycles⟧ Cycle reports

On each cycle day, before any trade, the program writes the cycle report: each rule that bears on the proposed trades, its figure and a pass or a fail, and the trades proposed. After the trades, one line compares what I placed with what the program proposed, and under each report the dashboard lists that day's trades as the record holds them.

### ⟦departures⟧ ⟦#log-departures⟧ Departures register

⟦departures⟧ lists every departure from the rules since the first purchase, that is, every trade placed, or left unplaced, other than as the rules require. Each row gives the date, the rule, what happened and its consequence. A departure stays in the record as it happened, and I never correct it after the event.

### ⟦c24⟧ ⟦#log-table⟧ The monthly table

⟦c24⟧ holds every figure behind the key figures and charts, by month, in three blocks. The first block gives returns and risk: the month's return, the time-weighted return since the first purchase, the money-weighted return, cumulative and per year, the drawdown, the worst fall to date and, from the twelfth month, the volatility of the last twelve monthly returns. The second gives the weights at the month end, the drift, the trades, the money paid in and the value in units, and the market effect and the contribution. The third gives the costs in basis points: commissions, half-spread, the price paid against net asset value, and the implementation cost of the month and cumulative. Every key figure is a cell of these tables or of `outputs/portfolio_daily.csv`, except that the trades figure also counts trades I placed after the last net asset values.

## Index

Subjects from A to Z, each with the entries that cover it. Terms defined in a sense of the dashboard's own are also in the Terms that close the guide.

- **Allocation test**: ⟦c21⟧, ⟦c33⟧, ⟦c25⟧, [Simulations](#simulations)
- **Band**: [Before you start](#before-you-start), ⟦c2⟧, ⟦c5⟧, ⟦c26⟧
- **Benchmark, the index blend**: ⟦c3⟧, ⟦comparisons-same-rules⟧, [What the portfolio does not do, and why](#method-not-done), ⟦attribution⟧
- **Bond sleeve**: [Bond sleeve](#lookthrough-bonds), ⟦c15⟧, ⟦c16⟧, ⟦c17⟧
- **Bootstrap**: ⟦c25⟧, ⟦c28⟧
- **Cash**: ⟦c2⟧, ⟦c13⟧
- **Comparators**: [Comparisons](#comparisons), ⟦comparisons⟧, ⟦comparisons-ladder⟧, ⟦comparisons-effects⟧
- **Contributions and top-ups**: [Before you start](#before-you-start), [Contributions](#contributions), ⟦c9⟧, ⟦c10⟧
- **Controls**: ⟦controls⟧
- **Correlation**: ⟦c30⟧, ⟦c29⟧, ⟦comparisons⟧
- **Costs**: [Costs](#costs), ⟦c7⟧, ⟦c8⟧, ⟦ownership⟧, ⟦comparisons-managed⟧
- **Credit ratings**: ⟦c17⟧
- **Currency**: ⟦c13⟧
- **Cycle day**: [Before you start](#before-you-start), [Cycle reports](#log-cycles), ⟦c5⟧
- **Departures**: ⟦departures⟧, ⟦c6⟧
- **Drawdown and worst fall**: [The key figures](#the-key-figures), ⟦c4⟧, ⟦c27b⟧, ⟦c25⟧
- **Drift effect**: ⟦c3⟧, ⟦c27a⟧, ⟦attribution⟧
- **Duration**: ⟦c16⟧, [The risk tiles](#the-risk-tiles)
- **Efficient frontier**: ⟦c32⟧
- **Equity sleeve**: [Equity sleeve](#lookthrough-equity), ⟦c11a⟧, ⟦c11b⟧, ⟦c12⟧, ⟦c14⟧
- **ETF selection**: ⟦c22⟧, ⟦comparisons-selection⟧
- **Expected shortfall and value at risk**: [The risk tiles](#the-risk-tiles)
- **Factors and loadings**: [Factor exposures](#factors), ⟦c18⟧, ⟦c19⟧, ⟦c20⟧
- **Global market portfolio**: ⟦comparisons-market⟧, ⟦comparisons-market-weights⟧
- **Historical episodes**: ⟦stress⟧
- **History, 1999 to 2025**: ⟦history⟧, ⟦history-windows⟧, [Simulations](#simulations)
- **Implementation cost**: [Before you start](#before-you-start), ⟦c8⟧, ⟦c7⟧, ⟦ownership⟧
- **Look-through**: [Look-through](#lookthrough), [Whole portfolio](#lookthrough-portfolio)
- **Money-weighted and time-weighted return**: [Before you start](#before-you-start), [The key figures](#the-key-figures), ⟦comparisons-effects⟧
- **Monthly notes**: [Monthly notes](#log-notes)
- **Monthly table**: ⟦c24⟧
- **Net asset value**: [Before you start](#before-you-start)
- **Quarterly reports**: [Quarterly reports](#log-quarterly)
- **Range chance alone produces**: [Comparisons](#comparisons), ⟦comparisons⟧, ⟦comparisons-differences⟧
- **Rebalancing**: [Rebalancing](#rebalancing), ⟦c5⟧, ⟦c26⟧
- **Reference portfolios A and B**: [Before you start](#before-you-start), ⟦c3⟧, ⟦comparisons-same-rules⟧
- **Risk contribution**: ⟦c31⟧
- **Rule 11 and the target weights**: [The rules](#method-rules), ⟦c21⟧
- **Rules**: [The rules](#method-rules)
- **S&P 500 alternative**: ⟦c34⟧, ⟦comparisons-one-fund⟧, [What the portfolio does not do, and why](#method-not-done)
- **Savings**: ⟦comparisons-savings⟧
- **Simulations**: [Simulations](#simulations), ⟦c26⟧, ⟦c27a⟧, ⟦c27b⟧, ⟦c28⟧
- **Sources of data**: ⟦sources⟧
- **Splits**: ⟦comparisons-splits⟧, ⟦c21⟧, ⟦c25⟧
- **Tracking difference**: ⟦c22⟧, ⟦attribution⟧
- **Tracking error**: [The risk tiles](#the-risk-tiles), ⟦comparisons-same-rules⟧
- **Trades**: ⟦c5⟧, ⟦c6⟧, [Cycle reports](#log-cycles)
- **Volatility**: [Before you start](#before-you-start), [The risk tiles](#the-risk-tiles), ⟦comparisons-ladder⟧
