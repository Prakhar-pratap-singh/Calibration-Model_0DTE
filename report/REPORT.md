# Gamma Capture on SPY 2025 — calibration and test results

**Lehigh University MFE · Fall 2026 · Three-month plan to test Gamma Capture (sponsor: Louis Pellathy)**
Prepared by Prakhar Singh. Code, data and every number in this report: this repository (`notebooks/`, `outputs/`).

> **The question (roadmap):** does the crossing count produce a better volatility estimate and a better option price
> than the Black-Scholes baseline, and under what conditions does it fail?
>
> **Short answer.** As a volatility measure, yes. Built correctly (the re-centering counter, with a simulation-based
> minute-bar correction), the crossing count recovers known volatility, sits in a stable region of $b$, carries
> forward-looking information, and gives the best one- and five-session volatility forecasts of the seven estimators
> tested. As a 0-DTE pricer with the sponsor's flat $\lambda(K)=\lambda_{0,t}$, it **beats Black-Scholes with 21-day
> close-to-close volatility** (session MSE 2.39 against 2.92, $p=0.022$). It **ties**
> Black-Scholes fed the previous session's 1-minute realised volatility (2.39 against 2.47, $p=0.28$).
> It fails where its assumptions are thinnest. Crossing arrivals are 1.8–2.6× more variable than Poisson, the far tails
> are fatter than the Skellam, and realised payoffs show a put skew that a flat $\lambda(K)$ can't produce.

---

## 1. Results against the acceptance criteria (fixed in Part 1, before any SPY data)

Criteria: `docs/acceptance_criteria.md`, committed before the cleaning notebook first ran on the data (see the git
history). Reported as written, including those not met.

| criterion   | question                              | measured                                                                                      | verdict                                               |
|:------------|:--------------------------------------|:----------------------------------------------------------------------------------------------|:------------------------------------------------------|
| A1          | Recovery on simulated data (Q1)       | pooled within 0.92%; corrected high-low within 0.21%                                          | PASS                                                  |
| A2          | Undercount correction defensible (Q9) | cells off the rho curve by at most 0.019 (high-low), 0.026 (closes); s.d. at rho=0.555 0.035  | PASS                                                  |
| A3          | Calibrated b in a stable region (Q2)  | median abs. elasticity 0.063                                                                  | PASS (stable)                                         |
| A4          | N adds to sigma_21d (Q3, Q7)          | 6.2% of sessions within +/-10% of 120; Spearman with next session 0.63 (p=5.1e-28)            | PASS                                                  |
| A5          | Poisson and independence (Q4)         | adjusted dispersion up to 2.65; CE 1.15 (30 min), 1.17 (60 min), 1.49 (session)               | FAIL on dispersion; PASS on CE at 30/60 min           |
| A6          | Enough jump days (Q5)                 | 32 jump days in the minute sample                                                             | PASS                                                  |
| A7          | Jump robustness (Q5)                  | distortion GC -0.060, close-to-close +0.743, Parkinson -0.012                                 | FAIL as written (beats close-to-close, not Parkinson) |
| A8          | Forecasting (3.5)                     | GC corrected lowest QLIKE at k=1 and k=5; at k=1 significantly better than all 6 others: True | PASS (k = 1, 5); ties at k = 21                       |
| A9          | Pricing vs BS realised 21d (Q8)       | DM -2.29 (p=0.022); 90% coverage 88.1%                                                        | PASS                                                  |
| A10         | Pricing vs BS implied vol (Q8)        | no VIX or option-chain data                                                                   | NOT TESTED                                            |
| A11         | K_add stability (Q6)                  | K_add = 0 and phi term = 0 by sponsor instruction; no chains                                  | NOT APPLICABLE                                        |

### Falsification checks (§4.4)

| trigger                                                         | status                                      | evidence                                                            |
|:----------------------------------------------------------------|:--------------------------------------------|:--------------------------------------------------------------------|
| sigma_gc cannot recover a known sigma on clean simulated data   | not triggered                               | recovered within 0.92%                                              |
| calibrated b on a steep part of the sigma_gc vs b curve         | not triggered                               | median abs. elasticity 0.063                                        |
| K_add_c and K_add_p swing wildly session to session             | not applicable                              | fixed at 0 by sponsor instruction                                   |
| observed count sits at lambda_0 almost everywhere               | not triggered                               | only 6.2% within +/-10%                                             |
| directional counts strongly overdispersed or strongly dependent | TRIGGERED (overdispersion)                  | adjusted dispersion up to 2.65 > 2.0; CE 1.15-1.17 intraday is fine |
| pricer cannot beat Black-Scholes with realised volatility       | not triggered (vs 21d); tie vs prior-day RV | vs 21d p=0.022; vs prior-day 1-min RV p=0.28                        |
| jump-day sample too small to separate the estimators            | not triggered                               | 32 jump days                                                        |

---

## 2. Scope

* **One underlying, SPY.** Nothing here separates a property of the model from a property of SPY.
* **One year, 2025.** It contains a single violent regime (the April tariff shock, with daily realised vol up to
  100% annualised) and a calm second half. Conclusions about regime dependence rest on essentially one episode.
* **One-minute bars only, bid side.** The Dukascopy CFD export has no ask or mid, so the spread-flicker check (§2.1)
  couldn't be done. Minute bars hide crossings that reverse inside a bar. The size of that undercount is estimated
  in simulation, not measured, and its residual uncertainty (about 8% in $N$) is carried through.
* **240 of 250 sessions.** The export is missing 10 sessions (2025-01-15, 2025-01-31, 2025-02-28, 2025-03-31, 2025-04-30, 2025-06-30, 2025-07-31, 2025-09-30, 2025-10-31, 2025-12-31). The cause is the
  downloader's exclusive end date, which the fixed download notebook avoids.
* **No option chains and no implied volatility.** Every pricing result is against the realised 16:00 payoff.
  §3.6 and the implied-vol baseline are untested.
* **Sponsor instruction for this calibration:** $K_{add}=0$, $\varphi$ term $=0$, $\lambda(K)=\lambda_{0,t}$, recomputed daily.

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
−$0.05, so there's no CFD price offset. The jump-day list was fixed in Part 1: |close-to-close| ≥ 2.5 $\sigma_{21d}$
or |overnight gap| ≥ 1%. It gives 35 jump days in 2025, 32 of them in the minute sample.

**The crossing counter (§3.2), the key methodological finding.** The derivation $\lambda=\sigma^2/b^2$ (expected exit
time of a centred process), the User Manual ("the ladder then moves to center on the new price") and the research
paper ($b$ as half-width, Sinclair–Merrill first exits) all describe a **re-centering counter**. After touching level
$L$, the next crossing is at $L+b$ or below $L-b$. The roadmap's §3.2 code counts every rung change without hysteresis,
and Louis's Method 4 does the same. In simulation the rung count grows with sampling frequency (12× theory at 1 s,
1.6× at 1 min), halving $b$ only doubles it, and the $\sigma_{gc}$ built from it is off by 0.48–2.44× depending on $b$.
The re-centering counter recovers $\sigma$ (§4, Q1). It's the primary counter. Both are reported.

**Rule (§2.3) and correction (§1.7).** The primary rule is high-low bracketing (O→L→H→C for an up bar, O→H→L→C for
a down bar). Closes-only is reported alongside. The minute-bar undercount depends only on $\rho=\sigma_{1\min}/b$, and
the calibration pins $\rho\approx\sqrt{120/390}=0.555$. Counts are corrected by mapping the observed rate to the
true rate on the simulated curve.

|   rho |   true_n |   high_low_ratio |   high_low_ratio_sd |   closes_ratio |   closes_ratio_sd |
|------:|---------:|-----------------:|--------------------:|---------------:|------------------:|
| 0.25  |   25.525 |            0.963 |               0.053 |          0.769 |             0.097 |
| 0.4   |   64.233 |            0.937 |               0.041 |          0.67  |             0.074 |
| 0.555 |  119.192 |            0.922 |               0.035 |          0.608 |             0.058 |
| 0.8   |  250.142 |            0.885 |               0.031 |          0.513 |             0.045 |
| 1.2   |  560.967 |            0.809 |               0.026 |          0.417 |             0.029 |
| 2     | 1552.32  |            0.645 |               0.017 |          0.298 |             0.016 |

**Grid.** Re-laid each session open with that session's $b_t$, anchored on the previous session's mean price
(the previous day's $(H+L+C)/3$ for the 10 sessions after a missing one). Anchoring at the open instead changes $N$ by
+0.3% on average.

**Pricing (§3.7).** Louis's formula with $PV=1$ and $\mu^+=\mu^-=\lambda_{0,t}T/2$.
$\lambda_{0,t}=\hat\lambda_{t-1}(b_{t-1}/b_t)^2$ is the previous usable session's corrected rate, rescaled to today's
barrier, so it's known at the open. The pricing runs over 236 sessions × 6 times (09:30–15:30) × 31 strikes,
scored against the 16:00 payoff.

---

## 4. Answers to the ten questions (§4.1)

**Q1 — recovery on simulated data.** Yes. Over 500 simulated 1-second GBM sessions counted exactly, the pooled
$\sigma_{gc}$ is within **0.92%** of the input in every
$(\sigma, b)$ cell with at least 30 expected crossings. After the undercount correction, minute-bar $\sigma_{gc}$ is
within 0.2% (high-low) and 1% (closes) on fresh sessions. Per-session noise is Poisson, $1/(2\sqrt\lambda)$: 4.6% at
SPY's operating point, against 3.7% for 1-minute RV on noise-free data.

Pooled recovered / input $\sigma$ (rows $\sigma$, columns $b$ in $):

|   sigma |   0.25 |   0.5 |   0.75 |   1.0 |   1.5 |
|--------:|-------:|------:|-------:|------:|------:|
|    0.1  |  1.001 | 1.008 |  1.019 | 1.033 | 1.046 |
|    0.15 |  0.998 | 1.002 |  1.009 | 1.006 | 1.025 |
|    0.2  |  1     | 1.002 |  1.005 | 1.009 | 1.015 |
|    0.3  |  1     | 1.001 |  1.001 | 1.004 | 0.998 |
|    0.45 |  1     | 1.002 |  1     | 1.004 | 1.002 |

![Chart 1](../outputs/figures/chart1_recovery_sigma_gc_vs_input.png)

**Q2 — where the calibrated $b$ sits.** Median $0.48 (5th–95th percentile
$0.27–$1.40), against the roadmap's $0.74 reference.
The pooled full-year $\sigma$ gives $0.66: the trailing window spends most of the year below
the year-average $\sigma$. The calibrated range sits in the flat middle of the $\sigma_{gc}$–$b$ curve. The median
local elasticity is **0.063** (corrected high-low), inside the 0.10 "stable"
threshold.

| rule     |   corrected · median |   corrected · mean |   raw · median |   raw · mean |   corrected · median abs(e) |   raw · median abs(e) |
|:---------|---------------------:|-------------------:|---------------:|-------------:|----------------------------:|----------------------:|
| closes   |                0.034 |              0.033 |          0.192 |        0.186 |                       0.071 |                 0.2   |
| high_low |                0.01  |              0.01  |          0.053 |        0.045 |                       0.063 |                 0.087 |

![Chart 2](../outputs/figures/chart2_sigma_gc_vs_b_real_data.png)
![Chart 3](../outputs/figures/chart3_b_vs_sigma21_and_price.png)

**Q3 — divergence from the rate implied by $\sigma_{21d}$.** Large. The median session crosses at
**0.52** of the implied 120 (5th–95th percentile 0.12–2.28),
and only 6.2% of sessions are within ±10%. The divergence **carries information**:
Spearman **0.63** with the next session's $RV/\sigma^2_{21d}$, level with 5-minute RV
(0.62). 21 days is the most informative window:

|   window (days) |   median b |   median N |   mean corrected rate |   share within +/-10% of 120 |   Spearman with next-session RV |
|----------------:|-----------:|-----------:|----------------------:|-----------------------------:|--------------------------------:|
|              10 |      0.459 |       63.5 |               106.088 |                        0.104 |                           0.535 |
|              21 |      0.481 |       59   |                91.615 |                        0.062 |                           0.632 |
|              63 |      0.47  |       52   |                95.189 |                        0.075 |                           0.447 |

![Chart 4](../outputs/figures/chart4_implied_vs_observed_crossings.png)

**Q4 — independent Poisson up and down counts?** Partly.

|                 |   raw var/mean |   adjusted dispersion |   windows |
|:----------------|---------------:|----------------------:|----------:|
| 30 min · n_up   |          6.651 |                 1.806 |      3081 |
| 30 min · n_down |          7.667 |                 2.026 |      3081 |
| 30 min · n      |         13.168 |                 2.873 |      3081 |
| 60 min · n_up   |         10.915 |                 2.319 |      1659 |
| 60 min · n_down |         12.818 |                 2.649 |      1659 |
| 60 min · n      |         22.574 |                 4.029 |      1659 |

| horizon   |   windows |   Crossing Efficiency E[x^2]/E[N] |   corr(N+, N-) raw | corr of residuals given day x profile intensity   |
|:----------|----------:|----------------------------------:|-------------------:|:--------------------------------------------------|
| 30 min    |      2787 |                             1.154 |              0.841 | 0.533                                             |
| 60 min    |      1617 |                             1.169 |              0.905 | 0.645                                             |
| session   |       240 |                             1.488 |              0.973 | —                                                 |

Symmetry holds: up crossings are 49.8% of all crossings. Sequence independence holds
intraday, with Crossing Efficiency 1.15 at 30 minutes and 1.17
at 60. There's mild trend at the session level (1.49). **Poisson dispersion breaks**: up to
**2.65** after removing the day level and the time-of-day profile, because intensity clusters
inside the day. $x_{net}$ fits the Skellam in the body. In the far tails:

| central interval   |   nominal outside |   observed outside |   ratio |
|:-------------------|------------------:|-------------------:|--------:|
| 90.0%              |             0.1   |             0.0972 |  0.9715 |
| 98.0%              |             0.02  |             0.0203 |  1.0141 |
| 99.8%              |             0.002 |             0.0043 |  2.1263 |

![Chart 6](../outputs/figures/chart6_x_net_vs_skellam.png)

**Q5 — holding up through jumps.** Against close-to-close, yes. Against Parkinson, no (32 jump days, mostly
overnight gaps that both intraday measures ignore by construction).

|                |   ordinary: median log(s/s_BV) |   jump: median log(s/s_BV) |   distortion |   ordinary s.d. |
|:---------------|-------------------------------:|---------------------------:|-------------:|----------------:|
| GC corrected   |                          0.078 |                      0.018 |       -0.06  |           0.116 |
| GC raw         |                          0.051 |                     -0.027 |       -0.078 |           0.119 |
| close-to-close |                         -0.181 |                      0.563 |        0.743 |           1.141 |
| Parkinson      |                         -0.014 |                     -0.025 |       -0.012 |           0.25  |
| RV 1-min       |                          0.059 |                      0.04  |       -0.019 |           0.112 |
| RV 5-min       |                          0.015 |                      0.037 |        0.022 |           0.063 |

![Chart 5](../outputs/figures/chart5_estimators_with_jump_days.png)

Forecasting next-session 5-minute RV (mean QLIKE, lower is better; window $k$ sessions):

| estimator      |       1 |     5 |    21 |
|:---------------|--------:|------:|------:|
| GC corrected   |   0.331 | 0.41  | 0.556 |
| GC raw         |   0.344 | 0.428 | 0.581 |
| Parkinson      |   0.545 | 0.425 | 0.577 |
| RV 1-min       |   0.353 | 0.424 | 0.568 |
| RV 5-min       |   0.409 | 0.426 | 0.546 |
| bipower 5-min  |   0.453 | 0.439 | 0.556 |
| close-to-close | 100.084 | 0.532 | 0.561 |

At $k=1$ GC corrected beats every other estimator (Diebold–Mariano, negative statistic = GC better):

| estimator      | DM stat (GC - this)   | DM p-value   |
|:---------------|:----------------------|:-------------|
| GC corrected   | —                     | —            |
| GC raw         | -2.286                | 0.022        |
| Parkinson      | -4.008                | 0.0          |
| RV 1-min       | -2.741                | 0.006        |
| RV 5-min       | -3.346                | 0.001        |
| bipower 5-min  | -2.845                | 0.004        |
| close-to-close | -2.656                | 0.008        |

**Q6 — $K_{add}$ out of sample, and $D$.** **Untested.** Both are 0 by sponsor instruction, and there were no chains.
Chart 7 can't be produced. The realised-payoff residuals below show where the skew terms would act.

**Q7 — distance from the pinned $\lambda_0=120$.** The data would choose about **92**
(corrected), or 82 raw. The gap is regime-dependent:
median observed/expected is 1.30 in the most volatile fifth of sessions and 0.29 in the calmest. It has two causes.
First, **40% of 2025 close-to-close variance was overnight**, and
$b$ is calibrated to it while the counter can't see it. Second, the trailing window lags regime changes, most visibly
in the weeks after April. Measured against each session's own 5-minute RV ($120\,RV_t/\sigma^2_{21d}$), the corrected
count matches: mean 91.6 against 91.7.

**Q8 — pricing.**

| model                       |   mean session MSE | DM stat (GC daily - model)   | p-value   |
|:----------------------------|-------------------:|:-----------------------------|:----------|
| GC daily                    |              2.391 | —                            | —         |
| GC pinned 120               |              2.916 | -2.28                        | 0.023     |
| GC same-day (oracle)        |              2.214 | 1.302                        | 0.193     |
| BS realized 21d             |              2.917 | -2.287                       | 0.022     |
| BS realized prior day       |              2.474 | -1.07                        | 0.284     |
| GC daily, crossing clock    |              2.396 | -0.352                       | 0.725     |
| GC daily, uncorrected count |              2.396 | -0.282                       | 0.778     |

90% and 50% central-interval coverage of the 16:00 price, set at the open:

| model                 |   90% interval coverage |   50% interval coverage |   below 5th pct |   above 95th pct |
|:----------------------|------------------------:|------------------------:|----------------:|-----------------:|
| GC daily              |                   0.881 |                   0.475 |           0.072 |            0.047 |
| GC pinned 120         |                   0.945 |                   0.627 |           0.042 |            0.013 |
| GC same-day (oracle)  |                   0.898 |                   0.449 |           0.034 |            0.068 |
| BS realized 21d       |                   0.945 |                   0.627 |           0.042 |            0.013 |
| BS realized prior day |                   0.864 |                   0.47  |           0.085 |            0.051 |

* **Beats BS with 21-day realised vol** (pre-registered A9): 2.39 against 2.92 (−18%),
  $p=0.022$, coverage 88.1%.
* **Ties BS with the previous session's 1-minute RV**: 2.39 against 2.47, $p=0.28$.
* GC pinned at 120 (2.916) prices like BS-21d (2.917). **The gain is the daily $\lambda_0$ level, not the
  Skellam shape.** The same-day oracle (2.21) is the ceiling for a day-ahead intensity forecast.
* **Implied-vol baseline: not tested.** No VIX or chain data. Add `data/raw/vix_daily.csv` and the notebook includes it.

Pricing error by moneyness, out-of-the-money options at all six times (mean price − payoff in dollars, and GC's
error relative to the mean payoff):

| bucket     |   options |   mean payoff |   GC daily |   BS realized 21d |   BS realized prior day | GC daily (rel.)   |
|:-----------|----------:|--------------:|-----------:|------------------:|------------------------:|:------------------|
| put 3+     |      7597 |         0.018 |     -0.009 |            -0.01  |                  -0.007 | -0.468            |
| put 2-3    |      3952 |         0.046 |     -0.036 |            -0.042 |                  -0.033 | -0.78             |
| put 1.5-2  |      2289 |         0.102 |     -0.061 |            -0.055 |                  -0.058 | -0.605            |
| put 1-1.5  |      2483 |         0.212 |     -0.038 |             0.038 |                  -0.034 | -0.18             |
| put 0.5-1  |      2818 |         0.336 |     -0.012 |             0.239 |                  -0.013 | -0.035            |
| put 0-0.5  |      2827 |         0.797 |      0.109 |             0.552 |                   0.107 | 0.137             |
| call 0-0.5 |      2812 |         0.932 |      0.115 |             0.57  |                   0.116 | 0.124             |
| call 0.5-1 |      2820 |         0.349 |      0.095 |             0.357 |                   0.1   | 0.272             |
| call 1-1.5 |      2476 |         0.233 |      0.013 |             0.1   |                   0.022 | 0.057             |
| call 1.5-2 |      2305 |         0.117 |     -0.021 |            -0.01  |                  -0.014 | -0.18             |
| call 2-3   |      3955 |         0.006 |      0.008 |             0.003 |                   0.013 | 1.34              |
| call 3+    |      7562 |         0     |      0.002 |             0     |                   0.003 | —                 |

GC daily is unbiased near the money within its confidence intervals. All flat-volatility models **underprice the put
wing** (−60% to −78% of the mean payoff from 1.5 to 3 s.d.), which is SPY's 2025 downside skew. This is the residual
$K_{add,p}$, $K_{mult,p}$ and $\varphi$ exist to absorb.

![Chart 8](../outputs/figures/chart8_pricing_error_by_moneyness.png)

By time of day (mean error / mean payoff):

| time   |   GC daily |   GC daily, crossing clock |   BS realized 21d |   BS realized prior day |
|:-------|-----------:|---------------------------:|------------------:|------------------------:|
| 09:30  |     -0.106 |                     -0.106 |             0.557 |                  -0.082 |
| 10:30  |      0.01  |                     -0.102 |             0.765 |                   0.04  |
| 12:00  |      0.101 |                     -0.087 |             0.932 |                   0.136 |
| 13:30  |      0.643 |                      0.385 |             1.899 |                   0.711 |
| 15:00  |      0.256 |                      0.182 |             1.213 |                   0.336 |
| 15:30  |      0.023 |                      0.121 |             0.8   |                   0.094 |

The early-afternoon overpricing comes from the calendar clock: the crossing profile puts most of the day's movement
in the first hour and the last half hour. A crossing clock built from earlier sessions only halves the 13:30 bias,
but it doesn't lower overall MSE.

ATM straddle at the open (the User Manual's 2025 test):

| model                 |   mean price |   mean realised |   mean error |   MAE |   RMSE |
|:----------------------|-------------:|----------------:|-------------:|------:|-------:|
| GC daily              |        3.498 |           3.604 |       -0.105 | 2.208 |  3.879 |
| GC same-day (oracle)  |        3.484 |           3.604 |       -0.12  | 2.049 |  3.437 |
| BS realized 21d       |        4.785 |           3.604 |        1.181 | 3.058 |  4.999 |
| BS realized prior day |        3.493 |           3.604 |       -0.111 | 2.228 |  4.011 |

**Q9 — how much of the undercount is correctable.** In simulation, all of it: the ratio is a fixed function of
$\rho$, and every $(\sigma, b)$ cell lies within 0.026 of the curve. At SPY's operating point high-low sees
92% of crossings and closes 61%. On real bars
the closes/high-low ratio is a median 7% below the Brownian prediction,
and the two corrected rules differ by 8% in $N$, about 4% in
$\sigma_{gc}$. That's the residual uncertainty in every downstream number. Pricing MSE is insensitive to it; the ATM straddle
bias isn't (−$0.25 uncorrected against −$0.11 corrected).

**Q10 — what is specific to SPY 2025.** Everything, in the roadmap's sense. Before any of it generalises, the next
round needs a second instrument (different microstructure, more frequent jumps), a second year, finer data to
measure the undercount directly, and option chains.

---

## 5. Parameter table, SPY 2025 (each figure from its inputs; per session in `outputs/part3/` and `data/processed/`)

|                                                         |   count |    mean |     5% |     50% |     95% |    min |      max |
|:--------------------------------------------------------|--------:|--------:|-------:|--------:|--------:|-------:|---------:|
| b_t = sigma_21d x Close_{t-1} / sqrt(120) ($)           |     240 |   0.545 |  0.269 |   0.481 |   1.405 |  0.218 |    1.571 |
| sigma_21d, close-to-close (% per year)                  |     240 |  15.796 |  7.035 |  13.163 |  46.198 |  5.656 |   48.415 |
| N per session, re-centering high-low (raw)              |     240 |  82.112 | 13     |  59     | 241     |  5     |  800     |
| N per session, re-centering closes (raw)                |     240 |  49.338 |  9     |  39     | 130.3   |  5     |  357     |
| N per session, rung counter on closes (roadmap code)    |     240 | 124.858 | 52.95  | 112.5   | 247.05  | 26     |  506     |
| crossing rate, corrected (per session-day)              |     240 |  91.615 | 14.301 |  62.892 | 274.136 |  5.177 | 1142.14  |
| observed / expected (corrected / 120)                   |     240 |   0.763 |  0.119 |   0.524 |   2.284 |  0.043 |    9.518 |
| lambda_0,t used by the pricer (prior session, rescaled) |     239 |  85.656 | 15.024 |  62.556 | 245.563 |  4.98  |  629.562 |
| phi = N+ / N-, previous 5 sessions                      |     235 |   1.037 |  0.858 |   1.019 |   1.294 |  0.673 |    1.634 |
| sigma_gc corrected (% per year)                         |     240 |  11.45  |  4.776 |   9.362 |  22.201 |  3.408 |   72.383 |
| sigma_gc raw (% per year)                               |     240 |  10.99  |  4.699 |   9.07  |  20.758 |  3.363 |   64.567 |
| 5-minute RV (% per year)                                |     240 |  11.248 |  4.332 |   8.886 |  21.208 |  3.106 |  100.342 |

---

## 6. Failure modes and open questions

1. **Overdispersed arrivals.** A single session-level $\lambda$ understates how lumpy crossings are, which fattens
   the real tails beyond the Skellam's. That argues for a time-varying intensity: a crossing clock, or a Hawkes-type
   arrival model.
2. **Calibrating $b$ to close-to-close volatility.** It puts overnight variance (40% in 2025) into a barrier used only
   intraday. It's the main reason $N$ sits below 120, and it makes the pin's meaning regime-dependent.
3. **Lag after regime changes.** For weeks after April, $\sigma_{21d}$ stayed inflated while counts collapsed to 5–30 a
   day. The daily $\lambda_0$ adapts within one session; the 21-day pin doesn't.
4. **Flat $\lambda(K)$ leaves a put skew in the residuals.** It's the obvious next calibration, and testable against
   realised payoffs before chains are available.
5. **Counter definition.** The roadmap code (rung, no hysteresis) and the derivation (re-centering) disagree. Production
   code should state which one it runs. Only the re-centering counter satisfies $\sigma=b\sqrt\lambda$.
6. **Open:** does the gap between observed crossings and $\lambda_0$ predict the next day beyond what realised vol
   already does? Here the two are level (0.63 against 0.62); a joint regression would answer it.

---

## 7. Appendix

* **Fixed-$b$ curve** (pooled 2025 $\sigma_{gc}$ at a constant barrier): `outputs/part3/fixed_b_pooled_sigma.csv`.
  Per-session sweep: `outputs/part3/b_sweep_by_session.csv`.
* **Diagnostics:** Poisson dispersion, Crossing Efficiency, $\varphi$ series, $x_{net}$ tails, forecast comparison, pricing
  grid (all 43,896 strike-time points × 8 models): `outputs/part3/`.
* **Simulation:** recovery test, undercount by $b$ and $\sigma$, the $\rho$ curve, out-of-sample correction check, and
  estimator noise: `outputs/part1/`.

Estimator noise at one session of noise-free simulated 1-minute data (s.d. of $\hat\sigma/\sigma$):

| estimator                     |   mean_sigma_ratio |   sd_sigma_ratio |
|:------------------------------|-------------------:|-----------------:|
| rv_1min                       |              1     |            0.037 |
| rv_5min                       |              0.999 |            0.08  |
| bipower_5min                  |              0.993 |            0.093 |
| parkinson                     |              0.936 |            0.276 |
| open_close_sq                 |              0.775 |            0.586 |
| sigma_gc true count (b=$0.75) |              1.006 |            0.046 |

**Code references.** `src/gclib.py` holds every function, copied cell by cell into the notebooks. The roadmap's own
`count_crossings` and `barrier_width` are kept verbatim. `tests/test_gclib.py` has 22 tests, including the four §3.2
hand cases. The notebooks, one per roadmap stage: `week01_02` (Part 1), `week03_01` (download), `week03_04` (Part 2),
`week05_06`, `week07_08`, `week09_10` (Part 3) and `week11_12` (Part 4). Coding rules (one function per cell, no
nested calls) are checked by `tools/check_coding_rules.py`.
