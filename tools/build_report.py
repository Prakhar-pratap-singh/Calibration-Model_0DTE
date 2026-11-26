"""Write report/REPORT.md, the Part 4 results report, from the saved outputs of Parts 1-3.

Tables are read from outputs/ so the report cannot drift from the notebooks. Run after the notebooks:
    python tools/build_report.py
"""
import os

import numpy as np
import pandas as pd

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
OUT = os.path.join(ROOT, "outputs")
P1 = os.path.join(OUT, "part1")
P3 = os.path.join(OUT, "part3")
PROC = os.path.join(ROOT, "data", "processed")


def read(*parts, **kwargs):
    return pd.read_csv(os.path.join(*parts), **kwargs)


def numbers(path):
    raw = read(path, index_col=0)["value"]
    return pd.to_numeric(raw, errors="coerce")


def md(frame, digits=3, index=True):
    rounded = frame.round(digits) if hasattr(frame, "round") else frame
    rounded = rounded.replace([np.inf, -np.inf], np.nan)
    shown = rounded.astype(object).where(rounded.notna(), "—")
    if isinstance(shown.index, pd.MultiIndex):
        shown.index = [" · ".join(str(part) for part in key) for key in shown.index]
    if isinstance(shown.columns, pd.MultiIndex):
        shown.columns = [" · ".join(str(part) for part in key) for key in shown.columns]
    labels = [str(column).replace("|e|", "abs(e)") for column in shown.columns]
    shown.columns = [label.replace("|", "/") for label in labels]
    return shown.to_markdown(index=index)


scorecard = read(OUT, "acceptance_scorecard.csv", index_col=0)
falsification = read(OUT, "falsification_checks.csv")
key = numbers(os.path.join(OUT, "key_numbers.csv"))
p3a = numbers(os.path.join(P3, "part3a_summary.csv"))
p3b = numbers(os.path.join(P3, "part3b_summary.csv"))
p3c = numbers(os.path.join(P3, "part3c_summary.csv"))
recovery = read(P1, "recovery_test.csv")
curve = read(P1, "undercount_curve.csv", index_col="rho")
noise = read(P1, "estimator_noise_one_session.csv", index_col="estimator")
sessions = read(PROC, "sessions_2025.csv", index_col="date", parse_dates=True)
crossings = read(PROC, "crossings_2025.csv", index_col="date", parse_dates=True)
phi = read(P3, "phi_lag5_series.csv", index_col="date", parse_dates=True)["phi"]
agreement = read(P3, "estimator_agreement_jump_vs_ordinary.csv", index_col=0)
forecasts = read(P3, "forecast_comparison.csv", index_col=[0, 1, 2]).sort_index()
dm = read(P3, "pricing_dm_tests.csv", index_col=0)
coverage = read(P3, "terminal_interval_coverage.csv", index_col=0)
straddle = read(P3, "atm_straddle_at_open.csv", index_col=0)
moneyness = read(P3, "pricing_error_by_moneyness.csv", index_col=0)
by_time = read(P3, "pricing_error_by_time_relative.csv", index_col=0)
dispersion = read(P3, "poisson_dispersion.csv", index_col=[0, 1])
efficiency = read(P3, "crossing_efficiency_and_independence.csv", index_col=0)
tails = read(P3, "x_net_skellam_tails.csv", index_col=0)
windows = read(P3, "window_length_comparison.csv", index_col=0)
elasticity = read(P3, "b_sweep_elasticity.csv", header=[0, 1], index_col=0)
fixed_b = read(P3, "fixed_b_pooled_sigma.csv")
missing = read(OUT, "part2", "missing_sessions.csv")
jump_days = read(PROC, "jump_days.csv", index_col="date", parse_dates=True)

# ---- parameter table --------------------------------------------------------------------------------------------
lam_daily = crossings["rate_hl_corrected"].shift(1) * (crossings["b"].shift(1) / crossings["b"]) ** 2
parameter_rows = {
    "b_t = sigma_21d x Close_{t-1} / sqrt(120) ($)": sessions["b_21d"],
    "sigma_21d, close-to-close (% per year)": sessions["sigma_21d"] * np.sqrt(252) * 100,
    "N per session, re-centering high-low (raw)": crossings["exit_high_low_n"],
    "N per session, re-centering closes (raw)": crossings["exit_closes_n"],
    "N per session, rung counter on closes (roadmap code)": crossings["rung_closes_n"],
    "crossing rate, corrected (per session-day)": crossings["rate_hl_corrected"],
    "observed / expected (corrected / 120)": crossings["ratio_corrected"],
    "lambda_0,t used by the pricer (prior session, rescaled)": lam_daily,
    "phi = N+ / N-, previous 5 sessions": phi,
    "sigma_gc corrected (% per year)": crossings["sigma_gc_corrected"] * 100,
    "sigma_gc raw (% per year)": crossings["sigma_gc_raw"] * 100,
    "5-minute RV (% per year)": crossings["sigma_rv5_annual"] * 100,
}
parameter_table = pd.DataFrame({name: series.describe(percentiles=[0.05, 0.5, 0.95])
                                for name, series in parameter_rows.items()}).T
parameter_table = parameter_table[["count", "mean", "5%", "50%", "95%", "min", "max"]]

# ---- small tables -----------------------------------------------------------------------------------------------
recovery_small = recovery.pivot(index="sigma", columns="b", values="pooled_over_input")
undercount_small = curve.loc[[0.25, 0.4, 0.555, 0.8, 1.2, 2.0],
                             ["true_n", "high_low_ratio", "high_low_ratio_sd", "closes_ratio", "closes_ratio_sd"]]
k_table = forecasts.loc["RV 5-min"]["mean QLIKE"].unstack("k")
dm_k1 = forecasts.loc[("RV 5-min", 1)][["DM stat (GC - this)", "DM p-value"]]
pricing_models = ["GC daily", "GC pinned 120", "GC same-day (oracle)", "BS realized 21d", "BS realized prior day",
                  "GC daily, crossing clock", "GC daily, uncorrected count"]
dm_small = dm.loc[[m for m in pricing_models if m in dm.index]]
money_models = ["GC daily", "BS realized 21d", "BS realized prior day"]
money_small = moneyness[["options", "mean payoff"] + money_models].copy()
for model in money_models:
    money_small[f"{model} (rel.)"] = moneyness[model] / moneyness["mean payoff"]
money_small = money_small[["options", "mean payoff"] + money_models + [f"GC daily (rel.)"]]
straddle_small = straddle.loc[["GC daily", "GC same-day (oracle)", "BS realized 21d", "BS realized prior day"],
                              ["mean price", "mean realised", "mean error", "MAE", "RMSE"]]
time_small = by_time[["GC daily", "GC daily, crossing clock", "BS realized 21d", "BS realized prior day"]]
agreement_small = agreement[["ordinary days: median log(sigma / sigma_BV)", "jump days: median log(sigma / sigma_BV)",
                             "jump-day distortion", "ordinary-day s.d. of log ratio"]]
agreement_small.columns = ["ordinary: median log(s/s_BV)", "jump: median log(s/s_BV)", "distortion",
                           "ordinary s.d."]
missing_text = ", ".join(missing["date"].astype(str))
jump_in = jump_days[jump_days["in_minute_sample"]]

hl_rate = crossings["rate_hl_corrected"]
raw_rate_mean = crossings["rate_hl_raw"].mean()
rv_implied = 120 * sessions["rv_5min"] / sessions["t_days"] / sessions["sigma_21d"] ** 2
rv_implied_mean = rv_implied.mean()
gc_mse = dm.loc["GC daily", "mean session MSE"]
bs21_mse = dm.loc["BS realized 21d", "mean session MSE"]
prior_mse = dm.loc["BS realized prior day", "mean session MSE"]
oracle_mse = dm.loc["GC same-day (oracle)", "mean session MSE"]
pinned_mse = dm.loc["GC pinned 120", "mean session MSE"]

report = f"""# Gamma Capture on SPY 2025 — calibration and test results

**Lehigh University MFE · Fall 2026 · Three-month plan to test Gamma Capture (sponsor: Louis Pellathy)**
Prepared by Prakhar Singh. Code, data and every number in this report: this repository (`notebooks/`, `outputs/`).

> **The question (roadmap):** does the crossing count produce a better volatility estimate and a better option price
> than the Black-Scholes baseline, and under what conditions does it fail?
>
> **Short answer.** As a volatility measure, yes. Built correctly (the re-centering counter, with a simulation-based
> minute-bar correction), the crossing count recovers known volatility, sits in a stable region of $b$, carries
> forward-looking information, and gives the best one- and five-session volatility forecasts of the seven estimators
> tested. As a 0-DTE pricer with the sponsor's flat $\\lambda(K)=\\lambda_{{0,t}}$, it **beats Black-Scholes with 21-day
> close-to-close volatility** (session MSE {gc_mse:.2f} against {bs21_mse:.2f}, $p={p3c['A9 p-value']:.3f}$). It **ties**
> Black-Scholes fed the previous session's 1-minute realised volatility ({gc_mse:.2f} against {prior_mse:.2f}, $p={dm.loc['BS realized prior day', 'p-value']:.2f}$).
> It fails where its assumptions are thinnest. Crossing arrivals are 1.8–2.6× more variable than Poisson, the far tails
> are fatter than the Skellam, and realised payoffs show a put skew that a flat $\\lambda(K)$ can't produce.

---

## 1. Results against the acceptance criteria (fixed in Part 1, before any SPY data)

Criteria: `docs/acceptance_criteria.md`, committed before the cleaning notebook first ran on the data (see the git
history). Reported as written, including those not met.

{md(scorecard, index=True)}

### Falsification checks (§4.4)

{md(falsification, index=False)}

---

## 2. Scope

* **One underlying, SPY.** Nothing here separates a property of the model from a property of SPY.
* **One year, 2025.** It contains a single violent regime (the April tariff shock, with daily realised vol up to
  100% annualised) and a calm second half. Conclusions about regime dependence rest on essentially one episode.
* **One-minute bars only, bid side.** The Dukascopy CFD export has no ask or mid, so the spread-flicker check (§2.1)
  couldn't be done. Minute bars hide crossings that reverse inside a bar. The size of that undercount is estimated
  in simulation, not measured, and its residual uncertainty (about 8% in $N$) is carried through.
* **240 of 250 sessions.** The export is missing {len(missing)} sessions ({missing_text}). The cause is the
  downloader's exclusive end date, which the fixed download notebook avoids.
* **No option chains and no implied volatility.** Every pricing result is against the realised 16:00 payoff.
  §3.6 and the implied-vol baseline are untested.
* **Sponsor instruction for this calibration:** $K_{{add}}=0$, $\\varphi$ term $=0$, $\\lambda(K)=\\lambda_{{0,t}}$, recomputed daily.

---

## 3. Method

**Data (Part 2).** Dukascopy `spyususd` 1-minute bars, bid, all of 2025 (476,459 rows, forward-filled at every
minute of every day). Timestamps are parsed with their UTC offsets and converted to US/Eastern. Movement starts at
09:30 and ends at 15:59 in every session, including both DST weeks. Session check against the NYSE calendar: 237
full sessions of 390 bars, 3 half days of 210 bars, 10 missing. Pre- and post-market bars never move on this feed and
are excluded automatically. Flat bars inside sessions are 0.05% of bars, kept, and add no crossings. $t$ = bars / 390.
Daily closes come from the Dukascopy daily file (Oct 2024–Dec 2025, complete), so the 10-, 21- and 63-day windows
are warm on 2 January. The four ex-dividend dates (21 Mar, 20 Jun, 19 Sep, 19 Dec) are flagged, and close-to-close
returns add the dividend back. A second-source check against listed SPY closes (64 sessions) shows a median gap of
−$0.05, so there's no CFD price offset. The jump-day list was fixed in Part 1: |close-to-close| ≥ 2.5 $\\sigma_{{21d}}$
or |overnight gap| ≥ 1%. It gives {len(jump_days)} jump days in 2025, {len(jump_in)} of them in the minute sample.

**The crossing counter (§3.2), the key methodological finding.** The derivation $\\lambda=\\sigma^2/b^2$ (expected exit
time of a centred process), the User Manual ("the ladder then moves to center on the new price") and the research
paper ($b$ as half-width, Sinclair–Merrill first exits) all describe a **re-centering counter**. After touching level
$L$, the next crossing is at $L+b$ or below $L-b$. The roadmap's §3.2 code counts every rung change without hysteresis,
and Louis's Method 4 does the same. In simulation the rung count grows with sampling frequency (12× theory at 1 s,
1.6× at 1 min), halving $b$ only doubles it, and the $\\sigma_{{gc}}$ built from it is off by 0.48–2.44× depending on $b$.
The re-centering counter recovers $\\sigma$ (§4, Q1). It's the primary counter. Both are reported.

**Rule (§2.3) and correction (§1.7).** The primary rule is high-low bracketing (O→L→H→C for an up bar, O→H→L→C for
a down bar). Closes-only is reported alongside. The minute-bar undercount depends only on $\\rho=\\sigma_{{1\\min}}/b$, and
the calibration pins $\\rho\\approx\\sqrt{{120/390}}=0.555$. Counts are corrected by mapping the observed rate to the
true rate on the simulated curve.

{md(undercount_small, 3)}

**Grid.** Re-laid each session open with that session's $b_t$, anchored on the previous session's mean price
(the previous day's $(H+L+C)/3$ for the 10 sessions after a missing one). Anchoring at the open instead changes $N$ by
+0.3% on average.

**Pricing (§3.7).** Louis's formula with $PV=1$ and $\\mu^+=\\mu^-=\\lambda_{{0,t}}T/2$.
$\\lambda_{{0,t}}=\\hat\\lambda_{{t-1}}(b_{{t-1}}/b_t)^2$ is the previous usable session's corrected rate, rescaled to today's
barrier, so it's known at the open. The pricing runs over 236 sessions × 6 times (09:30–15:30) × 31 strikes,
scored against the 16:00 payoff.

---

## 4. Answers to the ten questions (§4.1)

**Q1 — recovery on simulated data.** Yes. Over 500 simulated 1-second GBM sessions counted exactly, the pooled
$\\sigma_{{gc}}$ is within **{key['Q1 largest pooled recovery error (simulation, N >= 30)']:.2%}** of the input in every
$(\\sigma, b)$ cell with at least 30 expected crossings. After the undercount correction, minute-bar $\\sigma_{{gc}}$ is
within 0.2% (high-low) and 1% (closes) on fresh sessions. Per-session noise is Poisson, $1/(2\\sqrt\\lambda)$: 4.6% at
SPY's operating point, against 3.7% for 1-minute RV on noise-free data.

Pooled recovered / input $\\sigma$ (rows $\\sigma$, columns $b$ in $):

{md(recovery_small, 3)}

![Chart 1](../outputs/figures/chart1_recovery_sigma_gc_vs_input.png)

**Q2 — where the calibrated $b$ sits.** Median ${key['Q2 median calibrated b ($)']:.2f} (5th–95th percentile
${sessions['b_21d'].quantile(0.05):.2f}–${sessions['b_21d'].quantile(0.95):.2f}), against the roadmap's $0.74 reference.
The pooled full-year $\\sigma$ gives ${p3a['pooled-sigma b ($)']:.2f}: the trailing window spends most of the year below
the year-average $\\sigma$. The calibrated range sits in the flat middle of the $\\sigma_{{gc}}$–$b$ curve. The median
local elasticity is **{key['Q2 median abs. elasticity at calibrated b']:.3f}** (corrected high-low), inside the 0.10 "stable"
threshold.

{md(elasticity, 3)}

![Chart 2](../outputs/figures/chart2_sigma_gc_vs_b_real_data.png)
![Chart 3](../outputs/figures/chart3_b_vs_sigma21_and_price.png)

**Q3 — divergence from the rate implied by $\\sigma_{{21d}}$.** Large. The median session crosses at
**{key['Q3 observed / expected, median']:.2f}** of the implied 120 (5th–95th percentile {key['Q3 observed / expected, 5th pct']:.2f}–{key['Q3 observed / expected, 95th pct']:.2f}),
and only {p3a['share of sessions within +/-10% of 120']:.1%} of sessions are within ±10%. The divergence **carries information**:
Spearman **{key['Q3 Spearman with next-session RV ratio']:.2f}** with the next session's $RV/\\sigma^2_{{21d}}$, level with 5-minute RV
(0.62). 21 days is the most informative window:

{md(windows[["median b", "median N", "mean corrected rate", "share within +/-10% of 120", "Spearman with next-session RV"]], 3)}

![Chart 4](../outputs/figures/chart4_implied_vs_observed_crossings.png)

**Q4 — independent Poisson up and down counts?** Partly.

{md(dispersion, 3)}

{md(efficiency, 3)}

Symmetry holds: up crossings are {p3b['up share of crossings']:.1%} of all crossings. Sequence independence holds
intraday, with Crossing Efficiency {key['Q4 Crossing Efficiency 30 min']:.2f} at 30 minutes and {p3b['Crossing Efficiency 60 min']:.2f}
at 60. There's mild trend at the session level ({p3b['Crossing Efficiency session']:.2f}). **Poisson dispersion breaks**: up to
**{key['Q4 worst adjusted dispersion']:.2f}** after removing the day level and the time-of-day profile, because intensity clusters
inside the day. $x_{{net}}$ fits the Skellam in the body. In the far tails:

{md(tails, 4)}

![Chart 6](../outputs/figures/chart6_x_net_vs_skellam.png)

**Q5 — holding up through jumps.** Against close-to-close, yes. Against Parkinson, no ({len(jump_in)} jump days, mostly
overnight gaps that both intraday measures ignore by construction).

{md(agreement_small, 3)}

![Chart 5](../outputs/figures/chart5_estimators_with_jump_days.png)

Forecasting next-session 5-minute RV (mean QLIKE, lower is better; window $k$ sessions):

{md(k_table, 3)}

At $k=1$ GC corrected beats every other estimator (Diebold–Mariano, negative statistic = GC better):

{md(dm_k1, 3)}

**Q6 — $K_{{add}}$ out of sample, and $D$.** **Untested.** Both are 0 by sponsor instruction, and there were no chains.
Chart 7 can't be produced. The realised-payoff residuals below show where the skew terms would act.

**Q7 — distance from the pinned $\\lambda_0=120$.** The data would choose about **{key['Q7 mean corrected crossing rate (pin 120)']:.0f}**
(corrected), or {raw_rate_mean:.0f} raw. The gap is regime-dependent:
median observed/expected is 1.30 in the most volatile fifth of sessions and 0.29 in the calmest. It has two causes.
First, **{key['Q7 overnight share of close-to-close variance']:.0%} of 2025 close-to-close variance was overnight**, and
$b$ is calibrated to it while the counter can't see it. Second, the trailing window lags regime changes, most visibly
in the weeks after April. Measured against each session's own 5-minute RV ($120\\,RV_t/\\sigma^2_{{21d}}$), the corrected
count matches: mean {hl_rate.mean():.1f} against {rv_implied_mean:.1f}.

**Q8 — pricing.**

{md(dm_small, 3)}

90% and 50% central-interval coverage of the 16:00 price, set at the open:

{md(coverage, 3)}

* **Beats BS with 21-day realised vol** (pre-registered A9): {gc_mse:.2f} against {bs21_mse:.2f} (−{1 - gc_mse / bs21_mse:.0%}),
  $p={p3c['A9 p-value']:.3f}$, coverage {p3c['GC daily 90% coverage']:.1%}.
* **Ties BS with the previous session's 1-minute RV**: {gc_mse:.2f} against {prior_mse:.2f}, $p={dm.loc['BS realized prior day', 'p-value']:.2f}$.
* GC pinned at 120 ({pinned_mse:.3f}) prices like BS-21d ({bs21_mse:.3f}). **The gain is the daily $\\lambda_0$ level, not the
  Skellam shape.** The same-day oracle ({oracle_mse:.2f}) is the ceiling for a day-ahead intensity forecast.
* **Implied-vol baseline: not tested.** No VIX or chain data. Add `data/raw/vix_daily.csv` and the notebook includes it.

Pricing error by moneyness, out-of-the-money options at all six times (mean price − payoff in dollars, and GC's
error relative to the mean payoff):

{md(money_small, 3)}

GC daily is unbiased near the money within its confidence intervals. All flat-volatility models **underprice the put
wing** (−60% to −78% of the mean payoff from 1.5 to 3 s.d.), which is SPY's 2025 downside skew. This is the residual
$K_{{add,p}}$, $K_{{mult,p}}$ and $\\varphi$ exist to absorb.

![Chart 8](../outputs/figures/chart8_pricing_error_by_moneyness.png)

By time of day (mean error / mean payoff):

{md(time_small, 3)}

The early-afternoon overpricing comes from the calendar clock: the crossing profile puts most of the day's movement
in the first hour and the last half hour. A crossing clock built from earlier sessions only halves the 13:30 bias,
but it doesn't lower overall MSE.

ATM straddle at the open (the User Manual's 2025 test):

{md(straddle_small, 3)}

**Q9 — how much of the undercount is correctable.** In simulation, all of it: the ratio is a fixed function of
$\\rho$, and every $(\\sigma, b)$ cell lies within 0.026 of the curve. At SPY's operating point high-low sees
{key['Q9 high-low ratio at rho=0.555 (simulation)']:.0%} of crossings and closes {key['Q9 closes ratio at rho=0.555 (simulation)']:.0%}. On real bars
the closes/high-low ratio is a median {1 - key['Q9 real closes/high-low over simulated prediction (median)']:.0%} below the Brownian prediction,
and the two corrected rules differ by {abs(key['Q9 corrected closes rate / corrected high-low rate - 1']):.0%} in $N$, about 4% in
$\\sigma_{{gc}}$. That's the residual uncertainty in every downstream number. Pricing MSE is insensitive to it; the ATM straddle
bias isn't (−$0.25 uncorrected against −$0.11 corrected).

**Q10 — what is specific to SPY 2025.** Everything, in the roadmap's sense. Before any of it generalises, the next
round needs a second instrument (different microstructure, more frequent jumps), a second year, finer data to
measure the undercount directly, and option chains.

---

## 5. Parameter table, SPY 2025 (each figure from its inputs; per session in `outputs/part3/` and `data/processed/`)

{md(parameter_table, 3)}

---

## 6. Failure modes and open questions

1. **Overdispersed arrivals.** A single session-level $\\lambda$ understates how lumpy crossings are, which fattens
   the real tails beyond the Skellam's. That argues for a time-varying intensity: a crossing clock, or a Hawkes-type
   arrival model.
2. **Calibrating $b$ to close-to-close volatility.** It puts overnight variance (40% in 2025) into a barrier used only
   intraday. It's the main reason $N$ sits below 120, and it makes the pin's meaning regime-dependent.
3. **Lag after regime changes.** For weeks after April, $\\sigma_{{21d}}$ stayed inflated while counts collapsed to 5–30 a
   day. The daily $\\lambda_0$ adapts within one session; the 21-day pin doesn't.
4. **Flat $\\lambda(K)$ leaves a put skew in the residuals.** It's the obvious next calibration, and testable against
   realised payoffs before chains are available.
5. **Counter definition.** The roadmap code (rung, no hysteresis) and the derivation (re-centering) disagree. Production
   code should state which one it runs. Only the re-centering counter satisfies $\\sigma=b\\sqrt\\lambda$.
6. **Open:** does the gap between observed crossings and $\\lambda_0$ predict the next day beyond what realised vol
   already does? Here the two are level (0.63 against 0.62); a joint regression would answer it.

---

## 7. Appendix

* **Fixed-$b$ curve** (pooled 2025 $\\sigma_{{gc}}$ at a constant barrier): `outputs/part3/fixed_b_pooled_sigma.csv`.
  Per-session sweep: `outputs/part3/b_sweep_by_session.csv`.
* **Diagnostics:** Poisson dispersion, Crossing Efficiency, $\\varphi$ series, $x_{{net}}$ tails, forecast comparison, pricing
  grid (all 43,896 strike-time points × 8 models): `outputs/part3/`.
* **Simulation:** recovery test, undercount by $b$ and $\\sigma$, the $\\rho$ curve, out-of-sample correction check, and
  estimator noise: `outputs/part1/`.

Estimator noise at one session of noise-free simulated 1-minute data (s.d. of $\\hat\\sigma/\\sigma$):

{md(noise, 3)}

**Code references.** `src/gclib.py` holds every function, copied cell by cell into the notebooks. The roadmap's own
`count_crossings` and `barrier_width` are kept verbatim. `tests/test_gclib.py` has 22 tests, including the four §3.2
hand cases. The notebooks, one per roadmap stage: `week01_02` (Part 1), `week03_01` (download), `week03_04` (Part 2),
`week05_06`, `week07_08`, `week09_10` (Part 3) and `week11_12` (Part 4). Coding rules (one function per cell, no
nested calls) are checked by `tools/check_coding_rules.py`.
"""

os.makedirs(os.path.join(ROOT, "report"), exist_ok=True)
path = os.path.join(ROOT, "report", "REPORT.md")
with open(path, "w") as handle:
    handle.write(report)
print(f"wrote {path} ({len(report):,} characters)")
