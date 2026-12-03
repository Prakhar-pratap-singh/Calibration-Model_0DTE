# Gamma Capture calibration model: SPY 2025

**Lehigh University · M.S. in Financial Engineering · December 2026**
Author: Prakhar Singh · Sponsor: Louis Pellathy (Gamma Capture)

This repository calibrates the Gamma Capture model on one year of SPY one-minute bars (calendar 2025) and tests it
out of sample against Black–Scholes on 0-DTE options. It follows the sponsor's twelve-week plan, *Three Month Plan to
Test Gamma Capture*, one notebook per roadmap stage. All the code, the data, every result table and chart, the paper
and the slide deck are in this repository, and every number in the paper traces to a file in `outputs/`.

**Sponsor instruction for this calibration.** In $`\lambda(K)=\lambda_0+K_{add}+n\varphi`$, set $`K_{add}=0`$ and the
$`\varphi`$ term to 0. Then $`\lambda(K)=\lambda_{0,t}`$ is a daily calculation that differs each day: the previous
session's corrected crossing rate, rescaled to today's barrier.

| | |
|---|---|
| Paper (PDF) | [`paper/gamma_capture_spy2025.pdf`](paper/gamma_capture_spy2025.pdf), with the LaTeX source and figures in [`paper/`](paper/). The full text is also below. |
| Notebooks | [`notebooks/`](notebooks/), weeks 1–12, outputs saved |
| Results | [`outputs/`](outputs/): every table and chart the notebooks produce |
| Progress by week | [`progress/GC_Project_Progress.xlsx`](progress/GC_Project_Progress.xlsx) |
| Full report | [`report/REPORT.md`](report/REPORT.md) |
| Slides | [`slides/`](slides/): the 10-slide deck's source, charts and speaker notes |

## Headline results

| | Result |
|---|---|
| Counter | The roadmap's §3.2 code (rung changes, no hysteresis) doesn't satisfy $`\sigma=b\sqrt{\lambda}`$. The **re-centering counter** that the derivation and the User Manual describe does. |
| Recovery | $`\sigma_{gc}`$ recovers a known volatility within 0.92% on simulated data, and within 0.2% on minute bars after the undercount correction. |
| $`N`$ vs $`\lambda_0=120`$ | The median session crosses at 0.52 of 120. 40% of 2025 close-to-close variance was overnight, which the intraday count can't see. The gap still predicts next-session volatility (Spearman 0.63). |
| Forecasting | Best one- and five-session volatility forecast of seven estimators (QLIKE, Diebold–Mariano). |
| 0-DTE pricing | Beats Black–Scholes with 21-day realized vol (session MSE 2.39 against 2.92, $`p=0.022`$). Ties Black–Scholes with the previous session's 1-minute RV ($`p=0.28`$). |
| Where it breaks | Crossing arrivals are 1.8–2.6× more variable than Poisson, tails are fatter than the Skellam, and realized payoffs carry a put skew that a flat $`\lambda(K)`$ can't produce. |
| Scorecard | 7 of 11 pre-registered criteria pass, 1 is mixed, 1 fails (A7, robustness to jumps), and 2 could not be tested without option chains. |

---

## The paper

**Counting Barrier Crossings: A Calibration and Out-of-Sample Test of the Gamma Capture Model against Black–Scholes on
SPY 0-DTE Options**
Prakhar Singh, Lehigh University, M.S. in Financial Engineering, December 2026 · [PDF](paper/gamma_capture_spy2025.pdf)

### Abstract

Gamma Capture (GC) prices options by counting how often the underlying crosses barriers of a fixed width $`b`$, in place of assuming a continuous diffusion with a volatility $`\sigma`$ implied from the option prices themselves. I calibrate and test the model on one year of one-minute SPY bars (calendar 2025, 240 sessions, 93,060 bars), following a twelve-week roadmap whose acceptance criteria I fixed before touching the data. I report four results. First, the bridge $`\lambda=\sigma^2/b^2`$ holds only for a *re-centering* (first-exit) counter; the simpler rung-change counter does not recover volatility. With the right counter, $`\sigma_{gc}`$ recovers a known $`\sigma`$ within 0.92% on simulated paths. Second, the minute-bar undercount depends on a single ratio $`\rho=\sigma_{1\min}/b`$, which the calibration pins near 0.555, so it can be corrected. Third, on SPY the crossing count gives the best one- and five-session volatility forecasts among seven estimators. Fourth, as a 0-DTE pricer with the sponsor’s flat intensity $`\lambda(K)=\lambda_{0,t}`$, GC beats Black–Scholes with 21-day realized volatility (session MSE 2.39 against 2.92, $`p=0.022`$) and ties Black–Scholes fed the previous session’s one-minute realized volatility ($`p=0.28`$). The model fails where its assumptions are thinnest: crossing arrivals are 1.8–2.6 times more dispersed than Poisson, the far tails are fatter than the Skellam, and realized payoffs carry a put skew that a flat $`\lambda(K)`$ cannot produce.

### 1. Introduction

The Black–Scholes model (Black and Scholes, 1973; Merton, 1973) needs one number that cannot be observed, the volatility $`\sigma`$. In practice it is backed out of the option prices the model is supposed to explain. Gamma Capture, proposed by Pellathy (2026a, 2026b), removes that circularity. It lays a ladder of price levels $`b`$ dollars apart, counts how many times the price moves from one level to the next, and builds both the volatility estimate and the option price from that count:

```math
\sigma_{gc}\;=\; \frac{b\,\sqrt{N/t}\,\sqrt{\text{Years}}}{S}, \qquad \lambda \;=\; \frac{\sigma_\$^2}{b^2}. \tag{1}
```

Here $`N`$ is the number of crossings in a window of $`t`$ session-days, $`\lambda`$ is the crossing intensity per session-day and $`\sigma_\$`$ is the dollar volatility per session-day. Every input is observable before the option trades.

The study follows the sponsor’s twelve-week test plan, which I refer to as the roadmap, on one underlying (SPY), one sampling interval (one minute) and one year (2025). It has four parts: theory and simulation, data, estimation, and reporting. Three choices shaped the work. (i) I wrote eleven acceptance criteria at the end of Part 1 and committed them to the repository before the cleaning code first ran on SPY data, so a pass or a fail could not be decided after the fact. (ii) Wherever the roadmap asked me to choose between two rules, I ran both and reported the difference. (iii) For this calibration the sponsor’s instruction was to set $`K_{add}=0`$ and the $`\varphi`$ term to zero, so the strike-dependent intensity collapses to a daily level, $`\lambda(K)=\lambda_{0,t}`$. The pricing test below is therefore a test of the *level* of the crossing intensity, not of the skew terms.

My contributions are these. I show which of two natural crossing counters the theory actually describes, and that the difference is large. I derive a correction for the crossings that one-minute bars hide and show it reduces to a one-parameter curve. I document how the calibration behaves through a year that contains a volatility shock. And I run the first out-of-sample comparison of the GC pricer against Black–Scholes on realized 0-DTE payoffs, including the cases where GC does not win.

### 2. Theory

#### 2.1 The two models

Black–Scholes assumes a geometric Brownian motion with constant $`\sigma`$, so the terminal price is log-normal: $`S_T=S\exp(-\tfrac12\sigma^2T+\sigma W_T)`$. GC assumes the price moves in steps of one barrier width. Up-crossings $`U`$ and down-crossings $`D`$ are independent Poisson counts, so the net move $`x_{net}=U-D`$ follows a Skellam (1946) distribution and the terminal price sits on a lattice, $`S_T=S+b\,x_{net}`$. The pricing formula, in the sponsor’s form, is

```math
C=PV\sum_{i}\max\!\big[(S+b\,x_i)-K,\,0\big]\,P_{\text{Skellam}}(x_i;\mu^+,\mu^-),\qquad \mu^+=\mu^-=\tfrac12\lambda(K)\,T, \tag{2}
```

and likewise for the put, with $`PV=1`$ for a same-day expiry. In general $`\lambda(K)=\lambda_0+K_{add}+n\varphi`$ above the money and $`\lambda_0+K_{add}+n/\varphi`$ below it, where $`n`$ counts barriers from the money and $`\varphi=N^+/N^-`$. With the sponsor’s instruction, $`\lambda(K)=\lambda_{0,t}`$ at every strike. Table 1 sets the two models side by side.

**Table 1.** Structural comparison of the two models as tested here.

|                        | Black–Scholes                                  | Gamma Capture                                               |
|:-----------------------|:-----------------------------------------------|:------------------------------------------------------------|
| Price process          | Continuous GBM, constant $`\sigma`$            | Discrete crossings of barriers of width $`b`$               |
| Terminal law           | Log-normal                                     | Skellam on a lattice, $`S+b\,x_{net}`$                      |
| Volatility input       | $`\sigma`$ from returns or implied from prices | Crossing count $`N`$ over a window $`t`$                    |
| Where inputs come from | Often the prices being explained               | $`\lambda_0`$ pinned, $`b`$ from trailing 21-day volatility |
| Strike dependence      | None; the smile is fitted afterwards           | $`\lambda(K)`$; flat in this study by instruction           |
| Jumps                  | Violate the assumptions                        | Counted as several crossings                                |

#### 2.2 The bridge $`\lambda=\sigma^2/b^2`$ and the counter it implies

Take an arithmetic Brownian motion with dollar volatility $`\sigma_\$`$, started on a level $`L`$, and let $`\tau`$ be the first time it is a full barrier away. The expected exit time $`u(x)=\mathbb{E}_x[\tau]`$ solves $`\tfrac12\sigma_\$^2u''=-1`$ with $`u(L\pm b)=0`$, which gives $`u(x)=\big(b^2-(x-L)^2\big)/\sigma_\$^2`$ and so $`\mathbb{E}[\tau]=b^2/\sigma_\$^2`$. If the band re-centers on the level just reached, crossings form a renewal process with rate $`\lambda=1/\mathbb{E}[\tau]=\sigma_\$^2/b^2`$, which is equation (1). Halving $`b`$ should therefore quadruple the count.

The derivation fixes what a “crossing” is. It is an exit from a band centered on the *last level touched*: after touching $`L`$, the next crossing is at $`L+b`$ or $`L-b`$, and passing back through $`L`$ itself is not one. I call this the *re-centering counter*. The sponsor’s User Manual describes the same thing (“the ladder then moves to center on the new price”). The code in the roadmap, however, counts every change of rung, with no memory of the last level. I call that the *rung counter*. A price that flickers around a single level generates rung changes without going anywhere, so on a continuous path the rung count is infinite, and on sampled data it grows with the sampling frequency. Section 3 measures the difference.

#### 2.3 Calibrating $`b`$, and a worked example

The barrier width is set from data known at the open:

```math
b_t=\frac{\sigma_{21d,t}\;C_{t-1}}{\sqrt{\lambda_0}},\qquad \lambda_0=120, \tag{3}
```

where $`\sigma_{21d,t}`$ is the standard deviation of the last 21 close-to-close log returns and $`C_{t-1}`$ the previous close. Substituting into (1) gives $`\lambda=\lambda_0\,(\sigma_{\text{realized}}/\sigma_{21d})^2`$. The count should be 120 when today’s volatility equals its trailing estimate, and the ratio $`N/120`$ measures how much faster or slower the market is moving. This is the model’s core output.

*Worked example, 3 June 2025.* The trailing volatility is $`\sigma_{21d}=1.036\%`$ per day and the previous close is \$592.71, so $`b=0.01036\times592.71/\sqrt{120}=\$0.560`$. That session produced $`N=29`$ crossings (18 up, 11 down), or 30.4 after the correction of Section 3. The crossing volatility is $`\sigma_{gc}=0.560\sqrt{30.4}\sqrt{252}/592.71=8.3\%`$, against a trailing 16.4%: the market was moving at $`\sqrt{30.4/120}=0.50`$ of its trailing pace. The session’s five-minute realized volatility was 6.0%, which agrees in direction.

One consequence matters for minute data. Under (3) the ratio of one-minute movement to the barrier is $`\rho=\sigma_{1\min}/b=\sqrt{\lambda/390}\approx\sqrt{120/390}=0.555`$, whatever the price or volatility level. The calibration fixes the operating point of the counter.

#### 2.4 What the Skellam shape adds when variances match

Before using real prices I compared the two pricers with matched variance, $`b^2\lambda T=\sigma_\$^2T`$, at $`S=\$600`$ and $`\sigma=15\%`$ (Figure 1). Near the money they agree within two cents. The Skellam has excess kurtosis $`1/(\lambda T)`$, so its wings are worth more as expiry approaches: about twice the Black–Scholes value three standard deviations out with 30 minutes left. As $`b\to0`$ the GC price converges to the arithmetic (Bachelier, 1900) price, within \$0.0001 at $`b=\$0.10`$, which confirms the parameter mapping. What remains between GC and Black–Scholes at small $`b`$ is the log-normal against arithmetic difference, under one cent for a same-day option. With flat $`\lambda(K)`$, then, any pricing advantage on real data must come mainly from the level of $`\lambda_{0,t}`$.

![Figure 1](paper/figures/fig02_skellam_vs_bs.png)

**Figure 1.** Skellam (GC) against Black–Scholes with matched variance, $`S=\$600`$, $`\sigma=15\%`$. (a) Price gap for out-of-the-money options at $`b=\$0.74`$. (b) Ratio of prices by moneyness. (c) Largest gap across strikes as $`b`$ shrinks: GC converges to the Bachelier price.

### 3. Simulation evidence

I simulated 500 sessions of driftless GBM at one-second steps, for $`\sigma\in\{10,15,20,30,45\}\%`$ and $`b\in\{0.25,\dots,1.50\}`$ dollars. The “true” count is the re-centering counter on the continuous path: every one-second step is also tested with the exact Brownian-bridge probability that it touched a barrier and returned, so no crossing hides inside a step. Each path is then aggregated into one-minute OHLC bars and counted again under two rules: *closes only*, and *high-low bracketing* (each bar read as O–L–H–C if it closed up, O–H–L–C otherwise).

**Recovery.** With the true count, the pooled $`\sigma_{gc}`$ is within 0.92% of the input in every cell with at least 30 expected crossings (Figure 2a). Cells with very few crossings run slightly high because the first crossing of a session is a first passage to the nearer of two levels, which adds about $`5/6`$ of a crossing; at SPY’s 120 a day that is 0.7%. Per-session noise is the Poisson value $`1/(2\sqrt{\lambda})`$, 4.6% at SPY’s operating point, against 3.7% for one-minute realized variance on the same noise-free paths and 28% for the Parkinson (1980) estimator.

**The two counters.** Table 2 shows that the rung counter is a different object. Its count depends on how often the price is sampled, halving $`b`$ only doubles it, and the $`\sigma_{gc}`$ built from it is wrong by a factor between 0.48 and 2.44 depending on $`b`$. I therefore use the re-centering counter as primary and report the rung counter alongside it. On real bars the gap is just as large: the median SPY session has 59 re-centering crossings and 335 rung changes under high-low bracketing. The rung count on closes has a median of 112, close to 120 by coincidence, which may be why it has looked consistent with the pin.

**Table 2.** The two crossing counters in simulation. Theory is $`\sigma_\$^2/b^2`$.

|                                                       |    Re-centering counter    | Rung counter (roadmap code) |
|:------------------------------------------------------|:--------------------------:|:---------------------------:|
| Halving $`b`$ multiplies the count by                 |   3.97–3.99 (theory: 4)    |             2.0             |
| Count / theory at 1-second sampling                   |            0.94            |            12.0             |
| Count / theory at 1-minute sampling                   |            0.64            |             1.6             |
| $`\sigma_{gc}`$ / input on 1-minute closes, all cells | within 1% after correction |        0.48 to 2.44         |

**The minute-bar undercount.** One-minute bars hide crossings that reverse inside a bar. The observed-to-true ratio is not constant in $`b`$ or in $`\sigma`$ (Figure 2b), but Brownian motion is scale-free, so it can depend on them only through $`\rho`$. Figure 2c confirms it: all 25 cells lie on one curve, within 0.019 for high-low and 0.026 for closes. At the operating point $`\rho=0.555`$, high-low bracketing sees 92% of the true crossings (session s.d. 0.035) and closes-only sees 61% (s.d. 0.058). The effect is the counting analog of the continuity correction for discretely monitored barriers (Broadie et al., 1997). I adopt high-low bracketing as the primary rule and correct counts by mapping the observed rate to the true rate on this curve. On fresh simulated sessions at volatilities off the grid, the corrected $`\sigma_{gc}`$ recovers the input within 0.2%. The correction assumes Brownian motion inside each minute, which real data need not obey, so I report raw and corrected figures together throughout.

![Figure 2](paper/figures/fig01_simulation.png)

**Figure 2.** Simulation. (a) Error of $`\sigma_{gc}`$ from the exact count, by input $`\sigma`$ and barrier width. (b) Share of true crossings that high-low bracketing finds on one-minute bars. (c) The same shares plotted against $`\rho=\sigma_{1\min}/b`$ collapse onto one curve per rule (points: the 25 cells; lines: a dense grid; bands: $`\pm1`$ session s.d.). The dotted line is SPY’s operating point, $`\rho=\sqrt{120/390}`$.

### 4. Data and pre-registered criteria

The minute data are Dukascopy bars for the SPY CFD, bid side, for calendar 2025: 476,459 rows, forward-filled at every minute of every day. I parse timestamps with their UTC offsets and convert to US/Eastern; price movement starts at 09:30 and ends at 15:59 in every session, including the weeks of both daylight-saving switches. A session check against the NYSE calendar finds 237 full sessions of 390 bars and three half days of 210 bars. Ten sessions are missing (15 January and the last trading day of nine months). The cause is that the download tool treats its end date as exclusive and the year had been pulled in monthly pieces; I fixed the downloader, but the ten sessions stay excluded here. The feed never moves outside regular hours, so pre- and post-market bars drop out by themselves. Daily closes come from a complete Dukascopy daily file starting October 2024, so every trailing window is warm on 2 January. Close-to-close returns add back the dividend on the four ex-dates. A check against listed SPY closes for 64 sessions gives a median gap of $`-\$0.05`$, so the CFD carries no price offset. Figure 3 shows the year: a violent April, when daily realized volatility reached 100% annualized, and a calm second half.

Jump days were defined before any estimator was compared: $`|\ln C_t/C_{t-1}|\ge2.5\,\sigma_{21d}`$ or an overnight gap of at least 1%. The rule gives 35 jump days in 2025, 32 of them in the minute sample.

The acceptance criteria, A1–A11, were also fixed in advance. They cover recovery (A1), the undercount correction (A2), stability of the calibrated $`b`$ (A3), information in $`N`$ beyond $`\sigma_{21d}`$ (A4), the Poisson and independence assumptions (A5), the jump claim (A6–A7), forecasting (A8), pricing against Black–Scholes with realized volatility (A9) and with implied volatility (A10), and stability of the skew terms (A11). Section 9 reports against them as written.

![Figure 3](paper/figures/fig03_data.png)

**Figure 3.** The sample. (a) SPY daily close (Dukascopy bid) with the jump days marked. (b) Daily five-minute realized volatility, its 21-session mean, and the trailing 21-day close-to-close volatility that sets the barrier.

### 5. Calibration results

#### 5.1 The barrier and the count through the year

Figure 4 shows the calibration day by day. The barrier $`b_t`$ has a median of \$0.48 and ranges from \$0.22 to \$1.57; it follows $`\sigma_{21d}`$, tripling in April and decaying by June. The roadmap’s reference value of \$0.74 is closer to what a full-year $`\sigma`$ would give (\$0.66) than to the typical session’s barrier, because a trailing window sits below the year-average volatility most of the time. The barrier is never narrower than 22 ticks, so the counter is never measuring the price grid.

The observed count is far from the pin. The median session crosses at 0.52 of the implied 120 (5th to 95th percentile 0.12 to 2.28), and only 6.2% of sessions fall within $`\pm10\%`$ of it. Two causes account for this. First, 40% of SPY’s close-to-close variance in 2025 occurred overnight. The barrier is calibrated to close-to-close volatility, but the counter only sees the session, so even a perfect intraday count would average about $`120\times0.6`$. Second, the trailing window lags a regime change. After April, $`\sigma_{21d}`$ stayed inflated for weeks while the market calmed, and counts fell to between 5 and 30 a day (Figure 4b,c). Measured against each session’s own realized variance, $`120\,RV_t/\sigma_{21d}^2`$, the corrected count lines up: the means are 91.6 and 91.7. The counter measures intraday variance correctly; the shortfall from 120 comes from the calibration’s input. Table 3 gives the calibration by quarter.

![Figure 4](paper/figures/fig04_calibration_over_time.png)

**Figure 4.** Calibration over time. (a) The barrier width set each morning. (b) Crossings per session on that grid, raw and corrected, against the pinned $`\lambda_0=120`$ (log scale). (c) Rolling median of the observed-to-expected ratio, and of the same ratio implied by five-minute realized variance. Both sit near 0.6 in normal conditions and collapse after the April shock.

**Table 3.** Calibration by quarter, SPY 2025 (medians across sessions; rates are corrected crossings per session-day).

| Quarter | Sessions | $`b_t`$ (\$) | Raw $`N`$ | Rate | Rate$`/120`$ | $`\sigma_{21d}`$ (%) | $`\sigma_{gc}`$ (%) |
|:--------|:--------:|:------------:|:---------:|:----:|:------------:|:--------------------:|:-------------------:|
| Q1      |    56    |     0.50     |   70.0    | 74.6 |     0.62     |         14.6         |        12.4         |
| Q2      |    60    |     0.65     |   31.5    | 33.2 |     0.28     |         20.1         |        12.8         |
| Q3      |    62    |     0.35     |   56.0    | 59.6 |     0.50     |         9.7          |         6.4         |
| Q4      |    62    |     0.50     |   72.5    | 77.3 |     0.64     |         13.0         |         9.0         |
| Year    |   240    |     0.48     |   59.0    | 62.9 |     0.52     |         13.2         |         9.4         |

#### 5.2 Does the gap from 120 carry information?

If the count simply returned $`\sigma_{21d}`$, the model would add nothing. It does not: $`\log(N_t/120)`$ has a Spearman correlation of 0.63 ($`p<10^{-27}`$) with the next session’s $`RV/\sigma_{21d}^2`$. The same statistic built from five-minute realized variance scores 0.62, so the count is as informative as the best returns-based measure, not more. Among trailing windows of 10, 21 and 63 days for $`b`$, 21 days gives the most informative count (0.63, against 0.53 and 0.45).

#### 5.3 A heat map of when crossings happen

Figure 5 breaks the count down by month and by half-hour. Two patterns stand out. Across months, the calibration is close to its expectation in March, October and November and far below it in May, when the trailing window was still carrying April. Within the day, the first half-hour holds 17% of the day’s crossings and the slot starting at 15:00 holds 4.5%, against 7.7% under a flat clock. Intensity is front-loaded and picks up again into the close. This matters for pricing, because equation (2) measures time to expiry by the calendar.

![Figure 5](paper/figures/fig05_heatmap_month_slot.png)

**Figure 5.** (a) Mean crossings in each half-hour slot, by month, as a multiple of the calibrated expectation of $`120/13`$ per slot (blue: below; red: above). (b) Average share of a day’s crossings in each slot against a flat clock.

#### 5.4 Is the calibrated $`b`$ in a stable region?

The estimate $`\sigma_{gc}`$ should not depend on $`b`$. Figure 6 checks this two ways. On a fixed grid held all year, the pooled corrected $`\sigma_{gc}`$ rises slowly from 11% at $`b=\$0.10`$ to 16% at \$3.00; over the calibrated range of \$0.27 to \$1.40 it is flat at 13.6–14.6%, against a pooled five-minute realized volatility of 14.8%. Recounting each session at multiples of its own $`b_t`$ gives a median local elasticity $`|d\ln\sigma_{gc}/d\ln b|`$ of 0.063 for the corrected high-low rule, inside the 0.10 threshold I set for “stable”. Raw closes-only counts are not stable (0.20), which is the undercount at work. On real bars the closes-to-high-low ratio is a median 7% below what Brownian motion inside the minute predicts, and the two corrected rules differ by 8% in $`N`$, about 4% in $`\sigma_{gc}`$. I carry that as the residual uncertainty of the correction.

![Figure 6](paper/figures/fig06_sigma_vs_b.png)

**Figure 6.** $`\sigma_{gc}`$ against the barrier width on SPY 2025. (a) Pooled estimate on a fixed grid, with the calibrated range shaded. (b) Each session recounted at multiples $`m`$ of its own $`b_t`$. The corrected high-low rule is nearly flat through $`m=1`$.

### 6. Do the Skellam assumptions hold?

The pricer assumes independent Poisson up and down counts. I tested this on 3,081 thirty-minute and 1,659 sixty-minute windows (Figure 7).

*Symmetry holds.* Of 19,707 crossings, 49.8% were up (binomial $`p=0.65`$). The five-session ratio $`\varphi=N^+/N^-`$, lagged so it is known at the open, has a median of 1.02 and is never non-positive. I verified the lag: lagged $`\varphi`$ has no relation to the day’s direction (Spearman $`-0.01`$), while a same-day $`\varphi`$ would be mechanically tied to it (0.85).

*Sequence independence mostly holds.* Under independent Poissons, $`\mathbb{E}[x_{net}^2]=\mathbb{E}[N]`$ whatever the intensity does, so the ratio (the manual’s Crossing Efficiency) should be 1. It is 1.15 at 30 minutes and 1.17 at 60 minutes, inside my band of 0.80–1.25, and 1.49 over a session, which indicates mild trending within the day.

*Poisson dispersion fails.* After removing each day’s level and the time-of-day profile, directional counts are still 1.8 to 2.6 times as variable as a Poisson count. This crosses the falsification line I set at 2.0. Intensity clusters inside the day: bursts of activity lift both directions together. The consequence shows in the tails of $`x_{net}`$. The body fits well (9.7% of windows outside the fitted 90% interval, 2.0% outside the 98% interval), but 0.43% fall outside the 99.8% interval, twice the nominal rate, and the excess grows beyond three standard deviations. A single $`\lambda`$ for a whole session understates how lumpy the arrivals are.

![Figure 7](paper/figures/fig07_skellam_fit.png)

**Figure 7.** Testing the Skellam on 30-minute windows. (a) Probability integral transform of $`x_{net}`$ under the fitted Skellam; uniform if the model is right. (b) Tail probabilities, data against model. (c) Variance-to-mean ratio of directional counts after removing the day level and intraday profile.

### 7. The crossing count as a volatility estimator

I compared seven daily variance estimators on the same 240 sessions: $`\sigma_{gc}`$ corrected and raw, close-to-close, Parkinson, one- and five-minute realized variance (Andersen et al., 2003), and bipower variation (Barndorff-Nielsen and Shephard, 2004), which is robust to jumps and serves as the reference.

**Agreement and jumps.** On ordinary days the intraday estimators agree within a few percent, and $`\sigma_{gc}`$ is as precise as one-minute realized variance (s.d. of the log ratio to bipower 0.116 against 0.112). On jump days close-to-close breaks down, with a distortion of $`+0.74`$ in log terms against $`-0.06`$ for $`\sigma_{gc}`$ (Figure 8a). So the claim that the crossing count holds up through jumps is supported against close-to-close. It is not supported against Parkinson, whose distortion is $`-0.01`$: most 2025 jump days were overnight gaps, which every intraday measure ignores by construction. My criterion required beating both, so A7 fails as written.

**Forecasting.** Forecasting next-session realized variance is a fairer test than mutual agreement. I scored each estimator’s trailing $`k`$-session average with the QLIKE loss, which is robust to noise in the target (Patton, 2011), and compared losses with Diebold and Mariano (1995) tests using Newey and West (1987) standard errors. The corrected $`\sigma_{gc}`$ has the lowest loss of all seven at $`k=1`$ and $`k=5`$ (Figure 8b). At $`k=1`$ it beats every other estimator significantly, including one- and five-minute realized variance (Figure 9a); at $`k=21`$ nothing can be told apart. The corrected count also beats the raw count ($`p=0.02`$), so the simulation-based correction earns its place. This is the study’s strongest result in favor of the crossing count.

![Figure 8](paper/figures/fig08_estimators.png)

**Figure 8.** (a) Three estimators on a common five-session window, with jump days shaded. (b) Mean QLIKE loss when forecasting next-session five-minute realized variance from a trailing $`k`$-session average. Close-to-close is omitted: its $`k=1`$ loss is off the scale.

![Figure 9](paper/figures/fig09_comparison_maps.png)

**Figure 9.** Comparison maps of Diebold–Mariano statistics, row against column. Red means the row model has the lower loss; a star marks $`|t|>1.96`$. (a) Volatility forecasts at $`k=1`$. (b) 0-DTE pricing, session mean squared error.

### 8. The 0-DTE pricing test

#### 8.1 Design

Option chains for 2025 were not available, so every model is scored against the *realized payoff* at the 16:00 close, the same yardstick as the sponsor’s own calibration. I priced on 236 sessions (full sessions with a prior session to forecast from), at six times from 09:30 to 15:30, on 31 one-dollar strikes around spot: 43,896 out-of-the-money prices per model. The models are:

- **GC daily**, the sponsor’s specification: equation (2) with $`\lambda_{0,t}=\hat\lambda_{t-1}\,(b_{t-1}/b_t)^2`$, the previous session’s corrected crossing rate rescaled to today’s barrier. Nothing from session $`t`$ enters.

- **GC pinned**, with $`\lambda=120`$; its variance equals $`\sigma_{21d}^2`$ by construction.

- **GC oracle**, with the session’s own count: a ceiling that uses the future, shown for diagnosis only.

- **BS, 21-day RV**: Black–Scholes with $`\sigma_{21d}`$, the pre-registered baseline.

- **BS, prior-day RV**: Black–Scholes with the previous session’s one-minute realized volatility, which uses the same information window as GC daily.

*Worked example, continued.* On 3 June 2025 the previous session had a corrected rate of 41.2 on a barrier of \$0.559, so $`\lambda_{0,t}=41.2\times(0.559/0.560)^2=41.0`$ and the model’s dollar standard deviation for the day is $`b\sqrt{\lambda_{0,t}}=0.560\sqrt{41.0}=\$3.59`$. At the open, with spot \$592.35, GC daily prices the \$592 straddle at \$2.88. Black–Scholes prices it at \$4.90 with $`\sigma_{21d}`$ and \$3.21 with the prior day’s realized volatility. SPY closed at \$596.08, so the straddle paid \$4.08. On this particular day the 21-day baseline was the closest. The example shows the mechanics; the averages follow.

#### 8.2 Results

Table 4 and Figure 9b give the headline. GC daily has a session mean squared error of 2.39 against 2.92 for Black–Scholes with 21-day volatility, 18% lower, with a Diebold–Mariano statistic of $`-2.29`$ ($`p=0.022`$). Its 90% interval for the closing price, set at the open, contains the close 88.1% of the time. Criterion A9 passes.

Three qualifications belong next to that result. First, GC pinned at 120 prices almost exactly like Black–Scholes with 21-day volatility (2.916 against 2.917). The Skellam shape is worth almost nothing at these intensities; the gain comes entirely from the daily level $`\lambda_{0,t}`$, which measures intraday variance and leaves out the overnight 40% that inflates $`\sigma_{21d}`$. Second, against the like-for-like baseline the result is a tie: Black–Scholes with the prior day’s realized volatility scores 2.47, and the difference from GC daily is not significant ($`p=0.28`$). Counting crossings and summing squared one-minute returns from the same session price same-day options equally well in this sample. Third, the gain is concentrated. Figure 12a shows that almost all of the cumulative advantage over the 21-day baseline accrued in April, when $`\sigma_{21d}`$ lagged the shock. Outside 1 April to 15 May the advantage is small in size (0.570 against 0.614) though still significant ($`p=0.004`$), and the tie with prior-day realized volatility remains ($`p=0.17`$).

On the User Manual’s own test, the at-the-money straddle at the open, GC daily has a mean error of $`-\$0.11`$ on an average payoff of \$3.60, with a mean absolute error of \$2.21. Black–Scholes with 21-day volatility overprices by \$1.18 on average.

**Table 4.** Pricing against realized payoffs, 236 sessions. MSE is the mean over sessions of each session’s mean squared error across strikes and times. DM compares GC daily with each model (negative: GC daily better). Coverage is of the 16:00 price by the interval set at 09:30.

| Model                       | Session MSE | DM stat.  | $`p`$ | 90% coverage | Straddle mean error (\$) | Straddle MAE (\$) | Straddle RMSE (\$) |
|:----------------------------|:-----------:|:---------:|:-----:|:------------:|:------------------------:|:-----------------:|:------------------:|
| GC daily, $`\lambda_{0,t}`$ |    2.391    |     —     |   —   |    88.1%     |        $`-0.11`$         |       2.21        |        3.88        |
| GC pinned, $`\lambda=120`$  |    2.916    | $`-2.28`$ | 0.023 |    94.5%     |        $`+1.18`$         |       3.06        |        5.00        |
| GC oracle (same-day count)  |    2.214    | $`+1.30`$ | 0.193 |    89.8%     |        $`-0.12`$         |       2.05        |        3.44        |
| BS, 21-day RV               |    2.917    | $`-2.29`$ | 0.022 |    94.5%     |        $`+1.18`$         |       3.06        |        5.00        |
| BS, prior-day RV            |    2.474    | $`-1.07`$ | 0.284 |    86.4%     |        $`-0.11`$         |       2.23        |        4.01        |

#### 8.3 Where the errors are

**By moneyness.** Figure 10 shows the mean pricing error in buckets of standardized moneyness. Near the money GC daily is unbiased within its confidence intervals, while the 21-day baseline overprices by more than half the payoff. In the wings every flat-volatility model fails in the same way: put options between 1.5 and 3 standard deviations out are underpriced by 60–78% of their average payoff. At the open, the close falls below GC daily’s 5th percentile on 7.2% of days and above its 95th on 4.7%. SPY’s downside in 2025 was heavier than any symmetric model allows. This is the residual that the skew terms $`K_{add,p}`$, $`K_{mult,p}`$ and $`\varphi`$ exist to absorb, and with them set to zero it is left in plain view.

**By time of day.** Figure 11 crosses moneyness with the pricing time. Every model overprices in the early afternoon; GC daily’s error at 13:30 is 64% of the average payoff. The cause is the calendar clock in equation (2): it spreads the remaining variance evenly over the remaining minutes, while Figure 5b shows the market does not. Replacing $`T`$ by the share of crossings that normally still lies ahead, estimated from earlier sessions only, cuts the 13:30 bias to 38% but underprices in the morning and leaves the overall error unchanged (2.396). The residual has the structure the roadmap predicted, and a clock built from crossings captures part of it.

![Figure 10](paper/figures/fig10_pricing_moneyness.png)

**Figure 10.** Pricing error by moneyness for out-of-the-money options, all six pricing times (P: puts, C: calls; buckets in standard deviations to expiry). (a) Mean price minus payoff with 95% intervals across sessions. (b) The same as a share of the mean payoff.

![Figure 11](paper/figures/fig11_pricing_heatmap.png)

**Figure 11.** Heat maps of relative pricing error (mean error as a percentage of mean payoff) by moneyness bucket and pricing time. Red: the model charges more than the option paid; blue: less. Cells with a mean payoff under one cent are blank.

![Figure 12](paper/figures/fig12_pricing_over_time.png)

**Figure 12.** Pricing through the year. (a) Cumulative difference in session MSE between each model and GC daily. The advantage over the 21-day baseline accrues almost entirely in April. (b) Mean session MSE by quarter (log scale; colors as in Figure 10).

### 9. Scorecard, and what went wrong along the way

Table 5 reports against the criteria as I wrote them. Seven pass, one fails, one is mixed and two could not be tested. Of the roadmap’s seven falsification conditions, one is met: directional counts are strongly overdispersed.

**Table 5.** Acceptance criteria fixed before the data were used, and the outcomes.

|     | Criterion                      | Measured                                                                | Verdict        |
|:----|:-------------------------------|:------------------------------------------------------------------------|:---------------|
| A1  | Recovery on simulated data     | within 0.92% (exact count); 0.21% (corrected bars)                      | Pass           |
| A2  | Undercount correctable         | cells within 0.026 of the $`\rho`$ curve; s.d. 0.035                    | Pass           |
| A3  | $`b`$ in a stable region       | median elasticity 0.063                                                 | Pass           |
| A4  | $`N`$ adds to $`\sigma_{21d}`$ | 6.2% of sessions within $`\pm10\%`$ of 120; Spearman 0.63               | Pass           |
| A5  | Poisson and independence       | dispersion up to 2.65; Crossing Efficiency 1.15–1.17                    | Mixed          |
| A6  | Enough jump days               | 32                                                                      | Pass           |
| A7  | Robust to jumps                | distortion: GC $`-0.06`$, close-to-close $`+0.74`$, Parkinson $`-0.01`$ | Fail           |
| A8  | Forecasting                    | lowest QLIKE at $`k=1,5`$; significant at $`k=1`$                       | Pass           |
| A9  | Pricing vs BS realized vol     | DM $`-2.29`$, $`p=0.022`$; coverage 88.1%                               | Pass           |
| A10 | Pricing vs BS implied vol      | no implied-volatility or chain data                                     | Not tested     |
| A11 | Stability of $`K_{add}`$       | set to zero by instruction; no chains                                   | Not applicable |

Some of the most useful findings came from things going wrong. (i) *The counter.* The roadmap’s own counting code could not pass the roadmap’s own halving test: in simulation the count doubled where the theory says it should quadruple. Tracing that back led to the re-centering counter. (ii) *The data gap.* The session check found ten missing days with one cause, an exclusive end date in the download tool, which had silently removed the last day of each monthly pull. (iii) *The feed.* The data vendor’s firewall refused cloud servers, so the download could not be reproduced from a hosted notebook. (iv) *The pin.* I expected counts near 120 and found a median of 59. The explanation, overnight variance inside an intraday barrier, was not in the plan and is the main thing I would change in the calibration. (v) *The price side.* The export contains the bid only, so the roadmap’s check for bid–ask flicker could not be run.

### 10. Limitations and next steps

The scope limits what can be claimed. There is one underlying and one year with one extreme episode, and the pricing gain over the 21-day baseline rests largely on that episode. The data are bid-only minute bars with ten sessions missing, and the undercount is corrected from simulation, not measured. No market option prices or implied volatilities were available, so the comparison with implied-volatility Black–Scholes (A10), the skew calibration, and the roadmap’s chart of model against market chains are all untested.

Four extensions follow directly from the results. First, obtain 2025 option chains, which opens A10 and the skew terms. Second, release $`K_{add}`$, $`K_{mult}`$ and $`\varphi`$ and fit them to realized payoffs on half the year, testing on the other half; the put-wing residual says where they would act. Third, calibrate $`b`$ to intraday volatility, or count the overnight gap, so that the pin means the same thing in every regime. Fourth, replace the single session intensity with a time-varying one. Both the overdispersion and the time-of-day residual point to self-exciting arrivals of the kind introduced by Hawkes (1971), and a crossing clock keeps every input observable. A second instrument and a second year come before any general claim.

### 11. Conclusion

Counting barrier crossings works as a volatility measure when the counter matches the theory. The re-centering counter recovers a known volatility, its minute-bar undercount reduces to one correctable curve, the calibrated barrier sits in a stable region, and on SPY in 2025 the count forecast next-day volatility better than six standard estimators. As a pricer with a flat daily intensity, Gamma Capture beat Black–Scholes with trailing 21-day volatility and matched Black–Scholes with the prior day’s realized volatility. Its advantage is the information in the count, chiefly that it measures the session and adapts in one day; the Skellam shape itself added little here. Its weaknesses are also clear: arrivals cluster more than Poisson, the tails are fatter than the model’s, and without its skew terms it cannot price SPY’s downside. Those are the parts of the model this calibration switched off or simplified, and they are where the next test should go.

### References

- Andersen, T. G., Bollerslev, T., Diebold, F. X., and Labys, P. (2003). Modeling and forecasting realized volatility. *Econometrica*, 71(2), 579–625.

- Bachelier, L. (1900). Théorie de la spéculation. *Annales scientifiques de l’École Normale Supérieure*, 17, 21–86.

- Barndorff-Nielsen, O. E., and Shephard, N. (2004). Power and bipower variation with stochastic volatility and jumps. *Journal of Financial Econometrics*, 2(1), 1–37.

- Black, F., and Scholes, M. (1973). The pricing of options and corporate liabilities. *Journal of Political Economy*, 81(3), 637–654.

- Broadie, M., Glasserman, P., and Kou, S. (1997). A continuity correction for discrete barrier options. *Mathematical Finance*, 7(4), 325–349.

- Diebold, F. X., and Mariano, R. S. (1995). Comparing predictive accuracy. *Journal of Business & Economic Statistics*, 13(3), 253–263.

- Hawkes, A. G. (1971). Spectra of some self-exciting and mutually exciting point processes. *Biometrika*, 58(1), 83–90.

- Merton, R. C. (1973). Theory of rational option pricing. *Bell Journal of Economics and Management Science*, 4(1), 141–183.

- Newey, W. K., and West, K. D. (1987). A simple, positive semi-definite, heteroskedasticity and autocorrelation consistent covariance matrix. *Econometrica*, 55(3), 703–708.

- Parkinson, M. (1980). The extreme value method for estimating the variance of the rate of return. *Journal of Business*, 53(1), 61–65.

- Patton, A. J. (2011). Volatility forecast comparison using imperfect volatility proxies. *Journal of Econometrics*, 160(1), 246–256.

- Pellathy, L. (2026a). From barrier crossings to terminal distributions: A Skellam-based options pricing framework for 0-DTE markets. SSRN working paper, January 2026.

- Pellathy, L. (2026b). Gamma Capture replaces geometric Brownian motion volatility. Working paper, ResearchGate.

- Skellam, J. G. (1946). The frequency distribution of the difference between two Poisson variates belonging to different populations. *Journal of the Royal Statistical Society, Series A*, 109(3), 296.

---

## Using this repository

### Week by week

| Roadmap weeks | Notebook | What it covers |
|---|---|---|
| 1–2 (Part 1) | [`week01_02_part1_model_comparison`](notebooks/week01_02_part1_model_comparison.ipynb) | §1.1–1.7: theory, simulated recovery test, both counters, Skellam vs BS, minute-bar undercount, acceptance criteria |
| 3 (Part 2) | [`week03_01_download_data_colab`](notebooks/week03_01_download_data_colab.ipynb) (`.py` copy alongside) | §2.1–2.2: scripted Dukascopy download (bid and ask), Yahoo daily/VIX, session check, spot check |
| 3–4 (Part 2) | [`week03_04_part2_data_cleaning`](notebooks/week03_04_part2_data_cleaning.ipynb) | §2.3–2.7: time zone, sessions, gaps, dividends, storage, daily series, jump days, data quality report |
| 5–6 (Part 3) | [`week05_06_part3_counter_and_b`](notebooks/week05_06_part3_counter_and_b.ipynb) | §3.1–3.3: counter tests, $`b`$ series, $`N`$ against $`\lambda_0`$, $`b`$ sweep, window, anchor, fixed $`b`$ |
| 7–8 (Part 3) | [`week07_08_part3_skellam_and_benchmarks`](notebooks/week07_08_part3_skellam_and_benchmarks.ipynb) | §3.4–3.5: directional counts, Poisson and independence, $`\varphi`$, $`x_{net}`$ fit, estimator benchmark |
| 9–10 (Part 3) | [`week09_10_part3_pricing`](notebooks/week09_10_part3_pricing.ipynb) | §3.6 status, §3.7 pricing test against both BS baselines |
| 11–12 (Part 4) | [`week11_12_part4_findings`](notebooks/week11_12_part4_findings.ipynb) | §4.1–4.5: scorecard, falsification, ten questions, charts, next steps |

### Running it

**Google Colab.** Open any notebook from GitHub (File → Open notebook → GitHub) and run all. The setup cell clones
this repository, data included, into `/content/Calibration-Model_0DTE`. If the repository is private, upload a zip of it to
Colab and unzip it to `/content/Calibration-Model_0DTE` first. The notebooks are self-contained: every function they use is
defined in its own cell.

**VS Code, PyCharm or Jupyter on a laptop.**
```bash
git clone https://github.com/Prakhar-pratap-singh/Calibration-Model_0DTE.git
cd Calibration-Model_0DTE
pip install -r requirements.txt
pytest -q tests/                      # 22 unit tests, including the four roadmap 3.2 hand cases
jupyter notebook notebooks/           # or open the notebooks in VS Code or PyCharm and run them in order
```
Run the notebooks in week order, because each one reads what the previous ones saved. Every notebook already has
its outputs saved, so you can read them without running anything.

**Rebuilding.** All functions live in one place, `src/gclib.py`. The download notebook's code lives in its builder,
`tools/nbspec/week03_01_download.py`. The notebooks are generated from `src/gclib.py` by `tools/nbspec/*.py` and
executed with `tools/run_notebook.py`. The other builders regenerate the report, the workbook, the paper's figures,
the slide charts and this README:
```bash
for spec in tools/nbspec/week*.py; do python "$spec"; done
python tools/check_coding_rules.py notebooks/*.ipynb src/gclib.py    # one function per cell, no nested calls
for nb in notebooks/week0[1-9]*part*.ipynb notebooks/week1*.ipynb; do python tools/run_notebook.py "$nb"; done
python tools/build_report.py && python tools/build_progress_workbook.py
python paper/make_figures.py && (cd paper && pdflatex gamma_capture_spy2025.tex && pdflatex gamma_capture_spy2025.tex)
python slides/make_slide_figures.py
python tools/build_readme.py                                          # needs pandoc
```

### Repository map

```
data/raw/            the Dukascopy exports exactly as received (gzip), SHA-256 of the uploads, second-source closes
data/processed/      clean minute store by month, sessions_2025.csv, daily_inputs.csv, crossings_2025.csv, jump_days.csv
docs/                acceptance criteria (Part 1), Part 1 memo, data quality report (Part 2), README parts
notebooks/           one notebook per roadmap stage, outputs saved
outputs/part1-3/     every table the notebooks produce; outputs/figures/ every chart
paper/               the paper: PDF, LaTeX source, figures and the script that draws them
report/REPORT.md     the Part 4 report
progress/            GC_Project_Progress.xlsx, the roadmap week by week with status and results
slides/              10-slide deck: slide source with speaker notes, chart and formula images, chart script
src/gclib.py         all functions (counters, calendar, cleaning, estimators, Skellam and BS pricers, statistics)
tests/               pytest suite
tools/               notebook builder and runner, coding-rules check, report, workbook and README builders
```

### Data notes

* **Source:** Dukascopy `spyususd` CFD, 1-minute, **bid only** (the export has no ask or mid). It covers 240 of 250
  NYSE sessions. The missing 10 are 15 January and the last trading day of nine months, lost to the downloader's
  exclusive end date. `week03_01` fixes this, so re-run it to fill the gaps. Dukascopy refuses Colab's servers, so run
  the download on a laptop.
* **Not available:** 2025 SPY option chains and VIX, so §3.6 and the implied-vol baseline are untested. Put CBOE's
  `VIX_History.csv` at `data/raw/vix_daily.csv` and the pricing notebook adds a BS-VIX baseline automatically.
* Processed tables are Parquet when `pyarrow` is installed (Colab) and gzip CSV otherwise.
