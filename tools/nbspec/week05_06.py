"""Notebook spec: Part 3, Weeks 5-6. Crossing counter, b series, N against lambda_0, b sweep, windows."""
import os
import sys

sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
from nbbuild import Notebook  # noqa: E402

nb = Notebook("week05_06_part3_counter_and_b")

nb.md(r'''
# Part 3 · Weeks 5–6 — The crossing counter, the $b$ series, and $N$ against $\lambda_0$

**Gamma Capture calibration, SPY 2025 · Lehigh MFE Fall 2026**

Roadmap **§3.1–3.3**. Everything downstream depends on the counter, so it's tested first (§3.2). Then the calibrated barrier series, the session-by-session count against the pinned $\lambda_0=120$ (the model's core output), the diagnostic $b$ sweep, the $\lambda_0$ pin, the window length, the anchor rule, and a fixed $b$ for comparison (§3.3 items 1–11).

Inputs: the clean minute store and daily table from Part 2, and the undercount curve from Part 1. Primary rule, fixed in Part 1: the **re-centering counter on high-low bracketed bars**. Closes-only and the roadmap's rung counter are reported alongside it.
''')

nb.md("## 0 · Setup")
nb.setup()
nb.code(r'''
OUT = OUTPUTS / "part3"
OUT.mkdir(parents=True, exist_ok=True)
''')
nb.fn("LAMBDA0", "YEARS", "FULL_SESSION_BARS", "set_plot_style", "save_figure", "load_table", "closes_path",
      "high_low_path", "session_path", "count_crossings", "rung_events", "exit_events", "count_crossings_exit",
      "session_events", "session_crossing_table", "gc_sigma_annual", "correct_counts")
nb.code(r'''
style = set_plot_style()
''')

nb.md(r'''
## 1 · §3.2 The counter and its unit tests

The four hand-built sequences from §3.2 run inline here, with $b=1$ and anchor 0, so the grid levels are the integers. The full suite (`tests/test_gclib.py`, 22 tests) runs next, when the repository's `tests/` folder is present.
''')

nb.code(r'''
cases = {"monotone run": [0.5, 1.5, 2.5, 3.5],
         "single reversal": [0.5, 1.5, 2.5, 1.5, 0.5],
         "oscillation around one level": [0.9, 1.1, 0.9, 1.1, 0.9, 1.1],
         "gap spanning several levels": [0.5, 4.2, 0.7]}
expected = {"monotone run": ((3, 0), (3, 0)),
            "single reversal": ((2, 2), (2, 1)),
            "oscillation around one level": ((3, 2), (1, 0)),
            "gap spanning several levels": ((4, 4), (4, 3))}
case_rows = []
for name, prices in cases.items():
    path = np.asarray(prices)
    rung = count_crossings(path, 1.0, 0.0)
    exit_count = count_crossings_exit(path, 1.0, 0.0)
    rung_ok = rung == expected[name][0]
    exit_ok = exit_count == expected[name][1]
    case_rows.append({"case": name, "prices": prices, "rung (up, down)": rung, "re-centering (up, down)": exit_count,
                      "both as expected": rung_ok and exit_ok})
case_table = pd.DataFrame(case_rows).set_index("case")
all_pass = case_table["both as expected"].all()
assert all_pass
case_table
''')

nb.code(r'''
import subprocess
tests_folder = ROOT / "tests"
if tests_folder.exists():
    command = [sys.executable, "-m", "pytest", "-q", str(tests_folder)]
    result = subprocess.run(command, capture_output=True, text=True)
    lines = result.stdout.strip().splitlines()
    tail = lines[-3:]
    tail_text = "\n".join(tail)
    print(tail_text)
else:
    print("tests/ not found next to this notebook; the inline cases above still ran.")
''')

nb.md(r'''
**How the two counters differ on a hand case.** In the single reversal the price touches level 2 and falls back to 0.5. The rung counter counts the fall through level 2 and level 1, so 2 down. The re-centering counter sits on level 2 after touching it, so the next event needs level 3 or a drop below level 1: 1 down. Re-crossing the level it's sitting on isn't an exit. This is §3.2's "decide whether to apply hysteresis". Part 1 showed only the re-centering version satisfies $\lambda=\sigma^2/b^2$.
''')

nb.md("## 2 · Load the Part 2 outputs and set each session's grid")

nb.code(r'''
minute_folder = DATA_PROCESSED / "minute"
minute_matches = minute_folder.glob("spy_m1_2025-*")
minute_files = sorted(minute_matches)
stems = []
for path in minute_files:
    stem = str(path).replace(".csv.gz", "").replace(".parquet", "")
    if stem not in stems:
        stems.append(stem)
parts = [load_table(stem, ["ts_utc", "ts_et"]) for stem in stems]
clean = pd.concat(parts, ignore_index=True)
session_dates = pd.to_datetime(clean["session_date"])
clean["session_date"] = session_dates
sessions = pd.read_csv(DATA_PROCESSED / "sessions_2025.csv", index_col="date", parse_dates=True)
daily = pd.read_csv(DATA_PROCESSED / "daily_inputs.csv", index_col="date", parse_dates=True)
curve = pd.read_csv(OUTPUTS / "part1" / "undercount_curve.csv", index_col="rho")
n_bars = len(clean)
n_sessions = len(sessions)
print(f"{n_bars:,} bars in {n_sessions} sessions")
''')

nb.md(r'''
**Grid anchor (§3.3 items 4 and 10).** The grid is re-laid at each session open with that session's $b_t$, anchored on the **previous session's mean price**. If the previous session is one of the 10 missing, the previous day's $(H+L+C)/3$ from the daily file is used instead. The anchor is a different quantity from the live spot, which is used only for strike distance in the pricing notebook.
''')

nb.code(r'''
typical = (daily["high"] + daily["low"] + daily["close"]) / 3
mean_by_date = sessions["mean_price"].reindex(daily.index)
previous_mean = mean_by_date.shift(1)
previous_typical = typical.shift(1)
anchor_all = previous_mean.fillna(previous_typical)
has_previous_session = previous_mean.notna()
anchor_source = np.where(has_previous_session, "previous session mean", "previous day (H+L+C)/3")
daily["anchor"] = anchor_all
daily["anchor_source"] = anchor_source
sessions["anchor"] = daily["anchor"].reindex(sessions.index)
sessions["anchor_source"] = daily["anchor_source"].reindex(sessions.index)
source_counts = sessions["anchor_source"].value_counts()
source_counts
''')

nb.md(r'''
## 3 · §3.3 steps 1–3 — the calibrated $b$ series

$b_t=\sigma_{21d}\cdot\text{Close}_{t-1}/\sqrt{\lambda_0}$, with the inputs shown next to every value. Roadmap reference: "near seventy four cents" for SPY 2025.
''')

nb.code(r'''
b_view = sessions[["prev_close", "sigma_21d", "b_21d"]].copy()
b_view["annualization"] = np.sqrt(YEARS)
b_view["sigma_21d_annual"] = b_view["sigma_21d"] * b_view["annualization"]
b_view["lam0"] = LAMBDA0
b_view["root_lam0"] = np.sqrt(LAMBDA0)
b_view = b_view[["prev_close", "sigma_21d", "annualization", "sigma_21d_annual", "lam0", "root_lam0", "b_21d"]]
b_view.to_csv(OUT / "b_series_2025.csv")
b_summary = b_view["b_21d"].describe(percentiles=[0.05, 0.25, 0.5, 0.75, 0.95])
year_returns = daily.loc["2025", "log_return"]
pooled_sigma = year_returns.std(ddof=1)
mean_close = daily.loc["2025", "close"].mean()
pooled_b = pooled_sigma * mean_close / np.sqrt(LAMBDA0)
print(f"b from the pooled 2025 close-to-close sigma ({pooled_sigma:.3%} per day) at the mean close: ${pooled_b:.3f}")
b_summary.round(4)
''')

nb.md(r'''
**Sanity check against the \$0.74 reference.** The trailing 21-day $b$ has a median of \$0.48 and a mean of \$0.54, below \$0.74. The pooled full-year $\sigma$ (1.16% a day, April included) gives \$0.66, closer to the reference. Most of the difference is volatility clustering: a trailing window sits below the year-average $\sigma$ most of the time and far above it for a few weeks. The \$0.74 figure is in line with a year-average barrier, not the typical session's. The rest of the gap may come from a different window or price basis in the reference figure; that's worth confirming with Louis. $b$ is never below 22 ticks, so the counter isn't measuring the price grid in any session (§3.3 step 5).
''')

nb.code(r'''
figure, axes = plt.subplots(3, 1, figsize=(12, 9), sharex=True)
axes[0].plot(sessions.index, sessions["b_21d"], color="#1f5fa8", lw=1.5)
axes[0].axhline(0.74, color="black", ls=":", lw=1, label="roadmap reference $0.74")
axes[0].set_ylabel("b_t ($)")
axes[0].set_title("Calibrated barrier width b_t = sigma_21d x Close / sqrt(120)")
axes[0].legend()
sigma_21d_percent = sessions["sigma_21d"] * np.sqrt(YEARS) * 100
axes[1].plot(sessions.index, sigma_21d_percent, color="#c0392b", lw=1.3)
axes[1].set_ylabel("sigma_21d (% per year)")
axes[1].set_title("Trailing 21-day close-to-close volatility")
axes[2].plot(sessions.index, sessions["prev_close"], color="#2c3e50", lw=1.2)
axes[2].set_ylabel("previous close ($)")
axes[2].set_title("SPY price level")
figure.tight_layout()
saved = save_figure(figure, FIGURES, "chart3_b_vs_sigma21_and_price")
''')

nb.md(r'''
## 4 · §3.3 step 6 — observed crossings against $\lambda_0=120$, session by session

The model's core output. All four count types run on every session: re-centering high-low (primary), re-centering closes-only, rung high-low and rung closes-only. The primary count is shown **raw** and **corrected** with the Part 1 curve. Under the calibration the expected count is $\lambda_0\,t$, which is 120 on a full session. A ratio above 1 means the market crossed faster than its trailing 21-day pace.
''')

nb.code(r'''
RULES = ["high_low", "closes"]
COUNTERS = ["exit", "rung"]
crossings = session_crossing_table(clean, sessions, "b_21d", 1.0, RULES, COUNTERS, False)
with_gap = session_crossing_table(clean, sessions, "b_21d", 1.0, ["high_low"], ["exit"], True)
crossings["exit_high_low_n_with_gap"] = with_gap["exit_high_low_n"]
rate_hl = crossings["exit_high_low_n"] / crossings["t_days"]
rate_closes = crossings["exit_closes_n"] / crossings["t_days"]
curve_hl = curve["high_low_n"].to_numpy()
curve_closes = curve["closes_n"].to_numpy()
curve_true = curve["true_n"].to_numpy()
rate_hl_values = rate_hl.to_numpy()
rate_closes_values = rate_closes.to_numpy()
corrected_hl = correct_counts(rate_hl_values, curve_hl, curve_true)
corrected_closes = correct_counts(rate_closes_values, curve_closes, curve_true)
crossings["rate_hl_raw"] = rate_hl
crossings["rate_hl_corrected"] = corrected_hl
crossings["rate_closes_raw"] = rate_closes
crossings["rate_closes_corrected"] = corrected_closes
crossings["expected_rate"] = LAMBDA0
crossings["ratio_raw"] = crossings["rate_hl_raw"] / LAMBDA0
crossings["ratio_corrected"] = crossings["rate_hl_corrected"] / LAMBDA0
count_columns = ["exit_high_low_n", "exit_closes_n", "rung_high_low_n", "rung_closes_n", "exit_high_low_n_with_gap",
                 "rate_hl_raw", "rate_hl_corrected", "rate_closes_corrected", "ratio_corrected"]
crossings[count_columns].describe(percentiles=[0.1, 0.5, 0.9]).round(2)
''')

nb.code(r'''
reference = sessions["prev_close"]
sigma_gc_raw = gc_sigma_annual(crossings["b"], crossings["rate_hl_raw"], 1.0, reference)
sigma_gc_corrected = gc_sigma_annual(crossings["b"], crossings["rate_hl_corrected"], 1.0, reference)
crossings["sigma_gc_raw"] = sigma_gc_raw
crossings["sigma_gc_corrected"] = sigma_gc_corrected
crossings["sigma_gc_closes_corrected"] = gc_sigma_annual(crossings["b"], crossings["rate_closes_corrected"], 1.0,
                                                         reference)
crossings["sigma_21d_annual"] = sessions["sigma_21d"] * np.sqrt(YEARS)
crossings["sigma_rv1_annual"] = np.sqrt(sessions["rv_1min"] / sessions["t_days"] * YEARS)
crossings["sigma_rv5_annual"] = np.sqrt(sessions["rv_5min"] / sessions["t_days"] * YEARS)
crossings["up_share"] = crossings["exit_high_low_up"] / crossings["exit_high_low_n"]
crossings["jump_day"] = sessions["jump_day"]
crossings["years"] = YEARS
sigma_table = crossings[["b", "exit_high_low_n", "t_days", "years", "rate_hl_raw", "rate_hl_corrected",
                         "sigma_gc_raw", "sigma_gc_corrected", "sigma_21d_annual", "sigma_rv5_annual"]]
sigma_table.to_csv(OUT / "sigma_gc_by_session.csv")
crossings.to_csv(DATA_PROCESSED / "crossings_2025.csv")
sigma_table.head(8).round(4)
''')

nb.code(r'''
within_10 = (crossings["ratio_corrected"] - 1.0).abs() <= 0.10
share_within = within_10.mean()
ratio_quantiles = crossings["ratio_corrected"].quantile([0.05, 0.25, 0.5, 0.75, 0.95])
mean_rate = crossings["rate_hl_corrected"].mean()
median_rate = crossings["rate_hl_corrected"].median()
mean_raw = crossings["rate_hl_raw"].mean()
print(f"Sessions with corrected count within +/-10% of 120: {share_within:.1%} (falsification trigger 4 at >= 80%)")
print(f"Mean crossing rate per session-day: raw {mean_raw:.1f}, corrected {mean_rate:.1f}; "
      f"median corrected {median_rate:.1f}")
print("Distribution of observed / expected (corrected):")
ratio_quantiles.round(3)
''')

nb.code(r'''
figure, axes = plt.subplots(1, 2, figsize=(14, 4.8), width_ratios=[2.2, 1])
axes[0].plot(crossings.index, crossings["rate_hl_raw"], color="#9e9e9e", lw=0.9, label="observed, raw (high-low)")
axes[0].plot(crossings.index, crossings["rate_hl_corrected"], color="#1f5fa8", lw=1.3,
             label="observed, corrected for the minute-bar undercount")
axes[0].axhline(LAMBDA0, color="#c0392b", lw=1.6, label="rate implied by sigma_21d: lambda_0 = 120")
jumps = crossings[crossings["jump_day"]]
axes[0].scatter(jumps.index, jumps["rate_hl_corrected"], color="#c0392b", s=16, zorder=3, label="jump day")
axes[0].set_yscale("log")
axes[0].set_ylabel("crossings per session-day (log scale)")
axes[0].set_title("Implied crossing rate from sigma_21d against observed count, by session")
axes[0].legend(fontsize=8, ncol=2)
log_ratio = np.log(crossings["ratio_corrected"])
axes[1].hist(log_ratio, bins=40, color="#1f5fa8", alpha=0.8)
axes[1].axvline(0, color="#c0392b", lw=1.5)
band_low = np.log(0.9)
band_high = np.log(1.1)
axes[1].axvspan(band_low, band_high, color="green", alpha=0.15, label="+/- 10% of 120")
axes[1].set_xlabel("log(observed / 120), corrected")
axes[1].set_ylabel("sessions")
axes[1].set_title("Observed over expected")
axes[1].legend(fontsize=8)
figure.tight_layout()
saved = save_figure(figure, FIGURES, "chart4_implied_vs_observed_crossings")
''')

nb.md(r'''
### 4a · Why the count sits below 120: overnight variance

$b$ is calibrated to **close-to-close** volatility, which includes the overnight move. The counter only sees the session. If a share $s$ of close-to-close variance happens overnight, then even a model-perfect intraday count averages $120(1-s)$. The overnight share comes straight from the daily data.
''')

nb.code(r'''
year = daily.loc["2025"]
gap_var = (year["gap"] ** 2).mean()
cc_var = (year["log_return"] ** 2).mean()
overnight_share = gap_var / cc_var
intraday_variance = sessions["rv_5min"] / sessions["t_days"]
rv_implied_rate = LAMBDA0 * intraday_variance / sessions["sigma_21d"] ** 2
crossings["rv_implied_rate"] = rv_implied_rate
mean_rv_implied = rv_implied_rate.mean()
median_rv_implied = rv_implied_rate.median()
gc_over_rv = crossings["rate_hl_corrected"] / rv_implied_rate
median_gc_over_rv = gc_over_rv.median()
print(f"Overnight gap share of close-to-close variance in 2025: {overnight_share:.1%}")
print(f"Rate a perfect counter would show given each session's 5-minute RV, 120 x RV_t / sigma_21d^2: "
      f"mean {mean_rv_implied:.1f}, median {median_rv_implied:.1f}")
print(f"Observed corrected rate: mean {mean_rate:.1f}, median {median_rate:.1f}; "
      f"median ratio observed / RV-implied {median_gc_over_rv:.3f}")
''')

nb.md(r'''
### 4b · Does the gap from 120 carry information about what happens next? (report question 3, criterion A4)

The test: is $\log(N_t/\mathbb{E}N_t)$ (corrected) correlated with the next session's realised variance relative to its own trailing estimate, $\log(RV_{t+1}/\sigma^2_{21d,t+1})$? It's compared with the same statistic built from 5-minute RV in place of $N$, which asks whether the crossing count adds anything beyond the returns-based measure.
''')

nb.code(r'''
next_rv = sessions["rv_5min"].shift(-1) / sessions["t_days"].shift(-1)
next_sigma_sq = sessions["sigma_21d"].shift(-1) ** 2
target = np.log(next_rv / next_sigma_sq)
signal_gc = np.log(crossings["ratio_corrected"])
own_rv = sessions["rv_5min"] / sessions["t_days"]
signal_rv = np.log(own_rv / sessions["sigma_21d"] ** 2)
consecutive = sessions.index.to_series().diff().dt.days.shift(-1) <= 4
usable = consecutive & target.notna()
rho_gc, p_gc = stats.spearmanr(signal_gc[usable], target[usable])
rho_rv, p_rv = stats.spearmanr(signal_rv[usable], target[usable])
n_pairs = usable.sum()
information = pd.DataFrame({"Spearman rho": [rho_gc, rho_rv], "p-value": [p_gc, p_rv], "pairs": [n_pairs, n_pairs]},
                           index=["log(N / E[N]) today", "log(RV5 / sigma_21d^2) today"])
information.round(4)
''')

nb.md(r'''
### 4c · Real-data rule gap: closes-only against high-low (§2.3)

On real bars, the ratio of closes-only to high-low counts bounds how much intrabar movement the sampling hides. Part 1 predicts this ratio from $\rho$ under Brownian motion inside the minute. If the real ratio is close to that prediction, the intrabar paths behave like the simulation and the correction stands. If it's far off, the correction's assumption fails by that much.
''')

nb.code(r'''
real_ratio = crossings["exit_closes_n"] / crossings["exit_high_low_n"]
true_rate = crossings["rate_hl_corrected"]
session_rho = np.sqrt(true_rate / FULL_SESSION_BARS)
curve_rho = curve.index.to_numpy()
predicted_closes = np.interp(session_rho, curve_rho, curve["closes_ratio"])
predicted_hl = np.interp(session_rho, curve_rho, curve["high_low_ratio"])
predicted_ratio = predicted_closes / predicted_hl
crossings["closes_over_hl_real"] = real_ratio
crossings["closes_over_hl_predicted"] = predicted_ratio
crossings["rho_session"] = session_rho
gap_summary = crossings[["rho_session", "closes_over_hl_real", "closes_over_hl_predicted"]].describe()
gap_summary.round(3)
''')

nb.md(r'''
## 5 · §3.3 step 7 — diagnostic $b$ sweep

The sweep isn't for choosing $b$. It shows where the calibrated value sits. Every session is recounted at multiples $m\in\{0.25,\dots,4\}$ of its own $b_t$. Since $\sigma_{gc}$ should not depend on $b$, a flat curve means the calibrated point is in a stable region. The local elasticity $d\ln\sigma_{gc}/d\ln b$ at $m=1$ is criterion A3.
''')

nb.code(r'''
MULTIPLIERS = [0.25, 0.35, 0.5, 0.7, 1.0, 1.4, 2.0, 2.8, 4.0]
sweep_rows = []
for multiplier in MULTIPLIERS:
    table = session_crossing_table(clean, sessions, "b_21d", multiplier, RULES, ["exit"], False)
    for rule in RULES:
        rate = table[f"exit_{rule}_n"] / table["t_days"]
        curve_obs = curve[f"{rule}_n"].to_numpy()
        rate_values = rate.to_numpy()
        corrected = correct_counts(rate_values, curve_obs, curve_true)
        raw_sigma = gc_sigma_annual(table["b"], rate, 1.0, reference)
        corrected_sigma = gc_sigma_annual(table["b"], corrected, 1.0, reference)
        frame = pd.DataFrame({"multiplier": multiplier, "rule": rule, "b": table["b"], "N": table[f"exit_{rule}_n"],
                              "t_days": table["t_days"], "years": YEARS, "sigma_gc_raw": raw_sigma,
                              "sigma_gc_corrected": corrected_sigma})
        sweep_rows.append(frame)
sweep = pd.concat(sweep_rows)
sweep.index.name = "date"
sweep.to_csv(OUT / "b_sweep_by_session.csv")
base = sweep[sweep["multiplier"] == 1.0].reset_index().set_index(["date", "rule"])
key = pd.MultiIndex.from_arrays([sweep.index, sweep["rule"]])
for column in ["sigma_gc_raw", "sigma_gc_corrected"]:
    base_values = base[column].reindex(key).to_numpy()
    sweep[f"{column}_relative"] = sweep[column] / base_values
sweep_summary = sweep.groupby(["rule", "multiplier"]).agg(median_b=("b", "median"), median_N=("N", "median"),
                                                          raw_relative=("sigma_gc_raw_relative", "median"),
                                                          corrected_relative=("sigma_gc_corrected_relative", "median"))
sweep_summary.round(3)
''')

nb.code(r'''
pivot = sweep.reset_index().pivot_table(index=["date", "rule"], columns="multiplier", values="sigma_gc_corrected")
log_step = np.log(1.4) - np.log(0.7)
elasticity_corrected = (np.log(pivot[1.4]) - np.log(pivot[0.7])) / log_step
pivot_raw = sweep.reset_index().pivot_table(index=["date", "rule"], columns="multiplier", values="sigma_gc_raw")
elasticity_raw = (np.log(pivot_raw[1.4]) - np.log(pivot_raw[0.7])) / log_step
elasticity = pd.DataFrame({"corrected": elasticity_corrected, "raw": elasticity_raw})
elasticity_summary = elasticity.groupby(level="rule").agg(["median", "mean"])
abs_median = elasticity.abs().groupby(level="rule").median()
elasticity_summary[("corrected", "median |e|")] = abs_median["corrected"]
elasticity_summary[("raw", "median |e|")] = abs_median["raw"]
elasticity_summary.to_csv(OUT / "b_sweep_elasticity.csv")
elasticity_summary.round(3)
''')

nb.md(r'''
### 5a · §3.3 step 11 — fixed $b$ held constant across the year

The same counter on a grid whose width never changes. Without recalibration, the count swings with the volatility regime: few crossings in quiet months, many in April. $\sigma_{gc}$ computed from it should still track the calibrated estimate. The pooled 2025 $\sigma_{gc}$ at each fixed $b$ gives the real-data "$\sigma_{gc}$ against $b$" curve, with the calibrated range ($5$th–$95$th percentile of $b_t$) marked.
''')

nb.code(r'''
FIXED_B = [0.10, 0.15, 0.20, 0.30, 0.40, 0.50, 0.60, 0.75, 1.00, 1.25, 1.50, 2.00, 2.50, 3.00]
fixed_rows = []
for width in FIXED_B:
    sessions["b_fixed"] = width
    table = session_crossing_table(clean, sessions, "b_fixed", 1.0, RULES, ["exit"], False)
    for rule in RULES:
        rate = table[f"exit_{rule}_n"] / table["t_days"]
        curve_obs = curve[f"{rule}_n"].to_numpy()
        rate_values = rate.to_numpy()
        corrected = correct_counts(rate_values, curve_obs, curve_true)
        daily_var_raw = (width ** 2) * rate / reference ** 2
        daily_var_corrected = (width ** 2) * corrected / reference ** 2
        annual_var_raw = daily_var_raw.mean() * YEARS
        annual_var_corrected = daily_var_corrected.mean() * YEARS
        pooled_raw = np.sqrt(annual_var_raw)
        pooled_corrected = np.sqrt(annual_var_corrected)
        median_n = table[f"exit_{rule}_n"].median()
        fixed_rows.append({"b": width, "rule": rule, "median_N": median_n, "sigma_gc_raw": pooled_raw,
                           "sigma_gc_corrected": pooled_corrected})
sessions = sessions.drop(columns=["b_fixed"])
fixed = pd.DataFrame(fixed_rows)
mean_square_raw = (crossings["sigma_gc_raw"] ** 2).mean()
mean_square_corrected = (crossings["sigma_gc_corrected"] ** 2).mean()
mean_square_rv5 = (crossings["sigma_rv5_annual"] ** 2).mean()
calibrated_raw = np.sqrt(mean_square_raw)
calibrated_corrected = np.sqrt(mean_square_corrected)
rv5_pooled = np.sqrt(mean_square_rv5)
fixed.to_csv(OUT / "fixed_b_pooled_sigma.csv", index=False)
print(f"Pooled 2025 sigma_gc on the calibrated grid: raw {calibrated_raw:.2%}, corrected {calibrated_corrected:.2%}; "
      f"pooled 5-minute RV {rv5_pooled:.2%}")
fixed.pivot(index="b", columns="rule", values=["median_N", "sigma_gc_corrected"]).round(4)
''')

nb.code(r'''
FIXED_TICKS = [0.1, 0.2, 0.3, 0.5, 0.75, 1.0, 1.5, 2.0, 3.0]
figure, axes = plt.subplots(1, 2, figsize=(14, 4.8))
low_b = sessions["b_21d"].quantile(0.05)
high_b = sessions["b_21d"].quantile(0.95)
for rule, color in [("high_low", "#1f5fa8"), ("closes", "#c0392b")]:
    part = fixed[fixed["rule"] == rule]
    axes[0].plot(part["b"], part["sigma_gc_corrected"] * 100, marker="o", color=color, label=f"{rule}, corrected")
    axes[0].plot(part["b"], part["sigma_gc_raw"] * 100, marker=".", ls="--", color=color, alpha=0.6,
                 label=f"{rule}, raw")
axes[0].axvspan(low_b, high_b, color="green", alpha=0.12, label="calibrated b_t, 5th-95th pct")
axes[0].axhline(rv5_pooled * 100, color="black", ls=":", lw=1, label="pooled 5-min RV")
axes[0].set_xscale("log")
axes[0].set_xticks(FIXED_TICKS)
plain_0 = mticker.ScalarFormatter()
hidden_0 = mticker.NullFormatter()
axes[0].xaxis.set_major_formatter(plain_0)
axes[0].xaxis.set_minor_formatter(hidden_0)
axes[0].set_xlabel("fixed barrier width b ($), log scale")
axes[0].set_ylabel("pooled 2025 sigma_gc (% per year)")
axes[0].set_title("sigma_gc against b on real data")
axes[0].legend(fontsize=8)
for rule, color in [("high_low", "#1f5fa8"), ("closes", "#c0392b")]:
    part = sweep[sweep["rule"] == rule]
    grouped = part.groupby("multiplier")["sigma_gc_corrected_relative"]
    middle = grouped.median()
    lower = grouped.quantile(0.25)
    upper = grouped.quantile(0.75)
    axes[1].plot(middle.index, middle, marker="o", color=color, label=f"{rule}, corrected, median")
    axes[1].fill_between(middle.index, lower, upper, color=color, alpha=0.15)
axes[1].axvline(1.0, color="green", lw=1.5, label="calibrated b_t (m = 1)")
axes[1].axhline(1.0, color="black", lw=0.8)
axes[1].set_xscale("log")
axes[1].set_xticks(MULTIPLIERS)
plain_1 = mticker.ScalarFormatter()
hidden_1 = mticker.NullFormatter()
axes[1].xaxis.set_major_formatter(plain_1)
axes[1].xaxis.set_minor_formatter(hidden_1)
axes[1].set_xlabel("multiple m of each session's calibrated b_t (log scale)")
axes[1].set_ylabel("sigma_gc(m b_t) / sigma_gc(b_t)")
axes[1].set_title("Per-session sweep around the calibrated b (IQR shaded)")
axes[1].legend(fontsize=8)
figure.tight_layout()
saved = save_figure(figure, FIGURES, "chart2_sigma_gc_vs_b_real_data")
''')

nb.md(r'''
## 6 · §3.3 step 8 — what $\lambda_0$ would the 2025 data have chosen?

The pin isn't refitted; this measures it. Two readings: (a) the mean observed rate on the calibrated grid, and (b) the $\lambda_0$ that would make the expected count equal the observed one, $\lambda_0^*=\overline{N/t}$. Both raw and corrected are shown, by volatility regime, to see whether the gap is stable or regime-dependent (report question 7).
''')

nb.code(r'''
crossings["vol_regime"] = sessions["vol_regime"]
by_regime = crossings.groupby("vol_regime").agg(sessions=("rate_hl_raw", "size"), raw_mean=("rate_hl_raw", "mean"),
                                               corrected_mean=("rate_hl_corrected", "mean"),
                                               corrected_median=("rate_hl_corrected", "median"),
                                               ratio_median=("ratio_corrected", "median"))
quarter = crossings.index.to_period("Q")
by_quarter = crossings.groupby(quarter).agg(sessions=("rate_hl_raw", "size"), raw_mean=("rate_hl_raw", "mean"),
                                            corrected_mean=("rate_hl_corrected", "mean"),
                                            corrected_median=("rate_hl_corrected", "median"),
                                            ratio_median=("ratio_corrected", "median"))
by_quarter.index = by_quarter.index.astype(str)
pin_table = pd.concat({"by volatility regime": by_regime, "by quarter": by_quarter})
lam_star_raw = crossings["rate_hl_raw"].mean()
lam_star = crossings["rate_hl_corrected"].mean()
print(f"lambda_0 the data would choose (mean rate on the calibrated grid): raw {lam_star_raw:.1f}, "
      f"corrected {lam_star:.1f} (pinned: 120)")
pin_table.round(2)
''')

nb.md(r'''
## 7 · §3.3 step 9 — window length: 10 and 63 days against 21
''')

nb.code(r'''
window_rows = []
for window in [10, 21, 63]:
    column = f"b_{window}d"
    table = session_crossing_table(clean, sessions, column, 1.0, ["high_low"], ["exit"], False)
    rate = table["exit_high_low_n"] / table["t_days"]
    rate_values = rate.to_numpy()
    corrected = correct_counts(rate_values, curve_hl, curve_true)
    ratio = corrected / LAMBDA0
    log_ratio = np.log(ratio)
    log_ratio_series = pd.Series(log_ratio, index=table.index)
    rho_next, p_next = stats.spearmanr(log_ratio_series[usable], target[usable])
    within = np.abs(ratio - 1.0) <= 0.10
    median_b = table["b"].median()
    sd_b = table["b"].std()
    median_n = table["exit_high_low_n"].median()
    mean_corrected = corrected.mean()
    share_within_window = within.mean()
    window_rows.append({"window (days)": window, "median b": median_b, "b s.d.": sd_b, "median N": median_n,
                        "mean corrected rate": mean_corrected, "share within +/-10% of 120": share_within_window,
                        "Spearman with next-session RV": rho_next, "p-value": p_next})
window_table = pd.DataFrame(window_rows).set_index("window (days)")
window_table.to_csv(OUT / "window_length_comparison.csv")
window_table.round(4)
''')

nb.md(r'''
## 8 · §3.3 step 10 — anchor convention

The grid anchor only sets where the levels fall, so a different anchor should change counts by a crossing or two, not systematically. Check: previous-session mean price (the rule) against the session's own opening price.
''')

nb.code(r'''
sessions_open_anchor = sessions.copy()
sessions_open_anchor["anchor"] = sessions["open"]
open_anchor = session_crossing_table(clean, sessions_open_anchor, "b_21d", 1.0, ["high_low"], ["exit"], False)
anchor_difference = open_anchor["exit_high_low_n"] - crossings["exit_high_low_n"]
anchor_check = anchor_difference.describe()
relative_shift = anchor_difference.mean() / crossings["exit_high_low_n"].mean()
print(f"Mean change in N from anchoring at the open instead: {relative_shift:+.2%} of the mean count")
anchor_check.round(3)
''')

nb.md(r'''
## 9 · Reading of Weeks 5–6

* **Counter (§3.2).** All four hand cases and the 22-test suite pass. On real bars the two counters are very different objects. The median session has 59 re-centering high-low crossings and 39 on closes. The rung counter gives 335 on high-low and 112 on closes. The rung count on closes happens to land near 120, which is probably why rung counting has looked consistent with the pin. Part 1 showed that count isn't $\sigma^2/b^2$.
* **$b$ series (§3.3 steps 1–5).** Median \$0.48, range \$0.22–\$1.57. It follows $\sigma_{21d}$, which spikes from April to mid-May and then falls back. It's never near the tick.
* **Core output (step 6), criterion A4.** Only 6.2% of sessions have a corrected count within ±10% of 120, so falsification trigger 4 is **not** met. The count doesn't just reproduce $\sigma_{21d}$. The gap from 120 also **carries information**: Spearman 0.63 with the next session's $RV/\sigma^2_{21d}$ ($p<10^{-20}$). That's level with 5-minute realised variance (0.62), so the count is as informative as the best returns-based measure here, not more.
* **Why counts sit below 120.** 40% of 2025's close-to-close variance happened overnight, and $b$ is set from close-to-close vol. The intraday counter can't see that part. Account for it session by session, by asking what rate each session's own 5-minute RV implies ($120\,RV_t/\sigma^2_{21d,t}$), and the corrected count lines up. The mean is **91.6 against 91.7**, and the median ratio is 1.10. The counter measures intraday variance correctly; the shortfall from 120 is the calibration's close-to-close input. After April, $\sigma_{21d}$ also stayed inflated for weeks while the market calmed, and counts fell to 5–30 a day. The trailing window lags a regime change, so the gap from 120 is **regime-dependent** (question 7). The median ratio is 1.30 in the top-20% volatility sessions and 0.29 in the bottom 20%. The data would choose $\lambda_0\approx92$ (corrected), or 82 raw.
* **Stability (step 7), criterion A3.** The median $\lvert d\ln\sigma_{gc}/d\ln b\rvert$ at the calibrated $b$ is **0.063** for corrected high-low, inside the 0.10 "stable" threshold. Raw high-low is 0.087, and closes-only raw is 0.20, which is sensitive. On a fixed grid, $\sigma_{gc}$ climbs slowly with $b$: from 11% at \$0.10 to 16% at \$3. Small $b$ loses crossings to sub-minute reversals that the Brownian correction doesn't model. Very large $b$ (2–4 crossings a day) picks up the $+5/6$ first-passage effect from Part 1. The calibrated range \$0.27–\$1.40 sits in the flat middle, at 13.6–14.6%, against a pooled 5-minute RV of 14.8%.
* **Intrabar paths aren't quite Brownian.** On real bars, closes-only finds 0.65 of the high-low count (median), while Brownian motion inside the minute predicts 0.71. The two corrected rates differ by about 8%. That's the residual uncertainty the correction leaves (question 9).
* **Window (step 9).** 21 days gives the most informative count (Spearman 0.63, against 0.53 for 10 days and 0.45 for 63). **Anchor (step 10):** anchoring at the open instead of the previous mean moves $N$ by +0.3% on average (s.d. 7 crossings). The anchor doesn't drive anything.
''')
nb.md("## 10 · Summary table for Part 4")

nb.code(r'''
hl_elasticity = elasticity_summary.loc["high_low", ("corrected", "median |e|")]
median_b21 = sessions["b_21d"].median()
median_n_hl = crossings["exit_high_low_n"].median()
median_n_closes = crossings["exit_closes_n"].median()
median_n_rung = crossings["rung_closes_n"].median()
summary = pd.Series({
    "sessions counted": n_sessions,
    "median b_21d ($)": median_b21,
    "pooled-sigma b ($)": pooled_b,
    "median N, re-centering high-low (raw)": median_n_hl,
    "median N, re-centering closes (raw)": median_n_closes,
    "median N, rung closes (roadmap code)": median_n_rung,
    "mean corrected rate": mean_rate,
    "share of sessions within +/-10% of 120": share_within,
    "overnight share of close-to-close variance": overnight_share,
    "median RV-implied rate (120 RV / sigma_21d^2)": median_rv_implied,
    "median corrected / RV-implied rate": median_gc_over_rv,
    "median |elasticity| of corrected sigma_gc at calibrated b (high-low)": hl_elasticity,
    "Spearman log(N/E[N]) vs next-session RV ratio": rho_gc,
    "p-value": p_gc,
})
summary.to_csv(OUT / "part3a_summary.csv", header=["value"])
crossings.to_csv(DATA_PROCESSED / "crossings_2025.csv")
summary.to_frame("value")
''')

nb.save()
