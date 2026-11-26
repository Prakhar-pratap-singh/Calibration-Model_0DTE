# Acceptance criteria for Part 3 (fixed in Part 1, before any SPY data)

**Gamma Capture calibration, SPY 2025 · Lehigh MFE Fall 2026**

Written at the end of Part 1 (roadmap §1 deliverable 3, and §4.4 "decide these thresholds in Part 1 and hold to
them here"). This file is committed to git before the Part 2 cleaning notebook runs on the SPY data, so the
repository history shows the order. Part 4 reports against these criteria exactly as written.

Source: `notebooks/week01_02_part1_model_comparison.ipynb`, section 8.

These thresholds are fixed here and copied to `docs/acceptance_criteria.md`, which is committed to git before the Part 2 cleaning notebook runs, so the record shows they came first. Part 4 reports against them as written, including any that aren't met.

| # | Question | Pass | Fail / falsification |
|---|---|---|---|
| A1 | Recovery on simulated data (Q1) | Pooled $\sigma_{gc}$ from the true count within ±2% of input $\sigma$ in every cell with expected $N\ge30$; corrected minute-bar $\sigma_{gc}$ (primary rule) within ±3% for $\rho\in[0.2,1.5]$ | Either fails: estimator or code is wrong |
| A2 | Undercount correction (Q9) | Cells collapse onto one $\rho$ curve (largest gap ≤ 0.03) and the per-session s.d. of the primary ratio at $\rho=0.555$ is ≤ 0.10 | Otherwise counts are lower bounds everywhere |
| A3 | Stability of the calibrated $b$ (Q2) | Median elasticity $\lvert d\ln\sigma_{gc}/d\ln b\rvert$ at the calibrated $b$ ≤ 0.10 (stable); 0.10–0.25 reported as sensitive | > 0.25: steep (trigger 2) |
| A4 | Does $N$ add to $\sigma_{21d}$? (Q3, Q7) | Fewer than 80% of sessions have $N/\mathbb{E}[N]$ within ±10%; and $\log(N_t/\mathbb{E}N_t)$ has a positive Spearman correlation ($p<0.05$) with next session's $\log(RV/\sigma_{21d}^2)$ | ≥ 80% within ±10%: trigger 4 |
| A5 | Poisson and independence (Q4) | Seasonality-adjusted dispersion of $N^+$, $N^-$ in 30- and 60-minute windows ≤ 1.5; Crossing Efficiency $\mathbb{E}[x_{net}^2]/\mathbb{E}[N]$ in [0.80, 1.25] | Dispersion > 2.0 or CE outside [0.67, 1.5]: trigger 5 |
| A6 | Jump sample (Q5) | ≥ 10 jump days among the usable minute sessions | Fewer: the jump claim is untested (trigger 7) |
| A7 | Jump robustness (Q5) | GC's jump-day distortion vs bipower variation (median log ratio on jump days minus ordinary days) smaller in absolute value than both close-to-close and Parkinson | Otherwise the claim isn't supported |
| A8 | Forecasting (§3.5) | An estimator is "better" when its next-session QLIKE is lower with Diebold–Mariano $p<0.05$ (Newey-West, 5 lags) | Differences with $p\ge0.05$ are ties |
| A9 | Pricing vs BS realised vol (Q8) | GC daily has lower mean squared error to the realised payoff than BS with 21-day close-to-close vol (session-level DM $p<0.05$), and 90% central-interval coverage of the 16:00 price at the open within 85–95% | Can't beat BS-RV: trigger 6 |
| A10 | Pricing vs BS implied vol (Q8) | Same test against BS with prior-day VIX | Not tested if no implied-vol data |
| A11 | $K_{add}$ stability (Q6) | Not applicable: $K_{add}=0$ and $\varphi$ term $=0$ by sponsor instruction; no chain data | Reported as untested, not passed |

**Choices fixed now for Part 2 and 3**
* **Jump day** (fixed before any estimator is compared): $|\ln(C_t/C_{t-1})|\ge2.5\,\sigma_{21d,t}$ (trailing, known at the open) **or** an overnight gap $|\ln(O_t/C_{t-1})|\ge1.0\%$.
* **Counter and rule**: re-centering counter with high-low bracketing as primary; closes-only and the rung counter reported alongside.
* **Grid**: re-laid at each session open with that day's $b_t$, anchored on the previous session's mean price (§3.3 items 4 and 10). Live spot is kept separate for strike distance.
* **Session and $t$**: 09:30–15:59 ET (12:59 on half days), $t=$ bars$/390$.
* **Overnight gap**: excluded from $N$ for 0-DTE. A with-gap count is reported as the second treatment.
* **Dividends**: the four ex-dates are flagged. Close-to-close returns used for $\sigma_{21d}$ add back the dividend on the ex-date. Crossings are unaffected because the overnight gap isn't counted.
* **Daily $\lambda_0$ (sponsor instruction)**: $\lambda_{0,t}$ = the corrected crossing rate of the most recent usable session, rescaled to today's barrier by $\lambda=\sigma^2/b^2$: $\lambda_{0,t}=\hat\lambda_{t-1}\,(b_{t-1}/b_t)^2$. No same-day information. A same-day version is shown only as an oracle diagnostic.
* **Pricing test**: SPY-style \$1 strikes within ±\$15 of spot, out-of-the-money options plus the ATM straddle. Pricing times 09:30, 10:30, 12:00, 13:30, 15:00 and 15:30. Payoff from the 15:59 close. Half days excluded. PV $=1$.
