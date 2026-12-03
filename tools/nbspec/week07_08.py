"""Notebook spec: Part 3, Weeks 7-8. Directional counts, the Skellam fit, phi, and the estimator benchmark."""
import os
import sys

sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
from nbbuild import Notebook  # noqa: E402

nb = Notebook("week07_08_part3_skellam_and_benchmarks")

nb.md(r'''
# Part 3 · Weeks 7–8 — Directional counts, the Skellam fit, and the estimator benchmark

**Gamma Capture calibration, SPY 2025 · Lehigh MFE Fall 2026**

Roadmap **§3.4** and **§3.5**. Crossings come from the primary counter (re-centering, high-low bracketing) on each session's calibrated grid. Each crossing is assigned to the minute it happened in, so the same events give 30-minute, 60-minute and session windows.

Questions answered here: **4** (do up and down counts behave as independent Poisson variables, and where does that break?) and **5** (does the crossing count hold up through jumps where close-to-close and Parkinson don't?). Criteria tested: **A5, A6, A7, A8** from `docs/acceptance_criteria.md`.
''')

nb.md("## 0 · Setup")
nb.setup()
nb.code(r'''
OUT = OUTPUTS / "part3"
OUT.mkdir(parents=True, exist_ok=True)
''')
nb.fn("YEARS", "FULL_SESSION_BARS", "set_plot_style", "save_figure", "load_table", "closes_path", "high_low_path",
      "session_path", "rung_events", "exit_events", "session_events", "window_counts", "dispersion_test",
      "newey_west_variance", "diebold_mariano", "qlike_loss")
nb.code(r'''
style = set_plot_style()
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
crossings = pd.read_csv(DATA_PROCESSED / "crossings_2025.csv", index_col="date", parse_dates=True)
sessions["anchor"] = crossings["anchor"]
n_sessions = len(sessions)
print(f"{n_sessions} sessions loaded")
''')

nb.md(r'''
## 1 · §3.4 Directional counts in 30-minute, 60-minute and session windows

A year of minute bars gives about 3,100 thirty-minute windows and 1,700 sixty-minute windows, enough for distribution tests. The 240 session windows are indicative only (§3.4).
''')

nb.code(r'''
WINDOWS = {"30 min": 30, "60 min": 60, "session": 390}
window_tables = {}
for label, size in WINDOWS.items():
    table = window_counts(clean, sessions, "b_21d", "high_low", size)
    table["horizon"] = label
    window_tables[label] = table
window_summary_rows = []
for label, table in window_tables.items():
    n_windows = len(table)
    mean_up = table["n_up"].mean()
    mean_down = table["n_down"].mean()
    window_summary_rows.append({"horizon": label, "windows": n_windows, "mean N+": mean_up, "mean N-": mean_down})
window_summary = pd.DataFrame(window_summary_rows).set_index("horizon")
window_summary.round(2)
''')

nb.md(r'''
### 1a · Time-of-day profile

Crossing intensity isn't flat through the session. Here is each 30-minute slot's share of the day's crossings, averaged over the full sessions. §3.7 expects this to show up in the pricing residuals.
''')

nb.code(r'''
thirty = window_tables["30 min"]
full_days = sessions.index[sessions["bars"] == FULL_SESSION_BARS]
thirty_full = thirty[thirty["date"].isin(full_days)].copy()
day_total = thirty_full.groupby("date")["n"].transform("sum")
thirty_full["share"] = thirty_full["n"] / day_total
profile = thirty_full.groupby("window")["share"].mean()
slot_minutes = profile.index * 30 + 570
slot_hours = slot_minutes // 60
slot_mins = slot_minutes % 60
slot_labels = [f"{hour:02d}:{minute:02d}" for hour, minute in zip(slot_hours, slot_mins)]
profile.index = slot_labels
profile.to_csv(OUT / "time_of_day_crossing_profile.csv", header=["share_of_daily_crossings"])
figure, axis = plt.subplots(figsize=(10, 3.8))
flat_share = 1.0 / 13
axis.bar(profile.index, profile * 100, color="#1f5fa8")
axis.axhline(flat_share * 100, color="#c0392b", ls="--", lw=1.2, label="flat clock (1/13 per slot)")
axis.set_ylabel("share of the day's crossings (%)")
axis.set_title("Intraday crossing profile, 30-minute slots, SPY 2025")
axis.legend()
saved = save_figure(figure, FIGURES, "part3_time_of_day_profile")
profile.round(4)
''')

nb.md(r'''
## 2 · Poisson fit on each direction (variance against mean)

A Poisson count has variance equal to its mean. Two versions are reported:
* **Raw:** variance over mean across all windows. Volatility clustering across days and the intraday profile both inflate this, so it isn't a fair test of the within-window process.
* **Adjusted:** given each day's total in that direction and the time-of-day profile, the expected count in window $w$ is $E_{dw}=N_d\,p_w$. The dispersion is $\sum(N_{dw}-E_{dw})^2/E_{dw}$ divided by its degrees of freedom $\sum_d(k_d-1)$, which is 1 for a Poisson process with that intensity. This is criterion **A5**: ≤ 1.5 counts as "approximately Poisson" and > 2.0 as "strongly overdispersed".
''')

nb.code(r'''
dispersion_rows = []
for label in ["30 min", "60 min"]:
    table = window_tables[label]
    full = table[table["date"].isin(full_days)].copy()
    for direction in ["n_up", "n_down", "n"]:
        raw_index, raw_p = dispersion_test(full[direction])
        day_sum = full.groupby("date")[direction].transform("sum")
        slot_sum = full.groupby("window")[direction].transform("sum")
        grand = full[direction].sum()
        slot_share = slot_sum / grand
        expected_count = day_sum * slot_share
        positive = expected_count > 0
        pearson = ((full[direction] - expected_count) ** 2 / expected_count)[positive]
        n_days = full["date"].nunique()
        degrees = positive.sum() - n_days
        adjusted = pearson.sum() / degrees
        n_positive = positive.sum()
        dispersion_rows.append({"horizon": label, "count": direction, "raw var/mean": raw_index,
                                "adjusted dispersion": adjusted, "windows": n_positive})
dispersion = pd.DataFrame(dispersion_rows).set_index(["horizon", "count"])
dispersion.to_csv(OUT / "poisson_dispersion.csv")
dispersion.round(3)
''')

nb.md(r'''
## 3 · Independence of up and down counts, and Crossing Efficiency

If up and down crossings are independent Poisson counts with equal rates, then $\mathbb{E}[x_{net}^2]=\mathbb{E}[N]$ whatever the intensity does from day to day. The User Manual's **Crossing Efficiency** $CE=(N^+-N^-)^2/(N^++N^-)$ therefore averages 1. Below 1 means chop: an up crossing tends to be followed by a down one. Above 1 means trend. Criterion **A5**: CE in [0.80, 1.25] is consistent with independence; outside [0.67, 1.5] is "strongly dependent". The correlation of the standardised up and down residuals within windows is also reported.
''')

nb.code(r'''
ce_rows = []
for label, table in window_tables.items():
    active = table[table["n"] > 0]
    ce_pooled = (active["x_net"] ** 2).sum() / active["n"].sum()
    day_up = table.groupby("date")["n_up"].transform("sum")
    day_down = table.groupby("date")["n_down"].transform("sum")
    slot_n = table.groupby("window")["n"].transform("sum")
    slot_share = slot_n / table["n"].sum()
    slot_count = table.groupby("date")["window"].transform("count")
    profile_share = slot_share * table["window"].nunique() / slot_count
    expected_up = day_up * profile_share
    expected_down = day_down * profile_share
    up_scale = np.sqrt(expected_up + 0.5)
    down_scale = np.sqrt(expected_down + 0.5)
    up_residual = (table["n_up"] - expected_up) / up_scale
    down_residual = (table["n_down"] - expected_down) / down_scale
    correlation, corr_p = stats.pearsonr(table["n_up"], table["n_down"])
    within, within_p = stats.pearsonr(up_residual, down_residual)
    n_active = len(active)
    ce_rows.append({"horizon": label, "windows": n_active, "Crossing Efficiency E[x^2]/E[N]": ce_pooled,
                    "corr(N+, N-) raw": correlation, "corr of residuals given day x profile intensity": within})
ce_table = pd.DataFrame(ce_rows).set_index("horizon")
ce_table.to_csv(OUT / "crossing_efficiency_and_independence.csv")
ce_table.round(3)
''')

nb.md(r'''
*How to read the correlations.* Raw $N^+$ and $N^-$ move together strongly because both rise on busy days and busy half-hours. That reflects the shared intensity, not dependence. The residual correlation removes the day's level and the time-of-day profile. Whatever stays positive is intensity that clusters *within* a day (bursts of activity), which also lifts both directions together. The Skellam is conditional on the intensity, so neither correlation is a direct test of it. The direct test is Crossing Efficiency, because $\mathbb{E}[x_{net}^2]=\mathbb{E}[N]$ holds under conditional independence whatever the intensity does. A CE well below 1 means the up and down crossings are **negatively dependent in sequence**: the price chops.
''')

nb.md("## 4 · Symmetry over the session (§3.4)")

nb.code(r'''
session_counts = window_tables["session"]
total_up = session_counts["n_up"].sum()
total_down = session_counts["n_down"].sum()
year_up_share = total_up / (total_up + total_down)
total_both = total_up + total_down
up_integer = int(total_up)
both_integer = int(total_both)
binomial = stats.binomtest(up_integer, both_integer, 0.5)
up_share = session_counts["n_up"] / session_counts["n"]
more_up = (session_counts["n_up"] > session_counts["n_down"]).sum()
more_down = (session_counts["n_up"] < session_counts["n_down"]).sum()
median_up_share = up_share.median()
sd_up_share = up_share.std()
symmetry = pd.Series({"total up crossings": total_up, "total down crossings": total_down,
                      "up share of all crossings": year_up_share, "binomial p-value (share = 1/2)": binomial.pvalue,
                      "sessions with more up": more_up, "sessions with more down": more_down,
                      "median session up share": median_up_share, "s.d. of session up share": sd_up_share})
symmetry.to_frame("value")
''')

nb.md(r'''
## 5 · $\varphi=N^+/N^-$ over the previous five sessions (§3.4)

$\varphi_t$ uses sessions $t-5$ to $t-1$ only. A contemporaneous $\varphi$ would reintroduce the circularity the framework exists to avoid. The lag is checked directly: lagged $\varphi$ should carry almost no information about today's direction, while same-day $\varphi$ is mechanically tied to it. A $\varphi\le0$ or an undefined $\varphi$ is flagged as a data error.
''')

nb.code(r'''
up_rolling = session_counts.set_index("date")["n_up"].rolling(5).sum()
down_rolling = session_counts.set_index("date")["n_down"].rolling(5).sum()
phi_contemporaneous_window = up_rolling / down_rolling
phi = phi_contemporaneous_window.shift(1)
phi.name = "phi_lag5"
sessions["phi"] = phi
same_day = session_counts.set_index("date")
phi_same_day = same_day["n_up"] / same_day["n_down"]
bad_phi = (phi <= 0) | np.isinf(phi)
n_bad = bad_phi.sum()
direction = np.sign(sessions["open_close_return"])
log_phi = np.log(phi)
log_phi_same = np.log(phi_same_day)
usable = log_phi.notna() & np.isfinite(log_phi)
lag_corr, lag_p = stats.spearmanr(log_phi[usable], direction[usable])
finite_same = np.isfinite(log_phi_same)
same_corr, same_p = stats.spearmanr(log_phi_same[finite_same], direction[finite_same])
phi_autocorr_1 = log_phi.autocorr(1)
phi_autocorr_5 = log_phi.autocorr(5)
n_phi = usable.sum()
median_phi = phi.median()
phi_p05 = phi.quantile(0.05)
phi_p95 = phi.quantile(0.95)
phi_stats = pd.Series({"sessions with phi": n_phi, "phi <= 0 or undefined (flag)": n_bad,
                       "median phi": median_phi, "5th percentile": phi_p05,
                       "95th percentile": phi_p95, "autocorrelation lag 1 (log phi)": phi_autocorr_1,
                       "autocorrelation lag 5 (log phi)": phi_autocorr_5,
                       "Spearman lagged phi vs today's direction": lag_corr, "p-value (lagged)": lag_p,
                       "Spearman same-day phi vs today's direction": same_corr})
phi_by_regime = sessions.groupby("vol_regime")["phi"].describe()[["count", "mean", "50%", "std"]]
phi_quarter = sessions.index.to_period("Q")
phi_by_quarter = sessions.groupby(phi_quarter)["phi"].describe()[["count", "mean", "50%", "std"]]
phi_by_quarter.index = phi_by_quarter.index.astype(str)
sessions[["phi"]].to_csv(OUT / "phi_lag5_series.csv")
phi_stats_view = phi_stats.to_frame("value").round(4)
phi_regime_view = phi_by_regime.round(3)
display(phi_stats_view)
display(phi_regime_view)
phi_by_quarter.round(3)
''')

nb.code(r'''
figure, axis = plt.subplots(figsize=(12, 3.8))
axis.plot(phi.index, phi, color="#1f5fa8", lw=1.3, label="phi = N+ / N- over the previous 5 sessions")
axis.axhline(1.0, color="black", lw=0.8)
high_vol = sessions["vol_regime"] == "high (top 20%)"
axis.scatter(phi.index[high_vol], phi[high_vol], color="#c0392b", s=12, zorder=3, label="high-volatility session")
axis.set_ylabel("phi")
axis.set_title("Crossing skew phi through 2025 (lagged, so known at the open)")
axis.legend()
saved = save_figure(figure, FIGURES, "part3_phi_series")
''')

nb.md(r'''
## 6 · $x_{net}$ against the fitted Skellam, body and tails

For each 30-minute window, the fitted Skellam has $\mu^+=\mu^-=E_w/2$, where $E_w$ is the window's expected crossing count: the day's total times the time-of-day share. It does not use the window's own count. Under the model, the randomised probability integral transform (PIT) $F(x-1)+U\,p(x)$ is uniform.
* **Body:** the PIT histogram and its distance from uniform.
* **Tails:** how often $x_{net}$ falls outside the fitted 90%, 98% and 99.8% central intervals, against the nominal 10%, 2% and 0.2%.
''')

nb.code(r'''
pit_rng = np.random.default_rng(7)
fit = thirty_full.copy()
slot_total = fit.groupby("window")["n"].transform("mean")
day_mean = fit.groupby("date")["n"].transform("mean")
grand_mean = fit["n"].mean()
expected_window = day_mean * slot_total / grand_mean
fit["expected"] = expected_window
fit = fit[fit["expected"] > 0.5].copy()
mu = fit["expected"] / 2.0
below = stats.skellam.cdf(fit["x_net"] - 1, mu, mu)
mass = stats.skellam.pmf(fit["x_net"], mu, mu)
n_windows_fit = len(fit)
uniforms = pit_rng.random(n_windows_fit)
fit["pit"] = below + uniforms * mass
fit["z"] = fit["x_net"] / np.sqrt(fit["expected"])
n_fit = len(fit)
histogram, edges = np.histogram(fit["pit"], bins=10, range=(0, 1))
ks = stats.kstest(fit["pit"], "uniform")
tail_rows = []
for central in [0.90, 0.98, 0.998]:
    lower_tail = (1 - central) / 2
    outside = (fit["pit"] < lower_tail) | (fit["pit"] > 1 - lower_tail)
    observed_rate = outside.mean()
    tail_rows.append({"central interval": f"{central:.1%}", "nominal outside": 1 - central,
                      "observed outside": observed_rate, "ratio": observed_rate / (1 - central)})
tails = pd.DataFrame(tail_rows).set_index("central interval")
tails.to_csv(OUT / "x_net_skellam_tails.csv")
z_var = fit["z"].var()
z_kurt = stats.kurtosis(fit["z"])
median_expected = fit["expected"].median()
skellam_kurt = 1 / median_expected
print(f"{n_fit} thirty-minute windows. PIT Kolmogorov-Smirnov statistic {ks.statistic:.3f} (p = {ks.pvalue:.2g}).")
print(f"Standardised x_net: variance {z_var:.3f} (Skellam: 1), excess kurtosis {z_kurt:.2f} "
      f"(Skellam at the median window intensity: about {skellam_kurt:.2f})")
tails.round(4)
''')

nb.code(r'''
figure, axes = plt.subplots(1, 3, figsize=(15, 4.4))
axes[0].bar(edges[:-1], histogram / n_fit, width=0.1, align="edge", color="#1f5fa8", edgecolor="white")
axes[0].axhline(0.1, color="#c0392b", ls="--", label="uniform (model correct)")
axes[0].set_xlabel("PIT of x_net under the fitted Skellam")
axes[0].set_ylabel("share of windows")
axes[0].set_title("Body: PIT histogram, 30-minute windows")
axes[0].legend()
grid = np.linspace(-5, 5, 201)
density = stats.norm.pdf(grid)
z_bins = np.arange(-5.25, 5.3, 0.5)
axes[1].hist(fit["z"], bins=z_bins, density=True, color="#1f5fa8", alpha=0.75,
             label="empirical x_net / sqrt(E)")
axes[1].plot(grid, density, color="#c0392b", lw=1.6, label="fitted Skellam (standardised, ~ normal)")
axes[1].set_xlabel("standardised net crossings")
axes[1].set_title("Body: distribution of x_net")
axes[1].legend(fontsize=8)
thresholds = np.arange(0.5, 5.01, 0.25)
empirical_tail = [(fit["z"].abs() >= k).mean() for k in thresholds]
model_tail = []
for k in thresholds:
    root_expected = np.sqrt(fit["expected"])
    reach = np.ceil(k * root_expected)
    outside_prob = 2 * stats.skellam.sf(reach - 1, mu, mu)
    average_outside = outside_prob.mean()
    model_tail.append(average_outside)
axes[2].semilogy(thresholds, empirical_tail, marker="o", color="#1f5fa8", label="empirical")
axes[2].semilogy(thresholds, model_tail, marker=".", color="#c0392b", label="fitted Skellam")
axes[2].set_xlabel("k (standard deviations)")
axes[2].set_ylabel("P(|x_net| >= k sqrt(E))")
axes[2].set_title("Tails")
axes[2].legend()
figure.tight_layout()
saved = save_figure(figure, FIGURES, "chart6_x_net_vs_skellam")
''')

nb.md(r'''
## 7 · §3.5 Benchmark: $\sigma_{gc}$ against close-to-close and Parkinson

All estimators are daily variances in log units per session-day, on the same 240 sessions:
* **GC corrected / raw**: $b_t^2\,(N/t)/\text{Close}_{t-1}^2$ from the primary count;
* **close-to-close**: $r_{cc}^2$ (includes the overnight move);
* **Parkinson**: $(\ln H/L)^2/(4\ln2)$ on the session's high and low;
* **RV 1-min, RV 5-min**: sums of squared returns (Louis's Method 3 uses 1-minute);
* **bipower 5-min**: $\tfrac{\pi}{2}\sum|r_i||r_{i-1}|$, a jump-robust estimate of the continuous variance and the reference for "holding up through jumps".

Jump days follow the rule fixed in Part 1. **Criterion A6** needs at least 10 in the minute sample.
''')

nb.code(r'''
reference_price = sessions["prev_close"]
t_days = sessions["t_days"]
estimates = pd.DataFrame(index=sessions.index)
estimates["GC corrected"] = (crossings["b"] ** 2) * crossings["rate_hl_corrected"] / reference_price ** 2
estimates["GC raw"] = (crossings["b"] ** 2) * crossings["rate_hl_raw"] / reference_price ** 2
estimates["close-to-close"] = sessions["log_return"] ** 2
estimates["Parkinson"] = sessions["parkinson"] / t_days
estimates["RV 1-min"] = sessions["rv_1min"] / t_days
estimates["RV 5-min"] = sessions["rv_5min"] / t_days
estimates["bipower 5-min"] = sessions["bv_5min"] / t_days
jump = sessions["jump_day"].astype(bool)
n_jump = jump.sum()
n_ordinary = (~jump).sum()
print(f"Jump days in the minute sample: {n_jump} (criterion A6 needs >= 10); ordinary days: {n_ordinary}")
annual_vol = np.sqrt(estimates * YEARS)
annual_vol.describe().round(4)
''')

nb.md(r'''
### 7a · Agreement on ordinary days, divergence on jump days (criterion A7)

Each estimator is set against bipower variation as $\log(\hat\sigma/\hat\sigma_{BV})$, by group. On ordinary days broad agreement is expected; a large gap there would point to an implementation problem. The **jump-day distortion** is the jump-day median minus the ordinary-day median. GC "holds up" (A7) if its distortion is smaller in absolute value than both close-to-close and Parkinson.
''')

nb.code(r'''
variance_ratio = estimates.div(estimates["bipower 5-min"], axis=0)
log_ratio = 0.5 * np.log(variance_ratio)
log_ratio = log_ratio.replace([np.inf, -np.inf], np.nan)
ordinary_median = log_ratio[~jump].median()
jump_median = log_ratio[jump].median()
distortion = jump_median - ordinary_median
ordinary_spread = log_ratio[~jump].std()
agreement = pd.DataFrame({"ordinary days: median log(sigma / sigma_BV)": ordinary_median,
                          "jump days: median log(sigma / sigma_BV)": jump_median,
                          "jump-day distortion": distortion,
                          "ordinary-day s.d. of log ratio": ordinary_spread})
agreement = agreement.drop(index="bipower 5-min")
agreement.to_csv(OUT / "estimator_agreement_jump_vs_ordinary.csv")
gc_distortion = abs(distortion["GC corrected"])
cc_distortion = abs(distortion["close-to-close"])
pk_distortion = abs(distortion["Parkinson"])
a7_pass = gc_distortion < cc_distortion and gc_distortion < pk_distortion
print(f"A7: |distortion| GC {gc_distortion:.3f}, close-to-close {cc_distortion:.3f}, Parkinson {pk_distortion:.3f} "
      f"-> GC smaller than both: {a7_pass}")
agreement.round(3)
''')

nb.md(r'''
### 7b · Time series on one axis, with jump days marked (chart 5)

All three estimators use the same 5-session window, so the comparison is like for like.
''')

nb.code(r'''
rolling_variance = estimates[["GC corrected", "close-to-close", "Parkinson"]].rolling(5).mean()
rolling_vol = np.sqrt(rolling_variance * YEARS) * 100
figure, axis = plt.subplots(figsize=(12, 4.8))
colors = {"GC corrected": "#1f5fa8", "close-to-close": "#c0392b", "Parkinson": "#27ae60"}
for column, color in colors.items():
    axis.plot(rolling_vol.index, rolling_vol[column], color=color, lw=1.4, label=f"{column}, 5-session window")
jump_dates = sessions.index[jump]
for date in jump_dates:
    axis.axvline(date, color="#c0392b", alpha=0.12, lw=2)
axis.set_ylabel("annualised volatility (%)")
axis.set_title("sigma_gc, close-to-close and Parkinson across 2025 (shaded lines: jump days)")
axis.legend()
saved = save_figure(figure, FIGURES, "chart5_estimators_with_jump_days")
''')

nb.md(r'''
### 7c · Forecasting next-session realised volatility (criterion A8)

Forecasting is a fairer test than agreement with each other (§3.5). The target is the next session's 5-minute realised variance; 1-minute RV is used as a second target. Each estimator forecasts with its own trailing average over $k\in\{1,5,21\}$ sessions, so sample lengths are matched. Losses are QLIKE (robust to noise in the target) and MSE. Diebold–Mariano tests (Newey-West, 5 lags) compare each estimator with GC corrected at the same $k$. A negative statistic means GC has the lower loss. "Better" requires $p<0.05$.
''')

nb.code(r'''
next_date = sessions.index.to_series().shift(-1)
gap_days = (next_date - sessions.index.to_series()).dt.days
has_next = gap_days <= 4
targets = {"RV 5-min": estimates["RV 5-min"].shift(-1), "RV 1-min": estimates["RV 1-min"].shift(-1)}
competitors = ["GC corrected", "GC raw", "close-to-close", "Parkinson", "RV 1-min", "RV 5-min", "bipower 5-min"]
forecast_rows = []
for target_name, target in targets.items():
    for k in [1, 5, 21]:
        smoothed = estimates[competitors].rolling(k).mean()
        valid = has_next & target.notna() & smoothed.notna().all(axis=1) & (target > 0)
        gc_loss = qlike_loss(target[valid], smoothed.loc[valid, "GC corrected"])
        for name in competitors:
            forecast = smoothed.loc[valid, name]
            loss = qlike_loss(target[valid], forecast)
            error = (target[valid] - forecast) * YEARS
            mse = (error ** 2).mean()
            if name == "GC corrected":
                statistic, p_value = np.nan, np.nan
            else:
                mean_difference, statistic, p_value = diebold_mariano(gc_loss, loss, 5)
            n_obs = valid.sum()
            mean_loss = loss.mean()
            forecast_rows.append({"target": target_name, "k": k, "estimator": name, "mean QLIKE": mean_loss,
                                  "MSE (annual var units)": mse, "DM stat (GC - this)": statistic,
                                  "DM p-value": p_value, "n": n_obs})
forecasts = pd.DataFrame(forecast_rows).set_index(["target", "k", "estimator"])
forecasts.to_csv(OUT / "forecast_comparison.csv")
forecasts.loc["RV 5-min"].round(4)
''')

nb.code(r'''
ranking = forecasts["mean QLIKE"].groupby(level=["target", "k"]).rank()
forecasts["QLIKE rank"] = ranking
gc_rank = forecasts.xs("GC corrected", level="estimator")[["mean QLIKE", "QLIKE rank"]]
significant = forecasts[(forecasts["DM p-value"] < 0.05)]
gc_better = significant[significant["DM stat (GC - this)"] < 0]
gc_worse = significant[significant["DM stat (GC - this)"] > 0]
better_list = gc_better.index.get_level_values("estimator")
worse_list = gc_worse.index.get_level_values("estimator")
print("GC corrected's QLIKE rank among 7 estimators, by target and window:")
gc_rank_view = gc_rank.round(4)
display(gc_rank_view)
better_set = set(better_list)
worse_set = set(worse_list)
better_names = sorted(better_set)
worse_names = sorted(worse_set)
print("Significantly beaten by GC corrected somewhere (DM p < 0.05):")
print(better_names)
print("Significantly better than GC corrected somewhere (DM p < 0.05):")
print(worse_names)
''')

nb.md(r'''
### 7d · Forecasting after jump days, and estimator noise at matched sample length

The claim is about robustness, so this repeats the next-session forecast for sessions that **follow** a jump day ($k=5$, 5-minute RV target). Then comes the estimator noise from Part 1's simulation, where the true $\sigma$ is known, at a sample length of one session.
''')

nb.code(r'''
k = 5
target = targets["RV 5-min"]
smoothed = estimates[competitors].rolling(k).mean()
after_jump = jump.shift(1, fill_value=False)
rows = []
for group_name, group in [("after a jump day", after_jump), ("after an ordinary day", ~after_jump)]:
    valid = group & target.notna() & has_next & smoothed.notna().all(axis=1) & (target > 0)
    for name in competitors:
        loss = qlike_loss(target[valid], smoothed.loc[valid, name])
        mean_loss = loss.mean()
        n_obs = valid.sum()
        rows.append({"group": group_name, "estimator": name, "mean QLIKE": mean_loss, "n": n_obs})
after_table = pd.DataFrame(rows).pivot(index="estimator", columns="group", values="mean QLIKE")
after_table.to_csv(OUT / "forecast_after_jump_days.csv")
noise = pd.read_csv(OUTPUTS / "part1" / "estimator_noise_one_session.csv", index_col="estimator")
after_view = after_table.round(4)
display(after_view)
print("Part 1 simulation, one session of noise-free 1-minute data: s.d. of sigma_hat / sigma")
noise.round(3)
''')

nb.md(r'''
## 8 · Reading of Weeks 7–8

**§3.4: do up and down counts behave as independent Poisson variables? (question 4, criterion A5)**
* **Symmetry holds.** 9,821 up against 9,886 down crossings, an up share of 49.8% (binomial $p=0.65$). The median session is exactly 50/50. Symmetric Skellam legs are a fair description of SPY 2025.
* **Sequence independence mostly holds.** Crossing Efficiency is **1.15** at 30 minutes and **1.17** at 60 minutes, inside the [0.80, 1.25] band. At the session level it's **1.49** (240 observations, so indicative only), just inside the "strongly dependent" line of 1.5. Above 1 means mild **trend**: within a day, crossings line up slightly more than a coin toss would.
* **Poisson dispersion fails.** Even after removing each day's level and the time-of-day profile, counts are **1.8–2.6×** more variable than Poisson. Down crossings in 60-minute windows reach 2.65. That's above the 2.0 line, so **falsification trigger 5 is met for overdispersion**. The cause is intensity that clusters inside the day: news bursts lift both directions together (residual correlation 0.53–0.65). The Skellam is conditionally right, but a single fixed $\lambda$ for a whole session understates how lumpy the arrivals are. The pricing results should be read with that caveat.
* **$x_{net}$ against the fitted Skellam.** In the body it's close (PIT KS 0.031; 9.7% outside the 90% interval against 10%, 2.0% outside the 98% interval against 2%). The **far tails are fatter**: 0.43% of windows fall outside the 99.8% interval, against 0.2%, and beyond 3 s.d. the excess grows to about 10×. Excess kurtosis is 1.04, against 0.23 for the Skellam. Same message: the shape is right where most of the probability is, and the extremes come from intensity bursts.
* **$\varphi$.** Median 1.02, 90% of sessions between 0.86 and 1.29. It's never ≤ 0, so the data-error flag never fires. The lag is verified: lagged $\varphi$ has no relation to the day's direction (Spearman −0.01, $p=0.88$), while same-day $\varphi$ is mechanically tied to it (0.85). $\varphi$ is lower in the high-volatility regime (0.97) than the low one (1.07), so down-crossings dominate when markets are stressed. That's the direction the framework's put skew assumes. With the sponsor's instruction, $\varphi$ doesn't enter the pricer here.

**§3.5: estimator benchmark (question 5, criteria A6–A8)**
* **Enough jump days (A6 passes):** 32 jump days in the minute sample.
* **Ordinary days agree,** as the roadmap expects. Against bipower variation, GC corrected sits +8% (log), RV 1-min +6%, Parkinson −1% and close-to-close −18%. The intraday estimators are within a few percent of each other. GC is as precise as 1-minute RV (s.d. of the log ratio 0.116 against 0.112), noisier than 5-minute RV (0.063), and far tighter than Parkinson (0.25) or close-to-close (1.14).
* **Jumps (A7 fails as written).** GC's jump-day distortion is −0.06, against **+0.74 for close-to-close**: the crossing count does hold up where close-to-close breaks. But Parkinson's distortion is −0.01, smaller than GC's, so the criterion (smaller than *both*) isn't met. Most 2025 jump days are overnight gaps, and both intraday estimators ignore the gap by construction. The claim is supported against close-to-close and not against Parkinson.
* **Forecasting (A8).** GC corrected has the **lowest QLIKE of all seven estimators at 1- and 5-session windows**, for both the 5-minute and 1-minute RV targets. At $k=1$ it beats every competitor significantly (DM $p\le0.02$), including 1- and 5-minute RV. At $k=5$ the wins over 1-minute RV and bipower are significant and the rest are ties. At $k=21$ nothing is distinguishable. Raw GC is worse than corrected at $k=1$ ($p=0.02$), so the Part 1 correction helps. **This is the study's strongest positive result for the crossing count.**
* **After jump days** every intraday estimator forecasts worse, and GC sits mid-pack. Close-to-close does best there, because carrying the gap into the forecast avoids under-predicting the next day.
''')
nb.md("## 9 · Summary for Part 4")

nb.code(r'''
adjusted_30 = dispersion.loc[("30 min", "n_up"), "adjusted dispersion"]
adjusted_30_down = dispersion.loc[("30 min", "n_down"), "adjusted dispersion"]
adjusted_60 = dispersion.loc[("60 min", "n_up"), "adjusted dispersion"]
adjusted_60_down = dispersion.loc[("60 min", "n_down"), "adjusted dispersion"]
worst_dispersion = max(adjusted_30, adjusted_30_down, adjusted_60, adjusted_60_down)
ce_30 = ce_table.loc["30 min", "Crossing Efficiency E[x^2]/E[N]"]
ce_60 = ce_table.loc["60 min", "Crossing Efficiency E[x^2]/E[N]"]
ce_session = ce_table.loc["session", "Crossing Efficiency E[x^2]/E[N]"]
phi_median_value = phi.median()
summary = pd.Series({"worst adjusted dispersion (30/60 min, N+ or N-)": worst_dispersion,
                     "Crossing Efficiency 30 min": ce_30, "Crossing Efficiency 60 min": ce_60,
                     "Crossing Efficiency session": ce_session, "up share of crossings": year_up_share,
                     "median phi (lag 5)": phi_median_value, "jump days in sample": n_jump,
                     "A7 GC distortion": distortion["GC corrected"],
                     "A7 close-to-close distortion": distortion["close-to-close"],
                     "A7 Parkinson distortion": distortion["Parkinson"], "A7 pass": a7_pass,
                     "PIT KS statistic (30 min)": ks.statistic})
summary.to_csv(OUT / "part3b_summary.csv", header=["value"])
summary.to_frame("value")
''')

nb.save()
