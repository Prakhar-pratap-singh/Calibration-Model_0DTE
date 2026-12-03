"""Notebook spec: Part 1, Weeks 1-2. Model comparison, simulated recovery test, minute-bar undercount."""
import os
import sys

sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
from nbbuild import Notebook  # noqa: E402

nb = Notebook("week01_02_part1_model_comparison")

nb.md(r'''
# Part 1 · Weeks 1–2 — Gamma Capture vs Black-Scholes: theory and simulation

**Gamma Capture calibration, SPY 2025 · Lehigh MFE Fall 2026 · Sponsor: Louis Pellathy**

This notebook covers roadmap **Part 1 (§1.1–1.7)**. It uses **simulated paths only**: if the estimator can't recover a volatility we chose in advance, there's no point moving on to real prices.

| Deliverable (roadmap) | Where |
|---|---|
| Comparison memo: assumptions, terminal distributions, the $\lambda$–$\sigma$ bridge | §1.1–1.2 here, and `docs/part1_comparison_memo.md` |
| Recovery test: does $\sigma_{gc}$ recover a known $\sigma$ across the $b$ sweep? | §3 |
| Minute-bar undercount by $b$ and $\sigma$, both crossing rules, and the correction decision | §5 |
| Pricing comparison, Skellam vs Black-Scholes, with the convergence check | §6 |
| Acceptance criteria for Part 3, written before any real data is used | §8, and `docs/acceptance_criteria.md` |

Code rules (roadmap): one function definition per cell, and no function call nested inside another call.
''')

nb.md("## 0 · Setup")
nb.setup()
nb.code(r'''
OUT = OUTPUTS / "part1"
OUT.mkdir(parents=True, exist_ok=True)
RNG_SEED = 20251
rng = np.random.default_rng(RNG_SEED)
''')

nb.md("Library functions used in this notebook, one per cell. The same code is in `src/gclib.py`, which `tests/` exercises.")
nb.fn("LAMBDA0", "YEARS", "FULL_SESSION_BARS", "set_plot_style", "save_figure",
      "closes_path", "high_low_path", "count_crossings", "exit_events", "count_crossings_exit",
      "exit_counts_bridge", "simulate_gbm_seconds", "minute_bars_from_seconds", "realized_variance",
      "bipower_variance", "parkinson_variance", "simulate_session_counts", "gc_sigma_annual", "correct_counts",
      "skellam_option_prices", "bs_option_prices", "bachelier_option_prices")
nb.code(r'''
style = set_plot_style()
''')

nb.md(r'''
## 1 · §1.1 Structural comparison

| Element | Black-Scholes | Gamma Capture |
|---|---|---|
| Price process | Continuous GBM, constant $\sigma$ | Discrete barrier crossings of fixed width $b$ |
| Randomness | Wiener increments | Up and Down counts, each Poisson$(\lambda T/2)$, independent |
| Terminal price | $S\,e^{-\sigma^2T/2+\sigma W_T}$ | $S + b\,x_{net}$, $x_{net}=U-D$ |
| Terminal distribution | Log-normal (continuous) | Skellam (discrete, on a lattice of step $b$) |
| Volatility input | s.d. of log returns, or implied from prices | Crossing count $N$ over a window $t$ |
| Parameter source | $\sigma$ backed out of the prices it should predict | $\lambda_0$ pinned, $b$ from trailing 21-day close-to-close vol, $\varphi$ from prior crossings |
| Strike dependence | None; the smile is fitted afterwards | Through $\lambda(K)$; **set flat, $\lambda(K)=\lambda_0$, for this study (sponsor instruction)** |
| Jumps | Violate the assumptions | Counted as several crossings |

**Divergences that can be tested here**
1. Is the terminal distribution Skellam (discrete, excess kurtosis $1/(\lambda T)$) or close enough to log-normal that it doesn't matter? Tested by the pricing comparison in §6 and, on real data, the $x_{net}$ fit in Part 3.
2. Does a crossing count measure volatility, and does it need a correction on minute bars? Tested in §3–§5.
3. Is the input observable *before* the option trades? $b$ and $\lambda_0$ are; the BS implied $\sigma$ is not. That's a design difference, not something to test.
''')

nb.md(r'''
## 2 · §1.2 The bridge $\lambda=\sigma^2/b^2$, worked by hand

**Derivation (expected exit time of a centred process).** Take an arithmetic Brownian motion $X_t$ with dollar volatility $\sigma_\$$ per session-day, started at a level $L$. Let $\tau$ be the first time it is a full barrier away, $|X_\tau-L|=b$. The function $u(x)=\mathbb{E}_x[\tau]$ solves $\tfrac12\sigma_\$^2u''=-1$ with $u(L\pm b)=0$, so
$$u(x)=\frac{b^2-(x-L)^2}{\sigma_\$^2}\qquad\Longrightarrow\qquad \mathbb{E}[\tau]=u(L)=\frac{b^2}{\sigma_\$^2}.$$
After each exit the band re-centres on the level just reached and the clock restarts. Crossings therefore arrive at the renewal rate
$$\lambda=\frac{1}{\mathbb{E}[\tau]}=\frac{\sigma_\$^2}{b^2}\quad\text{per session-day},\qquad \sigma_\$=b\sqrt{\lambda},\qquad \sigma_{gc}=\frac{b\sqrt{N/t}\sqrt{\text{Years}}}{S}.$$

**Units, written down once.** $b$ is in dollars and $t$ in session-days (bars $/390$). Then $b\sqrt{N/t}$ is a dollar s.d. per session-day, multiplying by $\sqrt{252}$ annualises it, and dividing by the reference price gives the annual fraction. Example: $\sigma=15\%$ at $S=\$600$ gives $\sigma_\$=600\times0.15/\sqrt{252}=\$5.67$ per day. With $b=\$0.52$ that's $\lambda=(5.67/0.52)^2=119$ crossings per day.

**Sensitivity.** $\lambda\propto b^{-2}$, so halving $b$ should give **4×** the crossings. That's the first thing checked in simulation.

**Which counter does this describe?** The derivation counts *exits from a band re-centred on the last level touched*. The User Manual describes the same thing: *"the ladder then moves to center on the new price and the counting goes on"*. So does the research paper, where $b$ is the *half-width* and the method follows Sinclair–Merrill's first-exit times. The roadmap's §3.2 snippet counts something else: every change of rung, with no hysteresis. A price flickering around one level then generates crossings without moving. For a continuous path that count is **infinite**, and on sampled data it grows with the sampling frequency like $\sqrt{\text{points}}$. As §3.2 asks, both are tested below rather than one being picked silently:

* **re-centering (exit) counter**, `exit_events`: after touching level $L$, the next crossing is at $L+b$ or below $L-b$;
* **rung counter**, `count_crossings`: the roadmap code, verbatim.
''')

nb.md(r'''
### 2a · §1.2a How $b$ is set

$$b_t=\frac{\sigma_{21d}\cdot \text{Close}_{t-1}}{\sqrt{\lambda_0}},\qquad\lambda_0=120.$$
Substituting into $\lambda=\sigma_\$^2/b^2$ gives $\lambda=\lambda_0\,(\sigma_{\text{realised}}/\sigma_{21d})^2$. The expected count is exactly 120 when realised volatility equals the trailing estimate, and the observed count measures the ratio. **Worked example:** Close $=\$600$ and $\sigma_{21d}=1.0\%$ per day give $b=6.00/\sqrt{120}=\$0.548$. If the session then shows $N=180$, the market moved at $\sqrt{180/120}=1.22\times$ its trailing pace, so $\sigma_{gc}=0.548\sqrt{180}\sqrt{252}/600=19.4\%$ against the trailing $15.9\%$.

One consequence matters for minute data. With $b$ set this way, the ratio of one-minute movement to the barrier is
$$\rho=\frac{\sigma_{1\text{min}}}{b}=\sqrt{\frac{\lambda}{390}}\approx\sqrt{120/390}=0.555$$
whenever realised vol matches trailing vol, *whatever the price level or the vol level*. The minute-bar undercount depends on $\rho$, so the calibration fixes the operating point.
''')

nb.md(r'''
## 3 · Simulation design and the recovery test (§1.2, §1.7; report question 1)

* Driftless GBM, **1-second steps**, one 390-minute session per path, $S_0=\$600$.
* $\sigma\in\{10,15,20,30,45\}\%$ (SPY's 2025 range and beyond) × $b\in\{\$0.25,0.50,0.75,1.00,1.50\}$, with 100 sessions per $\sigma$. The same paths are counted at every $b$.
* **True $N$**: the re-centering counter run on the continuous path. Each 1-second step is also checked with the exact Brownian-bridge probability that it touched a barrier and came back, $e^{-2(u-x_0)(u-x_1)/s^2}$, so no crossing hides inside a step.
* The path is aggregated into 1-minute OHLC bars exactly like a Dukascopy export. Then it's counted under **closes only** and **high-low bracketing** (bar path O→L→H→C if the bar closed up, O→H→L→C otherwise), with both counters.
* The grid anchor has a random offset, as the previous day's mean price would.
''')

nb.code(r'''
SIGMAS = [0.10, 0.15, 0.20, 0.30, 0.45]
BARRIERS = [0.25, 0.50, 0.75, 1.00, 1.50]
SPOT = 600.0
SESSIONS_PER_SIGMA = 100

grid_rows = []
estimator_rows = []
start_clock = time.time()
for sigma in SIGMAS:
    for session in range(SESSIONS_PER_SIGMA):
        rows, estimators = simulate_session_counts(SPOT, sigma, BARRIERS, rng)
        for row in rows:
            row["session"] = session
        grid_rows.extend(rows)
        estimators["session"] = session
        estimator_rows.append(estimators)
elapsed = time.time() - start_clock
sim_grid = pd.DataFrame(grid_rows)
sim_estimators = pd.DataFrame(estimator_rows)
n_sim_sessions = len(sim_estimators)
n_barriers = len(BARRIERS)
print(f"{n_sim_sessions} simulated sessions x {n_barriers} barrier widths in {elapsed:.0f}s")
sim_grid.head()
''')

nb.code(r'''
sigma_dollars_day = sim_grid["sigma"] * SPOT / np.sqrt(YEARS)
sim_grid["expected_n"] = (sigma_dollars_day / sim_grid["b"]) ** 2
sim_grid["rho"] = sigma_dollars_day / np.sqrt(FULL_SESSION_BARS) / sim_grid["b"]
mean_price = sim_estimators.set_index(["sigma", "session"])["mean_price"]
key = pd.MultiIndex.from_frame(sim_grid[["sigma", "session"]])
sim_grid["mean_price"] = mean_price.reindex(key).to_numpy()
sim_grid["sigma_gc_true"] = gc_sigma_annual(sim_grid["b"], sim_grid["true_n"], 1.0, sim_grid["mean_price"])
sim_grid.to_csv(OUT / "simulation_grid_sessions.csv", index=False)
''')

nb.md(r'''
### 3a · Recovery of the known $\sigma$ from the true count

For each $(\sigma, b)$ cell: the pooled estimate $b\sqrt{\bar N}\sqrt{252}/\bar S$ against the input $\sigma$, plus the session-by-session spread. Per-session noise should be about $1/(2\sqrt{\lambda})$, the Poisson rate. The pooled ratio should be 1 within a small tolerance.
''')

nb.code(r'''
grouped = sim_grid.groupby(["sigma", "b"])
recovery = grouped.agg(expected_n=("expected_n", "first"), mean_true_n=("true_n", "mean"),
                       rho=("rho", "first"), mean_price=("mean_price", "mean"),
                       session_sd=("sigma_gc_true", "std"), session_mean=("sigma_gc_true", "mean"))
cell_b = recovery.index.get_level_values("b")
pooled = gc_sigma_annual(cell_b, recovery["mean_true_n"], 1.0, recovery["mean_price"])
recovery["sigma_gc_pooled"] = pooled
input_sigma = recovery.index.get_level_values("sigma")
recovery["pooled_over_input"] = recovery["sigma_gc_pooled"] / input_sigma
recovery["count_over_theory"] = recovery["mean_true_n"] / recovery["expected_n"]
recovery["session_cv"] = recovery["session_sd"] / recovery["session_mean"]
poisson_cv = 0.5 / np.sqrt(recovery["expected_n"])
recovery["poisson_cv"] = poisson_cv
recovery.to_csv(OUT / "recovery_test.csv")
recovery_view = recovery[["expected_n", "mean_true_n", "count_over_theory", "sigma_gc_pooled",
                          "pooled_over_input", "session_cv", "poisson_cv"]]
recovery_view.round(4)
''')

nb.code(r'''
eligible = recovery[recovery["expected_n"] >= 30]
worst_cell = (eligible["pooled_over_input"] - 1.0).abs().max()
n_eligible = len(eligible)
n_cells = len(recovery)
print(f"Cells with expected count >= 30 per session: {n_eligible} of {n_cells}")
print(f"Largest |pooled sigma_gc / input sigma - 1| in those cells: {worst_cell:.2%}")
''')

nb.code(r'''
figure, axes = plt.subplots(1, 2, figsize=(12, 4.6))
for b in BARRIERS:
    cell = recovery.xs(b, level="b")
    sigmas_in = cell.index.to_numpy()
    axes[0].errorbar(sigmas_in * 100, cell["sigma_gc_pooled"] * 100, yerr=cell["session_sd"] * 100, marker="o",
                     capsize=3, label=f"b = ${b:.2f}")
axes[0].plot([5, 50], [5, 50], color="black", lw=1, ls="--", label="perfect recovery")
axes[0].set_xlabel("input sigma (% per year)")
axes[0].set_ylabel("recovered sigma_gc (% per year)")
axes[0].set_title("Recovered sigma_gc against input sigma (true count)")
axes[0].legend()
for sigma in SIGMAS:
    cell = recovery.xs(sigma, level="sigma")
    axes[1].plot(cell.index, cell["pooled_over_input"], marker="o", label=f"sigma = {sigma:.0%}")
axes[1].axhline(1.0, color="black", lw=1)
axes[1].axhspan(0.98, 1.02, color="green", alpha=0.12, label="+/- 2% tolerance")
axes[1].set_xlabel("barrier width b ($)")
axes[1].set_ylabel("recovered / input")
axes[1].set_title("Recovery ratio across the b sweep")
axes[1].legend(ncol=2)
figure.tight_layout()
saved = save_figure(figure, FIGURES, "chart1_recovery_sigma_gc_vs_input")
''')

nb.md(r'''
### 3b · Halving $b$ quadruples the count (the first check of §1.2)

The paths are the same at every $b$, so the ratio of mean counts between neighbouring barrier widths isolates the $b^{-2}$ scaling. From $b=0.50$ to $0.25$ the theory says 4.0×. The rung counter is shown alongside for contrast.
''')

nb.code(r'''
counts_by_b = sim_grid.groupby("b")[["true_n", "closes_n", "high_low_n", "rung_1s_n", "rung_closes_n"]].mean()
halving_pairs = [(0.50, 0.25), (1.00, 0.50), (1.50, 0.75)]
halving_rows = []
for wide, narrow in halving_pairs:
    ratio = counts_by_b.loc[narrow] / counts_by_b.loc[wide]
    ratio.name = f"b {wide:.2f} -> {narrow:.2f}"
    halving_rows.append(ratio)
halving = pd.DataFrame(halving_rows)
halving["theory (exit counter)"] = 4.0
halving.round(2)
''')

nb.md(r'''
### 3c · The rung counter's count depends on how often you look

Here the same simulated sessions are sampled at 1 s, 5 s, 15 s and 60 s, at the SPY operating point ($\sigma=20\%$, $b=\$0.75$). Under the exit counter the count converges as sampling gets finer. Under the rung counter it keeps growing, roughly like $1/\sqrt{\Delta t}$, because every flicker around a level counts. A rung count is therefore a statement about the data frequency as much as about volatility, and $b\sqrt{N/t}$ built from it doesn't recover $\sigma$.
''')

nb.code(r'''
frequency_rng = np.random.default_rng(RNG_SEED + 1)
SAMPLING_SECONDS = [1, 5, 15, 60]
frequency_rows = []
for session in range(60):
    path, step_sigma = simulate_gbm_seconds(SPOT, 0.20, 23400, frequency_rng)
    anchor = SPOT + frequency_rng.random() * 0.75
    for every in SAMPLING_SECONDS:
        sampled = path[::every]
        rung_up, rung_down = count_crossings(sampled, 0.75, anchor)
        exit_up, exit_down = count_crossings_exit(sampled, 0.75, anchor)
        frequency_rows.append({"session": session, "sampling_seconds": every, "rung_n": rung_up + rung_down,
                               "exit_n": exit_up + exit_down})
frequency = pd.DataFrame(frequency_rows)
frequency_table = frequency.groupby("sampling_seconds")[["rung_n", "exit_n"]].mean()
theory_n = (0.20 * SPOT / np.sqrt(YEARS) / 0.75) ** 2
frequency_table["exit_over_theory"] = frequency_table["exit_n"] / theory_n
frequency_table["rung_over_theory"] = frequency_table["rung_n"] / theory_n
print(f"Theory sigma_$^2 / b^2 = {theory_n:.1f} crossings per session")
frequency_table.round(3)
''')

nb.code(r'''
rung_sigma = gc_sigma_annual(sim_grid["b"], sim_grid["rung_closes_n"], 1.0, sim_grid["mean_price"])
sim_grid["sigma_gc_rung_closes"] = rung_sigma
rung_recovery = sim_grid.groupby(["sigma", "b"])["sigma_gc_rung_closes"].mean().unstack("b")
row_sigma = rung_recovery.index.to_series()
rung_recovery_ratio = rung_recovery.div(row_sigma, axis=0)
print("Rung counter on 1-minute closes: mean sigma_gc / input sigma (rows sigma, columns b)")
rung_recovery_ratio.round(2)
''')

nb.md(r'''
**Reading.** With the re-centering counter, the count matches $\sigma^2/b^2$ (pooled recovery within 0.92% in every cell with at least 30 expected crossings) and halving $b$ gives 3.97–3.99×. Cells with very few crossings run slightly above theory. The first crossing is a first passage to the nearer of the two levels around the start, which takes on average only $1/6$ of a full exit time, so each session gains about $5/6$ of a crossing. At SPY's 120 a day that's 0.7%. With the rung counter, $\sigma_{gc}$ depends on $b$ (the bias in the table runs from far below 1 to far above it along each row). It also depends on the sampling interval. So the rest of the study uses the **re-centering (exit) counter as the primary counter**, reports the rung counter alongside it, and runs both on the real SPY data in Part 3.
''')

nb.md(r'''
## 4 · Estimator noise at matched sample length (feeds §3.5)

With one session of simulated 1-minute data and the true $\sigma$ known, this compares how noisy each daily estimator is. Every number is the s.d. of $\hat\sigma/\sigma$ across sessions. An unbiased but noisier estimator isn't an improvement (§3.5).
''')

nb.code(r'''
operating = sim_grid[sim_grid["b"] == 0.75].copy()
true_var = operating["sigma"] ** 2 / YEARS
true_var_values = true_var.to_numpy()
ests = sim_estimators.set_index(["sigma", "session"])
key = pd.MultiIndex.from_frame(operating[["sigma", "session"]])
noise_rows = []
for column in ["rv_1min", "rv_5min", "bipower_5min", "parkinson", "open_close_sq"]:
    values = ests[column].reindex(key).to_numpy()
    ratio = np.sqrt(values / true_var_values)
    ratio_mean = ratio.mean()
    ratio_sd = ratio.std()
    noise_rows.append({"estimator": column, "mean_sigma_ratio": ratio_mean, "sd_sigma_ratio": ratio_sd})
gc_ratio = operating["sigma_gc_true"] / operating["sigma"]
gc_mean = gc_ratio.mean()
gc_sd = gc_ratio.std()
noise_rows.append({"estimator": "sigma_gc true count (b=$0.75)", "mean_sigma_ratio": gc_mean,
                   "sd_sigma_ratio": gc_sd})
noise_table = pd.DataFrame(noise_rows).set_index("estimator")
noise_table.to_csv(OUT / "estimator_noise_one_session.csv")
noise_table.round(3)
''')

nb.md(r'''
## 5 · §1.7 The minute-bar undercount

Ratio of the observed count on 1-minute bars to the true count, for the re-centering counter under both rules. Tables are by $b$ (columns) and $\sigma$ (rows), with the dispersion shown, not just the mean.
''')

nb.code(r'''
sim_grid["closes_ratio"] = sim_grid["closes_n"] / sim_grid["true_n"]
sim_grid["high_low_ratio"] = sim_grid["high_low_n"] / sim_grid["true_n"]
cell_totals = sim_grid.groupby(["sigma", "b"])[["closes_n", "high_low_n", "true_n"]].sum()
closes_table = (cell_totals["closes_n"] / cell_totals["true_n"]).unstack("b")
high_low_table = (cell_totals["high_low_n"] / cell_totals["true_n"]).unstack("b")
closes_sd = sim_grid.groupby(["sigma", "b"])["closes_ratio"].std().unstack("b")
high_low_sd = sim_grid.groupby(["sigma", "b"])["high_low_ratio"].std().unstack("b")
rho_table = sim_grid.groupby(["sigma", "b"])["rho"].first().unstack("b")
tables = {"rho = sigma_1min / b for each cell (SPY operating point is about 0.55)": rho_table,
          "Closes only: observed / true (pooled)": closes_table,
          "Closes only: per-session s.d. of the ratio": closes_sd,
          "High-low bracketing: observed / true (pooled)": high_low_table,
          "High-low bracketing: per-session s.d. of the ratio": high_low_sd}
for title, table in tables.items():
    print(title)
    rounded = table.round(3)
    display(rounded)
long_parts = {"closes_ratio": closes_table, "closes_sd": closes_sd, "high_low_ratio": high_low_table,
              "high_low_sd": high_low_sd, "rho": rho_table}
stacked_parts = {name: table.stack() for name, table in long_parts.items()}
undercount_long = pd.concat(stacked_parts, axis=1)
undercount_long.to_csv(OUT / "undercount_by_b_and_sigma.csv")
''')

nb.md(r'''
### 5a · The ratio depends on $b$ and $\sigma$ only through $\rho=\sigma_{1\text{min}}/b$

The ratio isn't constant in $b$ or in $\sigma$ separately, and it can't be, because a wider barrier relative to one minute of movement hides fewer crossings. Brownian motion is scale-free, though, so every $(\sigma,b)$ cell with the same $\rho$ should give the same ratio. Below, the 25 cells are plotted against $\rho$, with a dense curve of 18 $\rho$ values × 120 sessions laid over them.
''')

nb.code(r'''
RHO_GRID = [0.15, 0.20, 0.25, 0.30, 0.35, 0.40, 0.45, 0.50, 0.555, 0.60, 0.70, 0.80, 0.90, 1.00, 1.20, 1.40,
            1.70, 2.00]
CURVE_SESSIONS = 120
CURVE_B = 0.74
minutes_per_year = YEARS * FULL_SESSION_BARS
curve_rng = np.random.default_rng(RNG_SEED + 2)
curve_rows = []
start_clock = time.time()
for rho in RHO_GRID:
    sigma_1min_dollars = rho * CURVE_B
    sigma_annual = sigma_1min_dollars * np.sqrt(minutes_per_year) / SPOT
    for session in range(CURVE_SESSIONS):
        rows, estimators = simulate_session_counts(SPOT, sigma_annual, [CURVE_B], curve_rng)
        row = rows[0]
        row["rho"] = rho
        row["session"] = session
        curve_rows.append(row)
elapsed = time.time() - start_clock
curve_sessions = pd.DataFrame(curve_rows)
curve_sessions.to_csv(OUT / "undercount_curve_sessions.csv", index=False)
n_curve_sessions = len(curve_sessions)
print(f"{n_curve_sessions} sessions in {elapsed:.0f}s")
''')

nb.code(r'''
curve_group = curve_sessions.groupby("rho")
curve = curve_group[["true_n", "closes_n", "high_low_n", "rung_closes_n", "rung_high_low_n"]].mean()
curve["theory_n"] = FULL_SESSION_BARS * curve.index.to_series() ** 2
curve["closes_ratio"] = curve["closes_n"] / curve["true_n"]
curve["high_low_ratio"] = curve["high_low_n"] / curve["true_n"]
closes_session_ratio = curve_sessions["closes_n"] / curve_sessions["true_n"]
high_low_session_ratio = curve_sessions["high_low_n"] / curve_sessions["true_n"]
curve_sessions["closes_ratio"] = closes_session_ratio
curve_sessions["high_low_ratio"] = high_low_session_ratio
curve["closes_ratio_sd"] = curve_sessions.groupby("rho")["closes_ratio"].std()
curve["high_low_ratio_sd"] = curve_sessions.groupby("rho")["high_low_ratio"].std()
curve["true_over_theory"] = curve["true_n"] / curve["theory_n"]
curve.to_csv(OUT / "undercount_curve.csv")
curve.round(3)
''')

nb.code(r'''
RHO_TICKS = [0.15, 0.2, 0.3, 0.5, 0.75, 1.0, 1.5, 2.0, 3.0]
figure, axes = plt.subplots(1, 2, figsize=(12, 4.6))
cells = undercount_long.reset_index()
axes[0].plot(curve.index, curve["closes_ratio"], color="#c0392b", lw=2, label="closes only, dense curve")
axes[0].plot(curve.index, curve["high_low_ratio"], color="#1f5fa8", lw=2, label="high-low, dense curve")
axes[0].scatter(cells["rho"], cells["closes_ratio"], color="#c0392b", s=22, alpha=0.7,
                label="closes only, (sigma, b) cells")
axes[0].scatter(cells["rho"], cells["high_low_ratio"], color="#1f5fa8", s=22, alpha=0.7,
                label="high-low, (sigma, b) cells")
axes[0].axvline(0.555, color="black", ls=":", lw=1)
axes[0].text(0.57, 0.3, "SPY operating point\nrho = sqrt(120/390)", fontsize=8)
axes[0].set_xscale("log")
axes[0].set_xticks(RHO_TICKS)
plain_0 = mticker.ScalarFormatter()
hidden_0 = mticker.NullFormatter()
axes[0].xaxis.set_major_formatter(plain_0)
axes[0].xaxis.set_minor_formatter(hidden_0)
axes[0].set_xlabel("rho = sigma_1min / b (log scale)")
axes[0].set_ylabel("observed / true count")
axes[0].set_title("Minute-bar undercount collapses onto rho")
axes[0].set_ylim(0, 1.15)
axes[0].legend(fontsize=8)
axes[1].fill_between(curve.index, curve["closes_ratio"] - curve["closes_ratio_sd"],
                     curve["closes_ratio"] + curve["closes_ratio_sd"], color="#c0392b", alpha=0.2)
axes[1].fill_between(curve.index, curve["high_low_ratio"] - curve["high_low_ratio_sd"],
                     curve["high_low_ratio"] + curve["high_low_ratio_sd"], color="#1f5fa8", alpha=0.2)
axes[1].plot(curve.index, curve["closes_ratio"], color="#c0392b", label="closes only")
axes[1].plot(curve.index, curve["high_low_ratio"], color="#1f5fa8", label="high-low")
axes[1].set_xscale("log")
axes[1].set_xticks(RHO_TICKS)
plain_1 = mticker.ScalarFormatter()
hidden_1 = mticker.NullFormatter()
axes[1].xaxis.set_major_formatter(plain_1)
axes[1].xaxis.set_minor_formatter(hidden_1)
axes[1].set_xlabel("rho (log scale)")
axes[1].set_ylabel("observed / true, +/- 1 s.d. per session")
axes[1].set_title("Session-to-session dispersion of the ratio")
axes[1].legend()
figure.tight_layout()
saved = save_figure(figure, FIGURES, "part1_undercount_vs_rho")
''')

nb.code(r'''
cells["closes_curve"] = np.interp(cells["rho"], curve.index, curve["closes_ratio"])
cells["high_low_curve"] = np.interp(cells["rho"], curve.index, curve["high_low_ratio"])
inside = (cells["rho"] >= 0.15) & (cells["rho"] <= 2.0)
closes_gap = (cells.loc[inside, "closes_ratio"] - cells.loc[inside, "closes_curve"]).abs()
high_low_gap = (cells.loc[inside, "high_low_ratio"] - cells.loc[inside, "high_low_curve"]).abs()
at_spy = curve.loc[0.555]
n_inside = inside.sum()
largest_closes_gap = closes_gap.max()
largest_high_low_gap = high_low_gap.max()
print(f"Cells inside the curve's rho range: {n_inside}")
print(f"Largest gap between a (sigma, b) cell and the rho curve: closes {largest_closes_gap:.3f}, "
      f"high-low {largest_high_low_gap:.3f}")
print(f"At rho = 0.555: closes ratio {at_spy['closes_ratio']:.3f} (s.d. {at_spy['closes_ratio_sd']:.3f}), "
      f"high-low ratio {at_spy['high_low_ratio']:.3f} (s.d. {at_spy['high_low_ratio_sd']:.3f})")
''')

nb.md(r'''
### 5b · The correction and its check

The curve maps a minute-bar count to the continuous-path count: the observed rate per session-day, $N_{obs}/t$, goes in and the true rate comes out, by interpolating the simulated mean curve (`correct_counts`). This works because the observed rate is itself an increasing function of $\rho$. The check below runs it on **fresh** sessions not used to build the curve, at $\sigma$ values off the grid, and asks whether the corrected $\sigma_{gc}$ recovers the input.
''')

nb.code(r'''
check_rng = np.random.default_rng(RNG_SEED + 3)
CHECK_SIGMAS = [0.12, 0.18, 0.25, 0.35, 0.55]
check_rows = []
for sigma in CHECK_SIGMAS:
    for session in range(80):
        rows, estimators = simulate_session_counts(SPOT, sigma, [CURVE_B], check_rng)
        row = rows[0]
        row["mean_price"] = estimators["mean_price"]
        check_rows.append(row)
check = pd.DataFrame(check_rows)
for rule in ["closes", "high_low"]:
    observed = check[f"{rule}_n"].to_numpy(dtype=float)
    curve_observed = curve[f"{rule}_n"].to_numpy()
    curve_true = curve["true_n"].to_numpy()
    corrected = correct_counts(observed, curve_observed, curve_true)
    check[f"{rule}_corrected_n"] = corrected
    raw_sigma = gc_sigma_annual(CURVE_B, observed, 1.0, check["mean_price"])
    corrected_sigma = gc_sigma_annual(CURVE_B, corrected, 1.0, check["mean_price"])
    check[f"{rule}_raw_ratio"] = raw_sigma / check["sigma"]
    check[f"{rule}_corrected_ratio"] = corrected_sigma / check["sigma"]
check["true_ratio"] = gc_sigma_annual(CURVE_B, check["true_n"], 1.0, check["mean_price"]) / check["sigma"]
check["rho"] = check["sigma"] * SPOT / np.sqrt(minutes_per_year) / CURVE_B
correction_check = check.groupby("sigma")[["rho", "true_ratio", "closes_raw_ratio", "closes_corrected_ratio",
                                            "high_low_raw_ratio", "high_low_corrected_ratio"]].mean()
correction_check.to_csv(OUT / "correction_out_of_sample_check.csv")
correction_check.round(3)
''')

nb.md(r'''
### 5c · Decision on the crossing rule and the correction

*(Written after the simulation above and before any SPY data is loaded.)*

* **Primary rule: high-low bracketing with the re-centering counter.** At the SPY operating point ($\rho=0.555$) it sees **92%** of the true crossings, against **61%** for closes only. Its session-to-session s.d. is also smaller (0.035 against 0.058). Closes-only is reported alongside it everywhere, as §2.3 asks.
* **A correction is defensible as a function of $\rho$, not as one constant.** The ratio changes with $b$ and $\sigma$, but every $(\sigma,b)$ cell lands on the same $\rho$ curve (largest gap 0.019 for high-low, 0.026 for closes). The observed count tells us $\rho$, so the correction is the curve map, not a single factor. On fresh sessions at $\sigma$ values off the grid, the corrected high-low $\sigma_{gc}$ lands within 0.2% of the input, and closes-only within 1%.
* **What the correction can't fix.** It assumes the price behaves like Brownian motion *inside* each minute. Real intrabar paths have microstructure (bid flicker, discrete ticks, jumps) that the simulation doesn't contain. So $\sigma_{gc}$ is reported **raw and corrected, side by side, in every Part 3 table**, and the high-low minus closes gap on real bars is reported as an empirical bound (§2.3).
* The undercount curve is saved as `outputs/part1/undercount_curve.csv` and used unchanged in Part 3.
''')

nb.md(r'''
## 6 · §1.5 Pricing comparison: Skellam vs Black-Scholes with matched inputs

Inputs are matched by variance: $S=\$600$, $\sigma=15\%$, so $\sigma_\$=\$5.67$ per session-day. For each $b$, $\lambda=(\sigma_\$/b)^2$ makes the Skellam variance $b^2\lambda T$ equal $\sigma_\$^2T$. Prices are computed at strikes $\$585$–$\$615$ and at five times to expiry. The arithmetic (Bachelier) price is the $b\to0$ limit of the Skellam model, so it's shown too: what separates GC from BS at small $b$ is then the log-normal skew, not the crossings.
''')

nb.code(r'''
PRICE_SIGMA = 0.15
sigma_dollars = SPOT * PRICE_SIGMA / np.sqrt(YEARS)
strikes = np.arange(585.0, 616.0, 1.0)
TIMES_DAYS = {"1 day": 1.0, "3.25 h": 0.5, "2 h": 2 / 6.5, "1 h": 1 / 6.5, "30 min": 0.5 / 6.5}
PRICE_BARRIERS = [2.0, 1.0, 0.74, 0.5, 0.25, 0.1]
pricing_rows = []
for label, t_days in TIMES_DAYS.items():
    t_years = t_days / YEARS
    bs_calls, bs_puts = bs_option_prices(SPOT, strikes, PRICE_SIGMA, t_years)
    normal_calls, normal_puts = bachelier_option_prices(SPOT, strikes, sigma_dollars, t_days)
    for b in PRICE_BARRIERS:
        lam = (sigma_dollars / b) ** 2
        gc_calls, gc_puts = skellam_option_prices(SPOT, strikes, b, lam, t_days)
        otm_gc = np.where(strikes >= SPOT, gc_calls, gc_puts)
        otm_bs = np.where(strikes >= SPOT, bs_calls, bs_puts)
        otm_normal = np.where(strikes >= SPOT, normal_calls, normal_puts)
        frame = pd.DataFrame({"time": label, "t_days": t_days, "b": b, "lam": lam, "strike": strikes,
                              "gc": otm_gc, "bs": otm_bs, "bachelier": otm_normal})
        pricing_rows.append(frame)
pricing = pd.concat(pricing_rows, ignore_index=True)
pricing["gc_minus_bs"] = pricing["gc"] - pricing["bs"]
pricing["gc_minus_bachelier"] = pricing["gc"] - pricing["bachelier"]
pricing["moneyness_sd"] = (pricing["strike"] - SPOT) / (sigma_dollars * np.sqrt(pricing["t_days"]))
pricing["abs_gap_bs"] = pricing["gc_minus_bs"].abs()
pricing["abs_gap_bachelier"] = pricing["gc_minus_bachelier"].abs()
pricing.to_csv(OUT / "pricing_comparison_matched_inputs.csv", index=False)
convergence = pricing.groupby(["time", "b"])[["abs_gap_bs", "abs_gap_bachelier"]].max()
convergence = convergence.unstack("time")
convergence.round(4)
''')

nb.code(r'''
figure, axes = plt.subplots(1, 3, figsize=(15, 4.5))
spy_like = pricing[pricing["b"] == 0.74]
for label in TIMES_DAYS:
    part = spy_like[spy_like["time"] == label]
    axes[0].plot(part["strike"], part["gc_minus_bs"], marker=".", label=label)
axes[0].axhline(0, color="black", lw=0.8)
axes[0].set_xlabel("strike ($), out-of-the-money option")
axes[0].set_ylabel("GC minus BS ($)")
axes[0].set_title("Price difference at b = $0.74, matched variance")
axes[0].legend(fontsize=8)
for label in TIMES_DAYS:
    part = spy_like[spy_like["time"] == label]
    ratio = part["gc"] / part["bs"]
    axes[1].plot(part["moneyness_sd"], ratio, marker=".", label=label)
axes[1].axhline(1, color="black", lw=0.8)
axes[1].set_xlim(-3.2, 3.2)
axes[1].set_ylim(0.6, 2.5)
axes[1].set_xlabel("moneyness (standard deviations to expiry)")
axes[1].set_ylabel("GC / BS")
axes[1].set_title("Relative price by moneyness and time left")
axes[1].legend(fontsize=8)
max_bs = pricing.groupby(["b", "time"])["abs_gap_bs"].max().unstack("time")
max_normal = pricing.groupby(["b", "time"])["abs_gap_bachelier"].max().unstack("time")
axes[2].plot(max_bs.index, max_bs["1 day"], marker="o", label="|GC - BS|, 1 day")
axes[2].plot(max_normal.index, max_normal["1 day"], marker="s", label="|GC - Bachelier|, 1 day")
axes[2].plot(max_bs.index, max_bs["30 min"], marker="o", ls="--", label="|GC - BS|, 30 min")
axes[2].set_xscale("log")
axes[2].set_yscale("log")
axes[2].set_xlabel("barrier width b ($), log scale")
axes[2].set_ylabel("largest price gap across strikes ($)")
axes[2].set_title("Convergence as b shrinks")
axes[2].legend(fontsize=8)
figure.tight_layout()
saved = save_figure(figure, FIGURES, "part1_pricing_comparison")
''')

nb.md(r'''
**Reading the pricing comparison.**
* With matched variance the two models agree closely near the money. The differences come from two separate things. (1) The Skellam lattice is discrete, with excess kurtosis $1/(\lambda T)$, which grows as expiry approaches: at $b=\$0.74$ with 30 minutes left, $\lambda T\approx 4.5$. (2) BS is log-normal while GC is arithmetic, which tilts BS slightly toward calls.
* **Convergence holds.** As $b\to0$, $|GC-\text{Bachelier}|\to0$, so the parameter mapping is right. What's left of $|GC-BS|$ at small $b$ is the log-normal vs arithmetic difference, which is cents for 0-DTE.
* For the far wings close to expiry, GC is worth more than BS at the same variance. That's the "wings stay valuable" property in the deck. In this comparison it comes **only** from discreteness, because $\lambda(K)$ is flat. Whether the market (or the realised payoff) agrees is a Part 3 question.
''')

nb.md(r'''
## 7 · §1.6 Skew: what the sponsor's instruction implies

The general form is $\lambda(K)=\lambda_0+K_{add,c}+n\varphi$ for $K>$ ATM and $\lambda_0+K_{add,p}+n/\varphi$ for $K<$ ATM. For this calibration Louis's instruction is: **set $K_{add}=0$ and the $\varphi$ term to 0, and use only $\lambda_0$, recalculated daily**. So
$$\lambda(K)=\lambda_{0,t}\quad\text{for every strike},\qquad \mu^+=\mu^-=\lambda_{0,t}T/2 .$$
Consequences, stated before fitting anything: the model has **no smile** beyond the small one from the lattice's kurtosis, calls and puts at a strike share one Skellam (put-call parity holds exactly, as `tests/` checks), and §3.6 (fitting $K_{add}$ to chains) is **not run**. Black-Scholes has no structural skew either. Any pricing advantage found in Part 3 therefore comes from the **level** of $\lambda_0$, which is estimated from crossings, and from the Skellam shape, never from fitted wings. $\varphi=N^+/N^-$ is still measured in Part 3 as a property of SPY 2025 (§3.4).
''')

nb.md(r'''
## 8 · Acceptance criteria for Part 3 (written now, before any SPY data)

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
''')

nb.code(r'''
csv_paths = OUT.glob("*.csv")
saved_files = [path.name for path in csv_paths]
saved_files.sort()
print("Part 1 outputs:")
for name in saved_files:
    print(f"  outputs/part1/{name}")
''')

nb.save()
