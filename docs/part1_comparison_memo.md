# Part 1 memo — Gamma Capture vs Black-Scholes (Weeks 1–2)

**Gamma Capture calibration, SPY 2025 · Lehigh MFE Fall 2026 · Sponsor: Louis Pellathy**
Notebook: `notebooks/week01_02_part1_model_comparison.ipynb` · Outputs: `outputs/part1/`

## 1. Assumptions

| | Black-Scholes | Gamma Capture |
|---|---|---|
| Process | Continuous GBM, constant $\sigma$ | Price moves in steps of one barrier width $b$; up and down steps are independent Poisson counts |
| Terminal price | $S\,e^{-\sigma^2T/2+\sigma W_T}$, log-normal | $S+b\,x_{net}$, $x_{net}=U-D\sim\text{Skellam}(\lambda T/2,\lambda T/2)$ |
| Volatility input | $\sigma$, estimated from returns or implied from option prices | $\lambda$ = crossings per session-day, with $b$ set from trailing volatility before anything is counted |
| Skew | None in the model | Through $\lambda(K)$. **Flat for this study**: $K_{add}=0$ and the $\varphi$ term $=0$, so $\lambda(K)=\lambda_{0,t}$ (sponsor instruction) |

## 2. Terminal distributions

With variances matched ($b^2\lambda T=\sigma_\$^2T$), the Skellam differs from the normal through its discreteness. Its excess kurtosis is $1/(\lambda T)$. At $b=\$0.74$ and $\lambda\approx 59$, that's about 0.02 over a full day but about 0.2 with 30 minutes left. So matched-variance GC prices sit within two cents of BS at every strike (largest gap \$0.018, at the money with 30 minutes left). In the far wings close to expiry they're worth more: about 2× BS at 3 s.d. with 30 minutes left (`outputs/figures/part1_pricing_comparison.png`). As $b\to0$ the Skellam price converges to the arithmetic (Bachelier) price, to within \$0.0001 at $b=\$0.10$, which confirms the parameter mapping. What's left of the GC–BS gap at small $b$ is the log-normal vs arithmetic difference, under one cent for 0-DTE.

## 3. The bridge $\lambda=\sigma^2/b^2$

The expected exit time of a centred Brownian motion from $(L-b, L+b)$ is $b^2/\sigma_\$^2$. Re-centring after each exit gives a renewal process with rate $\lambda=\sigma_\$^2/b^2$ per session-day, so $\sigma_{gc}=b\sqrt{N/t}\sqrt{252}/S$. In units: $b$ in dollars and $t$ in session-days (bars/390), so $b\sqrt{N/t}$ is a dollar s.d. per day. Halving $b$ quadruples $\lambda$.

**The counting rule this implies.** The derivation, the User Manual ("the ladder then moves to center on the new price") and the research paper ($b$ as half-width, Sinclair–Merrill first exits) all describe a **re-centering counter**. After touching level $L$, the next crossing is at $L\pm b$. The roadmap's §3.2 code counts every rung change with no hysteresis. On a continuous path that count is infinite, and on data it grows with the sampling frequency. Measured in simulation:

| | Re-centering counter | Rung counter (§3.2 code) |
|---|---|---|
| Halving $b$ multiplies the count by | 3.97–3.99 (theory 4) | 2.0 |
| Count at 1 s / 60 s sampling, relative to $\sigma^2/b^2$ | 0.94 / 0.64 | 12.0 / 1.6 |
| $\sigma_{gc}$/input on 1-min closes across $b\in[0.25,1.5]$, $\sigma\in[10,45]\%$ | corrected: within 1% | 0.48 to 2.44 |

**Decision.** The re-centering counter is primary. The rung counter is reported alongside it on the real data.

## 4. Recovery test (report question 1)

The re-centering counter was run on 500 simulated 1-second GBM sessions, with every step checked by the exact Brownian-bridge test so nothing is missed inside a step. Across $\sigma\in\{10,15,20,30,45\}\%$ × $b\in\{0.25,\dots,1.50\}$, the pooled $\sigma_{gc}$ is within **0.92%** of the input in every cell with at least 30 expected crossings (criterion A1: ±2%). Per-session noise is close to the Poisson value $1/(2\sqrt\lambda)$: 4.6% at SPY's operating point, against 3.7% for 1-minute realised variance on noise-free simulated data, 8% for 5-minute RV and 28% for Parkinson.

## 5. Minute-bar undercount (§1.7)

The observed/true ratio depends on $b$ and $\sigma$ only through $\rho=\sigma_{1\min}/b$. All 25 $(\sigma,b)$ cells sit on one curve, within 0.019 for high-low and 0.026 for closes. The calibration pins $\rho\approx\sqrt{120/390}=0.555$ when realised vol equals trailing vol.

| $\rho$ | 0.25 | 0.40 | 0.555 | 0.80 | 1.20 | 2.00 |
|---|---|---|---|---|---|---|
| High-low / true | 0.963 | 0.937 | **0.922** (s.d. 0.035) | 0.885 | 0.809 | 0.646 |
| Closes only / true | 0.769 | 0.670 | **0.608** (s.d. 0.058) | 0.513 | 0.417 | 0.299 |

**Decision.** High-low bracketing is the primary rule. A correction is defensible as a **map from observed rate to true rate** (the $\rho$ curve), not as one constant. On fresh sessions it recovers $\sigma$ within 0.2% (high-low) and 1% (closes). Its limit is that it assumes Brownian motion inside each minute, so every Part 3 table shows $\sigma_{gc}$ **raw and corrected**, plus the real-data high-low minus closes gap as an empirical bound.

## 6. What carries into Part 3

* `outputs/part1/undercount_curve.csv`, the correction map, used unchanged.
* The re-centering counter with high-low bracketing (primary), closes-only, and the rung counter.
* The acceptance criteria in `docs/acceptance_criteria.md`, fixed before any SPY data was used.
