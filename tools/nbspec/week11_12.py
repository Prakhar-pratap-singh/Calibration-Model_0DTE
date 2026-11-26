"""Notebook spec: Part 4, Weeks 11-12. Findings: scorecard, the ten questions, the eight charts, falsification."""
import os
import sys

sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
from nbbuild import Notebook  # noqa: E402

nb = Notebook("week11_12_part4_findings")

nb.md(r'''
# Part 4 · Weeks 11–12 — Findings

**Gamma Capture calibration, SPY 2025 · Lehigh MFE Fall 2026 · Sponsor: Louis Pellathy**

This notebook assembles the results of Parts 1–3 from their saved outputs, so every number here traces back to a file in `outputs/`. It contains the acceptance scorecard (criteria fixed in Part 1, `docs/acceptance_criteria.md`), the falsification checks (§4.4), the answers to the ten questions (§4.1) and the charts (§4.3). The written report is `report/REPORT.md`.
''')

nb.md("## 0 · Setup")
nb.setup()
nb.fn("set_plot_style")
nb.code(r'''
style = set_plot_style()
P1 = OUTPUTS / "part1"
P3 = OUTPUTS / "part3"
recovery = pd.read_csv(P1 / "recovery_test.csv")
curve = pd.read_csv(P1 / "undercount_curve.csv", index_col="rho")
cells = pd.read_csv(P1 / "undercount_by_b_and_sigma.csv")
correction_check = pd.read_csv(P1 / "correction_out_of_sample_check.csv", index_col="sigma")
summaries = {}
for name in ["part3a", "part3b", "part3c"]:
    raw_values = pd.read_csv(P3 / f"{name}_summary.csv", index_col=0)["value"]
    summaries[name] = pd.to_numeric(raw_values, errors="coerce")
part3a = summaries["part3a"]
part3b = summaries["part3b"]
part3c = summaries["part3c"]
dispersion = pd.read_csv(P3 / "poisson_dispersion.csv", index_col=[0, 1])
efficiency = pd.read_csv(P3 / "crossing_efficiency_and_independence.csv", index_col=0)
agreement = pd.read_csv(P3 / "estimator_agreement_jump_vs_ordinary.csv", index_col=0)
forecasts = pd.read_csv(P3 / "forecast_comparison.csv", index_col=[0, 1, 2]).sort_index()
dm_pricing = pd.read_csv(P3 / "pricing_dm_tests.csv", index_col=0)
coverage = pd.read_csv(P3 / "terminal_interval_coverage.csv", index_col=0)
straddle = pd.read_csv(P3 / "atm_straddle_at_open.csv", index_col=0)
moneyness = pd.read_csv(P3 / "pricing_error_by_moneyness.csv", index_col=0)
crossings = pd.read_csv(DATA_PROCESSED / "crossings_2025.csv", index_col="date", parse_dates=True)
print("Loaded the saved outputs of Parts 1-3.")
''')

nb.md("## 1 · Acceptance scorecard (criteria as written in Part 1)")

nb.code(r'''
eligible = recovery[recovery["expected_n"] >= 30]
recovery_gap = (eligible["pooled_over_input"] - 1.0).abs().max()
corrected_gap = (correction_check["high_low_corrected_ratio"] - 1.0).abs().max()
cells_rho = cells["rho"].to_numpy()
inside = (cells_rho >= 0.15) & (cells_rho <= 2.0)
curve_rho = curve.index.to_numpy()
hl_on_curve = np.interp(cells_rho, curve_rho, curve["high_low_ratio"])
closes_on_curve = np.interp(cells_rho, curve_rho, curve["closes_ratio"])
hl_cells = cells["high_low_ratio"].to_numpy()
closes_cells = cells["closes_ratio"].to_numpy()
hl_distance = np.abs(hl_cells - hl_on_curve)
closes_distance = np.abs(closes_cells - closes_on_curve)
hl_gap = hl_distance[inside].max()
closes_gap = closes_distance[inside].max()
largest_gap = max(hl_gap, closes_gap)
operating_sd = curve.loc[0.555, "high_low_ratio_sd"]
elasticity = part3a["median |elasticity| of corrected sigma_gc at calibrated b (high-low)"]
share_within = part3a["share of sessions within +/-10% of 120"]
info_rho = part3a["Spearman log(N/E[N]) vs next-session RV ratio"]
info_p = part3a["p-value"]
worst_dispersion = part3b["worst adjusted dispersion (30/60 min, N+ or N-)"]
ce_30 = part3b["Crossing Efficiency 30 min"]
ce_60 = part3b["Crossing Efficiency 60 min"]
ce_session = part3b["Crossing Efficiency session"]
n_jump = part3b["jump days in sample"]
gc_distortion = part3b["A7 GC distortion"]
cc_distortion = part3b["A7 close-to-close distortion"]
pk_distortion = part3b["A7 Parkinson distortion"]
k1 = forecasts.loc[("RV 5-min", 1)]
k1_wins = (k1["DM p-value"] < 0.05) & (k1["DM stat (GC - this)"] < 0)
k1_competitors = k1.drop(index="GC corrected")
k1_all = k1_wins.drop(index="GC corrected").all()
n_k1_competitors = len(k1_competitors)
verdict_a1 = "PASS" if recovery_gap <= 0.02 and corrected_gap <= 0.03 else "FAIL"
verdict_a2 = "PASS" if largest_gap <= 0.03 and operating_sd <= 0.10 else "FAIL"
if elasticity <= 0.10:
    verdict_a3 = "PASS (stable)"
elif elasticity <= 0.25:
    verdict_a3 = "SENSITIVE"
else:
    verdict_a3 = "FAIL (steep)"
verdict_a4 = "PASS" if share_within < 0.80 and info_rho > 0 and info_p < 0.05 else "FAIL"
verdict_a6 = "PASS" if n_jump >= 10 else "UNTESTED"
a9_stat = part3c["A9 DM stat vs BS realized 21d"]
a9_p = part3c["A9 p-value"]
a9_coverage = part3c["GC daily 90% coverage"]
verdict_a9 = "PASS" if a9_stat < 0 and a9_p < 0.05 and 0.85 <= a9_coverage <= 0.95 else "FAIL"
scorecard = pd.DataFrame([
    ["A1", "Recovery on simulated data (Q1)", f"pooled within {recovery_gap:.2%}; corrected high-low within {corrected_gap:.2%}",
     verdict_a1],
    ["A2", "Undercount correction defensible (Q9)",
     f"cells off the rho curve by at most {hl_gap:.3f} (high-low), {closes_gap:.3f} (closes); s.d. at rho=0.555 {operating_sd:.3f}",
     verdict_a2],
    ["A3", "Calibrated b in a stable region (Q2)", f"median abs. elasticity {elasticity:.3f}", verdict_a3],
    ["A4", "N adds to sigma_21d (Q3, Q7)", f"{share_within:.1%} of sessions within +/-10% of 120; Spearman with next session {info_rho:.2f} (p={info_p:.1e})",
     verdict_a4],
    ["A5", "Poisson and independence (Q4)", f"adjusted dispersion up to {worst_dispersion:.2f}; CE {ce_30:.2f} (30 min), {ce_60:.2f} (60 min), {ce_session:.2f} (session)",
     "FAIL on dispersion; PASS on CE at 30/60 min"],
    ["A6", "Enough jump days (Q5)", f"{n_jump:.0f} jump days in the minute sample", verdict_a6],
    ["A7", "Jump robustness (Q5)", f"distortion GC {gc_distortion:+.3f}, close-to-close {cc_distortion:+.3f}, Parkinson {pk_distortion:+.3f}",
     "FAIL as written (beats close-to-close, not Parkinson)"],
    ["A8", "Forecasting (3.5)", f"GC corrected lowest QLIKE at k=1 and k=5; at k=1 significantly better than all {n_k1_competitors} others: {k1_all}",
     "PASS (k = 1, 5); ties at k = 21"],
    ["A9", "Pricing vs BS realised 21d (Q8)", f"DM {a9_stat:.2f} (p={a9_p:.3f}); 90% coverage {a9_coverage:.1%}", verdict_a9],
    ["A10", "Pricing vs BS implied vol (Q8)", "no VIX or option-chain data", "NOT TESTED"],
    ["A11", "K_add stability (Q6)", "K_add = 0 and phi term = 0 by sponsor instruction; no chains", "NOT APPLICABLE"],
], columns=["criterion", "question", "measured", "verdict"]).set_index("criterion")
scorecard.to_csv(OUTPUTS / "acceptance_scorecard.csv")
scorecard
''')

nb.md("## 2 · Falsification checks (§4.4)")

nb.code(r'''
gc_vs_prior = dm_pricing.loc["BS realized prior day"]
falsification = pd.DataFrame([
    ["sigma_gc cannot recover a known sigma on clean simulated data", "not triggered",
     f"recovered within {recovery_gap:.2%}"],
    ["calibrated b on a steep part of the sigma_gc vs b curve", "not triggered", f"median abs. elasticity {elasticity:.3f}"],
    ["K_add_c and K_add_p swing wildly session to session", "not applicable", "fixed at 0 by sponsor instruction"],
    ["observed count sits at lambda_0 almost everywhere", "not triggered", f"only {share_within:.1%} within +/-10%"],
    ["directional counts strongly overdispersed or strongly dependent", "TRIGGERED (overdispersion)",
     f"adjusted dispersion up to {worst_dispersion:.2f} > 2.0; CE {ce_30:.2f}-{ce_60:.2f} intraday is fine"],
    ["pricer cannot beat Black-Scholes with realised volatility", "not triggered (vs 21d); tie vs prior-day RV",
     f"vs 21d p={a9_p:.3f}; vs prior-day 1-min RV p={gc_vs_prior['p-value']:.2f}"],
    ["jump-day sample too small to separate the estimators", "not triggered", f"{n_jump:.0f} jump days"],
], columns=["trigger", "status", "evidence"])
falsification.to_csv(OUTPUTS / "falsification_checks.csv", index=False)
falsification
''')

nb.md("## 3 · Key numbers behind the ten questions")

nb.code(r'''
ratio = crossings["ratio_corrected"]
ratio_q05 = ratio.quantile(0.05)
ratio_q50 = ratio.quantile(0.50)
ratio_q95 = ratio.quantile(0.95)
real_over_pred = crossings["closes_over_hl_real"] / crossings["closes_over_hl_predicted"]
rule_gap = crossings["rate_closes_corrected"].mean() / crossings["rate_hl_corrected"].mean() - 1.0
gc_mse = dm_pricing.loc["GC daily", "mean session MSE"]
bs21_mse = dm_pricing.loc["BS realized 21d", "mean session MSE"]
prior_mse = dm_pricing.loc["BS realized prior day", "mean session MSE"]
oracle_mse = dm_pricing.loc["GC same-day (oracle)", "mean session MSE"]
real_over_pred_median = real_over_pred.median()
key_numbers = pd.Series({
    "Q1 largest pooled recovery error (simulation, N >= 30)": recovery_gap,
    "Q2 median calibrated b ($)": part3a["median b_21d ($)"],
    "Q2 median abs. elasticity at calibrated b": elasticity,
    "Q3 observed / expected, 5th pct": ratio_q05,
    "Q3 observed / expected, median": ratio_q50,
    "Q3 observed / expected, 95th pct": ratio_q95,
    "Q3 Spearman with next-session RV ratio": info_rho,
    "Q4 Crossing Efficiency 30 min": ce_30,
    "Q4 worst adjusted dispersion": worst_dispersion,
    "Q5 jump-day distortion GC": gc_distortion,
    "Q5 jump-day distortion close-to-close": cc_distortion,
    "Q5 jump-day distortion Parkinson": pk_distortion,
    "Q7 mean corrected crossing rate (pin 120)": part3a["mean corrected rate"],
    "Q7 overnight share of close-to-close variance": part3a["overnight share of close-to-close variance"],
    "Q8 session MSE GC daily": gc_mse,
    "Q8 session MSE BS realised 21d": bs21_mse,
    "Q8 session MSE BS realised prior day": prior_mse,
    "Q8 session MSE GC same-day oracle": oracle_mse,
    "Q8 GC daily 90% coverage": a9_coverage,
    "Q9 high-low ratio at rho=0.555 (simulation)": curve.loc[0.555, "high_low_ratio"],
    "Q9 closes ratio at rho=0.555 (simulation)": curve.loc[0.555, "closes_ratio"],
    "Q9 real closes/high-low over simulated prediction (median)": real_over_pred_median,
    "Q9 corrected closes rate / corrected high-low rate - 1": rule_gap,
})
key_numbers.to_csv(OUTPUTS / "key_numbers.csv", header=["value"])
key_numbers.to_frame("value").round(4)
''')

nb.md(r'''
## 4 · The ten questions (§4.1)

1. **Does $\sigma_{gc}$ recover a known volatility on simulated data, and within what tolerance across the $b$ sweep?** Yes, with the re-centering counter. On 1-second GBM paths counted exactly, the pooled $\sigma_{gc}$ is within **0.92%** of the input in every cell with at least 30 expected crossings ($\sigma$ 10–45%, $b$ \$0.25–\$1.50). On minute bars after the undercount correction it's within **0.2%** (high-low) and **1%** (closes). Per-session noise is the Poisson $1/(2\sqrt{\lambda})$, 4.6% at SPY's operating point. The roadmap's no-hysteresis rung counter doesn't recover $\sigma$: its bias runs from 0.48× to 2.44× depending on $b$.
2. **Where does the calibrated $b$ sit on the $\sigma_{gc}$–$b$ curve, and is it stable there?** Median \$0.48 (5th–95th percentile \$0.27–\$1.40), against the roadmap's \$0.74 reference. A pooled full-year $\sigma$ gives \$0.66. The calibrated range sits in the flat middle of the curve: corrected $\sigma_{gc}$ is 13.6–14.6% across it, and the median local elasticity is **0.063**, inside the 0.10 "stable" threshold.
3. **How far does the observed count diverge from the rate implied by $\sigma_{21d}$, and does the divergence carry information?** Far: the median session runs at **0.52** of the implied 120 (5th–95th percentile 0.12–2.28), and only 6% are within ±10%. It carries information: Spearman **0.63** with the next session's $RV/\sigma^2_{21d}$, level with 5-minute RV (0.62).
4. **Do up and down counts behave as independent Poisson variables, and where does that break?** Symmetry holds (49.8% up). Sequence independence holds intraday: Crossing Efficiency is **1.15–1.17** at 30 and 60 minutes, with mild trend (1.49) at the session level. Poisson dispersion **breaks**: counts are **1.8–2.6×** more variable than Poisson even after removing the day's level and the time-of-day profile, because intensity clusters within the day. $x_{net}$ fits the Skellam in the body. In the far tails it's about 2× the Skellam at the 99.8% level, and up to 10× beyond 3 s.d.
5. **Does the crossing count hold up through jumps where close-to-close and Parkinson don't, and by how much?** Against close-to-close yes: the jump-day distortion is −0.06 for GC against +0.74 for close-to-close, over 32 jump days. Against Parkinson no (−0.01). Most 2025 jump days were overnight gaps, which both intraday measures ignore by construction. Criterion A7 is not met as written.
6. **Do $K_{add,c}$ and $K_{add,p}$ reproduce the chain out of sample, and how far does $D$ move?** **Untested.** Both are 0 by sponsor instruction and no chain data were available. The realised-payoff residuals do show where they'd act: under a flat $\lambda(K)$ the put wing beyond 1.5 s.d. is underpriced by 60–78% (18% at 1–1.5 s.d.), and flat-volatility Black-Scholes shows the same shortfall.
7. **How far does the observed daily count sit from the pinned $\lambda_0=120$, and is the gap stable?** The data would choose about **92** (corrected) or 82 (raw). The gap is **regime-dependent**: median observed/expected is 1.30 in the top-20% volatility sessions and 0.29 in the bottom 20%. Two causes: 40% of close-to-close variance in 2025 was overnight, which no intraday counter can see, and the trailing window lags regime changes, most visibly after April. Measured against each session's own 5-minute RV, the corrected count matches: mean 91.6 against 91.7.
8. **Does the Skellam pricer beat Black-Scholes with realised vol on 0-DTE, and does it approach BS with implied vol?** It beats BS with 21-day close-to-close vol, the pre-registered baseline: session MSE **2.39 against 2.92**, DM $p=0.022$, 90% coverage 88.1%. It **ties** BS fed the previous session's 1-minute RV (2.39 against 2.47, $p=0.28$). The gain comes from the level of $\lambda_0$, not the Skellam shape, since GC pinned at 120 equals BS-21d. The implied-vol comparison is untested (no VIX or chain data).
9. **How much of the minute-bar undercount is correctable, and how much uncertainty is left?** In simulation all of it: the ratio is a fixed function of $\rho$. At SPY's operating point high-low sees 92% of crossings and closes 61%. On real bars the closes/high-low ratio is a median 7% below the Brownian prediction, and the two corrected rules disagree by about 8% in $N$, roughly 4% in $\sigma_{gc}$. That's the residual uncertainty. Pricing MSE is insensitive to it; straddle bias isn't.
10. **How much is specific to SPY in 2025, and what would have to be tested before it generalises?** All of it, in the sense §0 of the roadmap means. One ETF, one year with one violent regime (April) and a calm second half, a bid-only CFD feed, and 240 of 250 sessions. Generalising needs a second instrument with different microstructure, a second year, finer data to measure the undercount directly rather than in simulation, and option chains for §3.6 and the implied-vol baseline.
''')

nb.md("## 5 · The roadmap charts (§4.3)")

nb.code(r'''
CHARTS = [("chart1_recovery_sigma_gc_vs_input.png", "1. Recovered sigma_gc against input sigma on simulated paths, across the b sweep"),
          ("chart2_sigma_gc_vs_b_real_data.png", "2. sigma_gc against b on real data, calibrated range marked"),
          ("chart3_b_vs_sigma21_and_price.png", "3. Calibrated b across 2025 against sigma_21 and SPY price"),
          ("chart4_implied_vs_observed_crossings.png", "4. Implied crossing rate from sigma_21 against observed count, by session"),
          ("chart5_estimators_with_jump_days.png", "5. sigma_gc, close-to-close and Parkinson across 2025, jump days marked"),
          ("chart6_x_net_vs_skellam.png", "6. Empirical x_net against the fitted Skellam, body and tails"),
          ("chart8_pricing_error_by_moneyness.png", "8. Pricing error by moneyness for GC and both BS baselines")]
for file_name, title in CHARTS:
    image = plt.imread(FIGURES / file_name)
    height, width = image.shape[0], image.shape[1]
    figure, axis = plt.subplots(figsize=(14, 14 * height / width))
    axis.imshow(image)
    axis.axis("off")
    axis.set_title(title, fontsize=12)
    plt.show()
''')

nb.md(r'''
**Chart 7 (model chain against market chain by moneyness, and $D$ across 2025 with error bars from quoted spreads) can't be produced.** It needs SPY 0-DTE option chains, and with $K_{add}=0$ by instruction, $D\equiv0$. Chart 8 and its realised-payoff residuals are the closest substitute available.
''')

nb.md(r'''
## 6 · Next steps (§4.5, plus what this study adds)

1. **Get 2025 SPY 0-DTE option chains** (OPRA quotes or trades). That unlocks §3.6, the implied-vol baseline (A10) and chart 7. A free first step: add CBOE's daily VIX / VIX1D file as `data/raw/vix_daily.csv`, and the pricing notebook adds a BS-VIX model automatically.
2. **Release the skew terms.** The flat-$\lambda(K)$ residual shows a clear put-wing shortfall. Fitting $K_{add,p}$, $K_{mult,p}$ and $\varphi$ to realised payoffs on a training half of 2025 and testing on the other half would show whether the structural skew is real before any chain is involved.
3. **Calibrate $b$ to intraday volatility**, or count the overnight gap. Close-to-close $\sigma_{21d}$ puts 40% overnight variance into a barrier that only sees the session. That's the main reason $N$ sits below 120.
4. **Model intraday intensity.** Overdispersion and the time-of-day residual both point to a session-varying $\lambda(t)$, a crossing clock built from history. It's a natural extension that keeps every input observable.
5. **Re-pull the 10 missing sessions** with the fixed download notebook, and repeat on a second instrument and a second year (§4.5).
6. **Measure the undercount directly** on tick or 1-second data for a few months, to replace the simulation-based correction with an empirical one.
''')

nb.save()
