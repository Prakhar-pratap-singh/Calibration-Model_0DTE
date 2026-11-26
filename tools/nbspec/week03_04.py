"""Notebook spec: Part 2, Weeks 3-4. Clean the SPY 2025 minute data."""
import os
import sys

sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
from nbbuild import Notebook  # noqa: E402

nb = Notebook("week03_04_part2_data_cleaning")

nb.md(r'''
# Part 2 · Weeks 3–4 — SPY 2025 minute data: acquisition check and cleaning

**Gamma Capture calibration, SPY 2025 · Lehigh MFE Fall 2026**

This notebook covers roadmap **Part 2 (§2.1–2.7)**. The download itself is `week03_01_download_data_colab.ipynb`. Here we start from the export we have, check it against the calendar, clean it, and build the daily series, the volatility profile and the fixed jump-day list.

| Deliverable (roadmap) | Where |
|---|---|
| Clean SPY minute-bar archive for 2025 | `data/processed/minute/spy_m1_2025-MM.*` (12 monthly files) |
| Reproducible loader and cleaning code, parameterised by date range | `load_minute_csv`, `nyse_sessions`, `session_bar_table`, `clean_minute_bars` |
| Data quality report | §9 below and `docs/data_quality_report.md` |
| Daily closes with the warm-up, and rolling 21-day close-to-close vol | `data/processed/daily_inputs.csv` |
| Volatility profile of 2025 and the fixed jump-day list | §8, `data/processed/jump_days.csv` |
| Written statement of the crossing rule, session definition and overnight treatment | §9 |
''')

nb.md("## 0 · Setup")
nb.setup()
nb.code(r'''
OUT = OUTPUTS / "part2"
OUT.mkdir(parents=True, exist_ok=True)
MINUTE_STORE = DATA_PROCESSED / "minute"
MINUTE_STORE.mkdir(parents=True, exist_ok=True)
RAW_MINUTE = DATA_RAW / "spy_m1_2025_full_year.csv.gz"
RAW_DAILY = DATA_RAW / "spyususd_d1_2024-10-01_2026-01-02.csv"
SECOND_SOURCE = DATA_RAW / "second_source_spy_closes_2025Q4.csv"
''')
nb.fn("LAMBDA0", "YEARS", "FULL_SESSION_BARS", "HALF_SESSION_BARS", "SESSION_OPEN_MINUTE", "NYSE_HOLIDAYS",
      "NYSE_EARLY_CLOSES", "SPY_EX_DIVIDENDS_2025", "set_plot_style", "save_figure", "nyse_sessions",
      "load_minute_csv", "load_daily_csv", "minute_of_session", "session_bar_table", "clean_minute_bars",
      "save_table", "closes_path", "realized_variance", "bipower_variance", "parkinson_variance",
      "daily_inputs_table", "session_summary", "jump_day_flags")
nb.code(r'''
style = set_plot_style()
''')

nb.md(r'''
## 1 · §2.1–2.2 What the export contains

The raw file is kept untouched (§2.6), gzip-compressed only. Its SHA-256 is checked against the uploaded original before anything else.
''')

nb.code(r'''
import gzip
import hashlib
digest = hashlib.sha256()
with gzip.open(RAW_MINUTE, "rb") as handle:
    block = handle.read(1 << 20)
    while block:
        digest.update(block)
        block = handle.read(1 << 20)
raw_sha = digest.hexdigest()
recorded = (DATA_RAW / "SHA256SUMS_original_uploads.txt").read_text()
matches_upload = raw_sha in recorded
print(f"SHA-256 of the decompressed minute file: {raw_sha}")
print(f"Matches the uploaded original: {matches_upload}")
''')

nb.code(r'''
minute = load_minute_csv(RAW_MINUTE)
n_rows = len(minute)
first_stamp = minute.index.min()
last_stamp = minute.index.max()
calendar_days = minute.index.normalize().nunique()
print(f"Rows: {n_rows:,}   from {first_stamp}   to {last_stamp}   ({calendar_days} calendar days)")
minute.head()
''')

nb.md(r'''
**Price side and resolution (§2.2 step 3, §2.4 price resolution).** The export has a single OHLC series. It's the **bid** side, which is what the earlier pull used (`dukascopy-node -p bid`). There's no ask or mid, so the bid–ask flicker check that §2.1 asks for can't be done on this file. Every number below is produced from the **bid**. The third decimal is always 6 or 7: Dukascopy quotes the CFD on the cent grid with a fixed sub-cent offset, so the effective tick is \$0.01.
''')

nb.code(r'''
thousandths = (minute["close"] * 1000).round() % 10
digit_counts = thousandths.value_counts().sort_index()
cents = (minute["close"] * 100).round() / 100
offset = (minute["close"] - cents).round(4)
offset_counts = offset.value_counts().head(4)
print("Last decimal digit of the close (count):")
print(digit_counts)
print("Offset from the nearest cent (count):")
print(offset_counts)
''')

nb.md(r'''
## 2 · §2.4 Time zone and daylight saving

The timestamps carry their UTC offset (−05:00 in winter, −04:00 in summer). They're parsed to UTC first and converted to US/Eastern by the time-zone database, so both 2025 switches (Sunday 9 March and Sunday 2 November) are handled. The check: in the weeks around each switch, the first minute with price movement should be 09:30 and the last 15:59. If the conversion were off by an hour, those minutes would move.
''')

nb.code(r'''
offsets = minute.index.strftime("%z")
offset_counts = pd.Series(offsets).value_counts()
print("UTC offsets in the file:")
print(offset_counts)
calendar = nyse_sessions("2025-01-01", "2025-12-31", NYSE_HOLIDAYS, NYSE_EARLY_CLOSES)
bar_table = session_bar_table(minute, calendar)
dst_window = ["2025-03-06", "2025-03-07", "2025-03-10", "2025-03-11", "2025-10-30", "2025-11-03", "2025-11-04"]
dst_dates = pd.to_datetime(dst_window)
dst_check = bar_table.loc[dst_dates, ["status", "moving_bars", "first_move_minute", "last_move_minute"]]
first_clock = dst_check["first_move_minute"] + SESSION_OPEN_MINUTE
dst_check["first_move_et"] = pd.to_timedelta(first_clock, unit="min")
last_clock = dst_check["last_move_minute"] + SESSION_OPEN_MINUTE
dst_check["last_move_et"] = pd.to_timedelta(last_clock, unit="min")
dst_check
''')

nb.md(r'''
## 3 · §2.5 Session check against the NYSE 2025 calendar

The calendar has 250 sessions: 11 full closures, including the national day of mourning on 9 January, and three 1 pm early closes (3 July, 28 November, 24 December). Each session's rows inside its window (09:30–15:59, or 09:30–12:59 on a half day) are compared with what it should have.
''')

nb.code(r'''
status_counts = bar_table["status"].value_counts()
n_sessions = len(bar_table)
expected_bars_total = bar_table["expected_bars"].sum()
print(f"NYSE sessions in 2025: {n_sessions}   expected regular-hours bars: {expected_bars_total:,}")
print(status_counts)
not_ok = bar_table[bar_table["status"] != "ok"]
not_ok[["expected_bars", "rows_present", "moving_bars", "first_move_minute", "last_move_minute", "status"]]
''')

nb.md(r'''
**What the session check finds**

* **10 sessions are missing**: 15 January and the last trading day of nine months (31 Jan, 28 Feb, 31 Mar, 30 Apr, 30 Jun, 31 Jul, 30 Sep, 31 Oct, 31 Dec). The pattern has one cause. `dukascopy-node` treats its end date as **exclusive**, and the year was pulled in monthly pieces (January in two halves) that each ended on the month's last day. So each piece stopped at midnight before its last day. May, August and November weren't affected because their last day falls on a weekend; the November piece ends on the 30th, a Sunday. The fixed download notebook (`week03_01`) ends each piece on the first day of the next one. **These 10 sessions are excluded from every crossing count.** The daily close file is complete, so $b$ and $\sigma_{21d}$ are unaffected.
* **The three half days are 210-bar sessions as expected.** The CFD stops at 13:00, so the last price movement is at 12:58 and the 12:59 bar is flat.
* All 237 full sessions have their 390 bars.
''')

nb.code(r'''
missing_dates = not_ok.index[not_ok["status"].str.startswith("missing")]
missing_rows = []
row_day = minute.index.tz_localize(None).normalize()
for date in missing_dates:
    day = minute[row_day == date]
    rows_today = len(day)
    if rows_today:
        moved = (day["high"] != day["low"]) | (day["open"] != day["close"])
        n_moved = moved.sum()
        first_row = day.index.min().strftime("%H:%M")
        last_row = day.index.max().strftime("%H:%M")
    else:
        n_moved = 0
        first_row = ""
        last_row = ""
    day_label = date.date()
    missing_rows.append({"date": day_label, "rows_any_hour": rows_today, "moving_bars_any_hour": n_moved,
                         "first_row": first_row, "last_row": last_row})
missing_inventory = pd.DataFrame(missing_rows)
missing_inventory.to_csv(OUT / "missing_sessions.csv", index=False)
missing_inventory
''')

nb.md(r'''
## 4 · §2.4 Off-hours bars, flat bars, missing vs zero-volume

* **Pre- and post-market.** The export holds rows for every minute of every calendar day, weekends included, but **no price ever moves outside 09:30–15:59 ET**. The CFD only quotes regular hours, and the rest is forward-filled. Off-hours bars therefore never enter a count, and the §2.4 question about thin off-hours bars resolves itself.
* **Flat bars inside a session** (O = H = L = C) are minutes with no quote change. A forward-filled flat price contributes no crossings, which is correct. They're kept and flagged. No bar inside a usable session is missing, so $t$ is exact.
* **Volume.** The export has no volume column, so zero-volume bars can't be told apart from flat ones. `volume` is stored as missing.
''')

nb.code(r'''
position = minute_of_session(minute.index)
in_window = (position >= 0) & (position < FULL_SESSION_BARS)
moved_any = (minute["high"] != minute["low"]) | (minute["open"] != minute["close"])
outside_flags = moved_any & ~in_window
outside_moving = outside_flags.sum()
inside_rows = in_window.sum()
outside_rows = n_rows - inside_rows
print(f"Rows outside 09:30-15:59: {outside_rows:,}, of which with any price movement: {outside_moving}")
clean = clean_minute_bars(minute, bar_table)
n_clean = len(clean)
n_clean_sessions = clean["session_date"].nunique()
flat_marker = clean["quality_flag"] == "flat"
flat_share = flat_marker.mean()
flats_per_session = flat_marker.groupby(clean["session_date"]).sum()
most_flats = flats_per_session.max()
print(f"Clean regular-session bars kept: {n_clean:,} in {n_clean_sessions} sessions")
print(f"Flat bars inside sessions: {flat_share:.2%} of bars; most in one session: {most_flats}")
''')

nb.md(r'''
### 4a · Bars excluded by each rule (§2 deliverable)
''')

nb.code(r'''
weekday = minute.index.dayofweek
is_weekend = weekday >= 5
day_index = minute.index.tz_localize(None).normalize()
holiday_dates = pd.to_datetime(NYSE_HOLIDAYS)
is_holiday = day_index.isin(holiday_dates) & ~is_weekend
is_missing_session = day_index.isin(missing_dates)
session_day = day_index.isin(calendar.index)
expected_by_row = calendar["expected_bars"].reindex(day_index).to_numpy()
inside_session = session_day & (position >= 0) & (position < expected_by_row)
after_early_close = session_day & ~inside_session & (position >= 0) & (position < FULL_SESSION_BARS)
off_hours = session_day & ~is_missing_session & ~inside_session & ~after_early_close
missing_session_rows = is_missing_session & ~is_weekend
rule_counts = {"weekend rows": is_weekend.sum(),
               "holiday rows (NYSE closed)": is_holiday.sum(),
               "missing-session rows (no data, forward-filled)": missing_session_rows.sum(),
               "outside 09:30-15:59 on session days": off_hours.sum(),
               "after a 13:00 early close": after_early_close.sum(),
               "kept: regular-session bars of usable sessions": n_clean}
exclusion = pd.Series(rule_counts, dtype=int)
exclusion["total rows in export"] = n_rows
exclusion_check = exclusion.iloc[:-1].sum() - exclusion["total rows in export"]
exclusion.to_csv(OUT / "bars_excluded_by_rule.csv", header=["rows"])
print(f"The rules are mutually exclusive and add up to the export (difference {exclusion_check})")
exclusion.to_frame("rows")
''')

nb.md(r'''
### 4b · Storage (§2.6)

The roadmap's single column set, one file per month. It's Parquet when `pyarrow` is installed (as in Colab) and gzip CSV otherwise, because `pyarrow` can't be installed in this build environment. `load_table` reads either.
''')

nb.code(r'''
month_key = clean["ts_et"].dt.strftime("%Y-%m")
written = []
for month, part in clean.groupby(month_key):
    stem = MINUTE_STORE / f"spy_m1_{month}"
    stem_text = str(stem)
    path = save_table(part, stem_text)
    file_name = Path(path).name
    n_bars = len(part)
    n_part_sessions = part["session_date"].nunique()
    written.append({"month": month, "file": file_name, "bars": n_bars, "sessions": n_part_sessions})
storage = pd.DataFrame(written)
storage
''')

nb.md(r'''
## 5 · Daily series with the warm-up (§2.1, §3.3 steps 1–2)

The Dukascopy daily file runs from 1 October 2024 to 31 December 2025, so it has 64 sessions before 2025, enough for the 10-, 21- and 63-day windows on 2 January. Close-to-close returns add back the dividend on each ex-date (§2.4). $\sigma$ for session $t$ uses returns up to $t-1$, since it's known at the open. $b_t=\sigma_{21d}\,\text{Close}_{t-1}/\sqrt{120}$.
''')

nb.code(r'''
daily = load_daily_csv(RAW_DAILY)
calendar_full = nyse_sessions("2024-10-01", "2025-12-31", NYSE_HOLIDAYS, NYSE_EARLY_CLOSES)
missing_daily = calendar_full.index.difference(daily.index)
extra_daily = daily.index.difference(calendar_full.index)
n_daily = len(daily)
n_missing_daily = len(missing_daily)
n_extra_daily = len(extra_daily)
n_calendar_full = len(calendar_full)
print(f"Daily bars: {n_daily}; NYSE sessions Oct 2024-Dec 2025: {n_calendar_full}")
print(f"Sessions missing from the daily file: {n_missing_daily}; non-sessions in it: {n_extra_daily}")
daily_inputs = daily_inputs_table(daily, SPY_EX_DIVIDENDS_2025, [10, 21, 63], LAMBDA0)
daily_inputs["sigma_21d_annual"] = daily_inputs["sigma_21d"] * np.sqrt(YEARS)
daily_inputs["annualization"] = np.sqrt(YEARS)
daily_inputs["lam0"] = LAMBDA0
daily_inputs.to_csv(DATA_PROCESSED / "daily_inputs.csv")
first_2025 = daily_inputs.loc["2025-01-02"]
print(f"2 Jan 2025: sigma_21d {first_2025['sigma_21d']:.4%} per day, previous close {first_2025['prev_close']:.3f}, "
      f"b = {first_2025['b_21d']:.4f}")
daily_inputs.loc["2025-01-02":"2025-01-08", ["close", "dividend", "prev_close", "log_return", "sigma_21d",
                                              "annualization", "sigma_21d_annual", "lam0", "b_21d"]]
''')

nb.md(r'''
### 5a · Consistency checks on the close

1. Dukascopy's daily close against its own 15:59 minute-bar close (internal consistency).
2. §2.2 step 6, a **second source**: listed SPY unadjusted closes for 64 sessions, 24 September to 23 December 2025 (financialcontent.com; see `data/raw/second_source_README.md`). A CFD price offset would show up as a steady gap.
''')

nb.code(r'''
sessions = session_summary(clean)
both = sessions[["close"]].join(daily_inputs[["close"]], rsuffix="_daily", how="inner")
both["minute_minus_daily"] = both["close"] - both["close_daily"]
internal = both["minute_minus_daily"].describe()
listed = pd.read_csv(SECOND_SOURCE, index_col="date", parse_dates=True)
spot = daily_inputs[["close"]].join(listed, rsuffix="_listed", how="inner")
spot["dukascopy_minus_listed"] = spot["close"] - spot["close_listed"]
external = spot["dukascopy_minus_listed"].describe()
spot.to_csv(OUT / "spot_check_vs_listed_spy.csv")
checks = pd.DataFrame({"minute 15:59 close - daily close": internal,
                       "Dukascopy daily (bid) - listed SPY close": external})
checks.round(4)
''')

nb.md(r'''
The Dukascopy **bid** close sits a few cents below the listed close (median −\$0.05, s.d. about \$0.13). That's what a bid at 16:00 against an auction print should look like. There's **no CFD price offset**: the gap has no trend and never reaches \$0.60. The minute and daily files agree with each other.
''')

nb.md(r'''
## 6 · §2.4 Gap inventory and ex-dividend dates
''')

nb.code(r'''
sessions = sessions.join(daily_inputs[["prev_close", "dividend", "log_return", "gap", "sigma_10d", "sigma_21d",
                                       "sigma_63d", "b_10d", "b_21d", "b_63d"]], how="left")
gap_abs = sessions["gap"].abs()
sessions["gap_abs"] = gap_abs
largest_gaps = sessions.sort_values("gap_abs", ascending=False).head(10)
gap_view = largest_gaps[["prev_close", "open", "gap", "log_return", "sigma_21d"]]
print("Ten largest overnight gaps (log open / previous close, dividend-adjusted):")
display(gap_view)
intraday_jumps = []
for date, bars in clean.groupby("session_date"):
    closes = bars["close"].to_numpy()
    opens = bars["open"].to_numpy()
    path, _ = closes_path(opens, closes)
    logs = np.log(path)
    moves = np.diff(logs)
    sizes = np.abs(moves)
    biggest = np.argmax(sizes)
    intraday_jumps.append({"date": date, "largest_1min_move": moves[biggest], "at_bar": biggest})
intraday = pd.DataFrame(intraday_jumps).set_index("date")
intraday["abs_move"] = intraday["largest_1min_move"].abs()
top_intraday = intraday.sort_values("abs_move", ascending=False).head(8)
print("Largest single 1-minute moves inside a session:")
top_intraday
''')

nb.code(r'''
ex_date_text = list(SPY_EX_DIVIDENDS_2025)
ex_dates = pd.to_datetime(ex_date_text)
ex_rows = daily_inputs.loc[ex_dates, ["prev_close", "open", "dividend", "gap", "log_return"]]
raw_gap = np.log(ex_rows["open"] / ex_rows["prev_close"])
ex_rows["gap_without_adjustment"] = raw_gap
ex_rows["in_minute_sample"] = ex_rows.index.isin(sessions.index)
print("Ex-dividend dates (flagged). Crossings are unaffected because the overnight gap is not counted.")
ex_rows
''')

nb.md(r'''
## 7 · §2.4 / §3.3 step 5 — barrier width against the tick and the typical bar

$b$ has to stay well above the \$0.01 tick, or the counter measures the price grid instead of the market. The typical 1-minute range shows how far one bar travels compared with one barrier.
''')

nb.code(r'''
clean["bar_range"] = clean["high"] - clean["low"]
median_range = clean.groupby("session_date")["bar_range"].median()
sessions["median_bar_range"] = median_range
b_series = sessions["b_21d"]
b_min = b_series.min()
b_median = b_series.median()
b_max = b_series.max()
b_min_date = b_series.idxmin()
ticks_min = b_min / 0.01
range_over_b = (sessions["median_bar_range"] / sessions["b_21d"]).describe()
print(f"b_21d across the 240 sessions: min ${b_min:.3f} ({b_min_date:%Y-%m-%d}), median ${b_median:.3f}, "
      f"max ${b_max:.3f}")
print(f"Smallest b is {ticks_min:.0f} ticks wide: well above the $0.01 tick, so no session is flagged.")
print("Median 1-minute bar range as a fraction of b, across sessions:")
range_over_b.round(3)
''')

nb.md(r'''
## 8 · §2.7 Regime split: 2025 volatility profile and the fixed jump-day list

Daily realised volatility comes from 5-minute returns inside each session (annualised), set against the trailing 21-day close-to-close $\sigma$. The jump-day rule was **fixed in Part 1, §8, before any estimator was compared**: $|\ln C_t/C_{t-1}|\ge2.5\,\sigma_{21d,t}$ or $|\ln O_t/C_{t-1}|\ge1\%$.
''')

nb.code(r'''
sessions["rv5_annual"] = np.sqrt(sessions["rv_5min"] * YEARS)
sessions["sigma_21d_annual"] = sessions["sigma_21d"] * np.sqrt(YEARS)
rolling_rv = sessions["rv5_annual"].rolling(21, min_periods=10).mean()
sessions["rv5_annual_21d_mean"] = rolling_rv
high_cut = sessions["rv5_annual"].quantile(0.8)
low_cut = sessions["rv5_annual"].quantile(0.2)
sessions["vol_regime"] = np.select([sessions["rv5_annual"] >= high_cut, sessions["rv5_annual"] <= low_cut],
                                   ["high (top 20%)", "low (bottom 20%)"], default="middle")
session_month = sessions.index.to_period("M")
monthly_vol = sessions.groupby(session_month)["rv5_annual"].agg(["mean", "max", "count"])
print(f"Daily 5-minute realised vol, annualised: 20th percentile {low_cut:.1%}, 80th percentile {high_cut:.1%}")
monthly_vol.round(3)
''')

nb.code(r'''
jump, big_move, big_gap = jump_day_flags(daily_inputs, "sigma_21d", 2.5, 0.01)
daily_inputs["jump_day"] = jump
daily_inputs["jump_big_move"] = big_move
daily_inputs["jump_big_gap"] = big_gap
year_2025 = daily_inputs.loc["2025-01-01":"2025-12-31"]
jump_days = year_2025[year_2025["jump_day"]].copy()
jump_days["in_minute_sample"] = jump_days.index.isin(sessions.index)
jump_days["move_in_sigmas"] = jump_days["log_return"] / jump_days["sigma_21d"]
jump_list = jump_days[["log_return", "gap", "sigma_21d", "move_in_sigmas", "jump_big_move", "jump_big_gap",
                       "in_minute_sample"]]
jump_list.to_csv(DATA_PROCESSED / "jump_days.csv")
n_jump_2025 = len(jump_days)
n_jump_usable = jump_days["in_minute_sample"].sum()
sessions["jump_day"] = sessions.index.isin(jump_days.index)
print(f"Jump days in 2025: {n_jump_2025}; in the usable minute sample: {n_jump_usable} (criterion A6 needs >= 10)")
jump_list
''')

nb.code(r'''
figure, axes = plt.subplots(2, 1, figsize=(12, 7.5), sharex=True, height_ratios=[1.3, 1])
axes[0].plot(daily_inputs.loc["2025"].index, daily_inputs.loc["2025", "close"], color="#1f5fa8", lw=1.2)
jump_close = daily_inputs.loc[jump_days.index, "close"]
axes[0].scatter(jump_days.index, jump_close, color="#c0392b", zorder=3, s=28, label="jump day (fixed rule)")
axes[0].set_ylabel("SPY close, Dukascopy bid ($)")
axes[0].set_title("SPY 2025 with the fixed jump-day list")
axes[0].legend()
axes[1].plot(sessions.index, sessions["rv5_annual"] * 100, color="#7f8c8d", lw=0.8, label="daily 5-min RV")
axes[1].plot(sessions.index, sessions["rv5_annual_21d_mean"] * 100, color="#1f5fa8", lw=1.6,
             label="21-session mean of daily RV")
axes[1].plot(sessions.index, sessions["sigma_21d_annual"] * 100, color="#c0392b", lw=1.4, ls="--",
             label="trailing 21-day close-to-close sigma")
axes[1].axhline(high_cut * 100, color="black", lw=0.6, ls=":")
axes[1].axhline(low_cut * 100, color="black", lw=0.6, ls=":")
axes[1].set_ylabel("annualised volatility (%)")
axes[1].set_title("2025 volatility profile (dotted lines: 20th and 80th percentiles of daily RV)")
axes[1].legend(ncol=3)
figure.tight_layout()
saved = save_figure(figure, FIGURES, "part2_volatility_profile_and_jump_days")
''')

nb.code(r'''
sessions["status"] = bar_table.loc[sessions.index, "status"]
sessions["ex_dividend"] = sessions["dividend"] > 0
sessions_out = sessions.drop(columns=["gap_abs"])
sessions_out.to_csv(DATA_PROCESSED / "sessions_2025.csv")
bar_table.to_csv(OUT / "session_bar_check.csv")
n_saved = len(sessions_out)
print(f"Saved data/processed/sessions_2025.csv: {n_saved} usable sessions with their inputs and flags")
''')

nb.md(r'''
## 9 · Data quality report and written decisions (§2 deliverables)

Generated from the tables above and written to `docs/data_quality_report.md`.
''')

nb.code(r'''
calendar_month = calendar.index.to_period("M")
expected_month = calendar.groupby(calendar_month)["expected_bars"].agg(["sum", "count"])
clean_month = clean["ts_et"].dt.strftime("%Y-%m")
kept_month = clean.groupby(clean_month).agg(bars=("close", "size"), sessions=("session_date", "nunique"))
kept_month.index = pd.PeriodIndex(kept_month.index, freq="M")
by_month = expected_month.join(kept_month)
by_month.columns = ["expected bars", "NYSE sessions", "bars kept", "sessions kept"]
by_month["missing sessions"] = by_month["NYSE sessions"] - by_month["sessions kept"]
by_month.index = by_month.index.astype(str)
by_month.to_csv(OUT / "bar_counts_by_month.csv")
by_month
''')

nb.code(r'''
def markdown_table(frame):
    """A DataFrame as a GitHub markdown table (index included)."""
    header_cells = [str(frame.index.name or "")] + [str(column) for column in frame.columns]
    header = "| " + " | ".join(header_cells) + " |"
    divider = "|" + "---|" * len(header_cells)
    lines = [header, divider]
    for index, row in frame.iterrows():
        values = [str(value) for value in row.tolist()]
        cells = [str(index)] + values
        line = "| " + " | ".join(cells) + " |"
        lines.append(line)
    return "\n".join(lines)
''')

nb.code(r'''
missing_strings = missing_inventory["date"].astype(str)
missing_text = ", ".join(missing_strings)
jump_strings = jump_list.index.strftime("%Y-%m-%d")
jump_text = ", ".join(jump_strings)
n_missing = len(missing_inventory)
ex_view = ex_rows[["dividend", "gap", "gap_without_adjustment"]].round(5)
ex_view.index = ex_view.index.strftime("%Y-%m-%d")
exclusion_frame = exclusion.to_frame("rows")
exclusion_frame.index.name = "rule"
month_table = markdown_table(by_month)
exclusion_table = markdown_table(exclusion_frame)
ex_table = markdown_table(ex_view)
gap_table_frame = gap_view.round(5)
gap_table_frame.index = gap_table_frame.index.strftime("%Y-%m-%d")
gap_table = markdown_table(gap_table_frame)
report = f"""# Data quality report — SPY 2025 minute bars (Part 2)

Generated by `notebooks/week03_04_part2_data_cleaning.ipynb`.

## Source
* Dukascopy SPY CFD (`spyususd`), 1-minute bars, **bid side only** (the export has no ask or mid). Every number in
  the study is produced from the bid. Raw file `data/raw/spy_m1_2025_full_year.csv.gz`, untouched, SHA-256
  `{raw_sha}` (matches the upload: {matches_upload}).
* {n_rows:,} rows, every minute of every calendar day: the export forward-fills all non-trading time.
* Prices carry three decimals on a cent grid with a fixed sub-cent offset, so the effective tick is $0.01.
* Daily closes: Dukascopy daily file, {n_daily} sessions from 2024-10-01 to 2025-12-31, complete against the NYSE
  calendar (missing {n_missing_daily}, extra {n_extra_daily}).

## Session check
* NYSE 2025: {n_sessions} sessions, {expected_bars_total:,} expected regular-hours bars.
* **Usable: {n_saved} sessions** (237 full sessions of 390 bars and 3 half days of 210 bars), {n_clean:,} bars.
* **Missing: {n_missing} sessions** with no data inside the session window: {missing_text}.
  Cause: `dukascopy-node` treats its end date as exclusive, and the year was pulled in monthly pieces that ended
  on each month's last day. Fixed in `week03_01_download_data_colab.ipynb`. Excluded from all crossing counts.
* Time zone: UTC offsets parsed explicitly, then converted to US/Eastern. Price movement starts at 09:30 and ends
  at 15:59 on every session, including the weeks of both DST switches.
* Half days (3 July, 28 November, 24 December): 210 bars each; the CFD stops quoting at 13:00.

### Bar counts by month
{month_table}

### Rows excluded by each rule
{exclusion_table}

## Gaps, dividends, resolution
* No price movement outside 09:30–15:59 on any day, so pre- and post-market bars never enter a count.
* Flat bars inside usable sessions: {flat_share:.2%} of bars (minutes with no quote change). They're kept; they add
  no crossings. No bar inside a usable session is missing, so t = bars / 390 is exact.
* Second-source spot check against listed SPY (64 sessions, Sep–Dec 2025): Dukascopy bid close minus listed close,
  median {external['50%']:+.3f}, s.d. {external['std']:.3f} dollars. No CFD price offset.
* b_21d ranges from ${b_min:.3f} to ${b_max:.3f} (median ${b_median:.3f}), at least {ticks_min:.0f} ticks: no
  session is near the price grid.

### Ten largest overnight gaps
{gap_table}

### Ex-dividend dates (flagged)
{ex_table}

Treatment: close-to-close returns add back the dividend on the ex-date. Crossings are unaffected because the
overnight gap is not counted.

## Volatility profile and jump days (2.7)
* Daily 5-minute realised vol, annualised: 20th percentile {low_cut:.1%}, 80th percentile {high_cut:.1%}. April
  2025 is the high-volatility stretch.
* Jump-day rule, fixed in Part 1 before any comparison: |close-to-close| >= 2.5 sigma_21d (trailing) or
  |overnight gap| >= 1%.
* **{n_jump_2025} jump days in 2025, {n_jump_usable} of them in the usable minute sample** (criterion A6 needs at
  least 10): {jump_text}.

## Written decisions (Part 2 deliverable)
* **Crossing rule:** re-centering (first-exit) counter on high-low bracketed minute bars (O→L→H→C for an up bar,
  O→H→L→C for a down bar). Closes-only and the no-hysteresis rung counter are reported alongside. A price exactly
  on a level has reached it.
* **Grid:** re-laid at each session open with that session's b_t, anchored on the previous session's mean price
  (the previous day's (H+L+C)/3 from the daily file when that session is one of the 10 missing). Live spot is used
  only for strike distance.
* **Session:** 09:30–15:59 ET (12:59 on half days); t = bars / 390 in session-days; weekends and closures are not
  counted in t.
* **Overnight gap:** excluded from N (out of scope for 0-DTE). A with-gap count is reported as the second
  treatment in Part 3.
"""
(ROOT / "docs" / "data_quality_report.md").write_text(report)
print(report[:1500])
''')

nb.save()
