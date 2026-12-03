"""Build the figures of paper/gamma_capture_spy2025.tex from the saved outputs of the study.

Every figure is drawn from files in outputs/ and data/processed/, so the paper cannot drift from the notebooks.
Run from the repository root:  python paper/make_figures.py
"""
import glob
import os
import sys

import matplotlib

matplotlib.use("Agg")
import matplotlib.pyplot as plt
import matplotlib.ticker as mticker
import numpy as np
import pandas as pd
from matplotlib.colors import TwoSlopeNorm
from scipy import stats

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
sys.path.insert(0, os.path.join(ROOT, "src"))
import gclib  # noqa: E402

FIG = os.path.join(ROOT, "paper", "figures")
os.makedirs(FIG, exist_ok=True)
P1 = os.path.join(ROOT, "outputs", "part1")
P3 = os.path.join(ROOT, "outputs", "part3")
PROC = os.path.join(ROOT, "data", "processed")

BLUE, RED, ORANGE, GREEN, PURPLE, GREY, LIGHT = "#0072B2", "#D55E00", "#E69F00", "#009E73", "#CC79A7", "#555555", "#9ecae1"
plt.rcParams.update({
    "font.family": "STIXGeneral", "mathtext.fontset": "stix",
    "font.size": 8.5, "axes.titlesize": 9, "axes.labelsize": 8.5, "legend.fontsize": 7.5, "xtick.labelsize": 7.5,
    "ytick.labelsize": 7.5, "axes.spines.top": False, "axes.spines.right": False, "axes.grid": True,
    "grid.alpha": 0.25, "grid.linewidth": 0.5, "legend.frameon": False, "lines.linewidth": 1.2,
    "figure.dpi": 150, "savefig.bbox": "tight", "savefig.pad_inches": 0.03, "pdf.fonttype": 42,
})
WIDE = 6.6


def save(fig, name):
    fig.savefig(os.path.join(FIG, name + ".pdf"))
    fig.savefig(os.path.join(FIG, name + ".png"), dpi=170)
    plt.close(fig)
    print("wrote", name)


def panel(ax, letter, title):
    ax.set_title(f"({letter}) {title}", loc="left")


def heat(ax, table, fmt, cmap, norm=None, vmin=None, vmax=None, text_size=6.5, dark=None):
    values = table.to_numpy(dtype=float)
    image = ax.imshow(values, cmap=cmap, norm=norm, vmin=vmin, vmax=vmax, aspect="auto")
    ax.set_xticks(range(table.shape[1]))
    ax.set_xticklabels(table.columns)
    ax.set_yticks(range(table.shape[0]))
    ax.set_yticklabels(table.index)
    ax.grid(False)
    for spine in ax.spines.values():
        spine.set_visible(False)
    for i in range(table.shape[0]):
        for j in range(table.shape[1]):
            v = values[i, j]
            if np.isnan(v):
                continue
            rgba = image.cmap(image.norm(v))
            luminance = 0.299 * rgba[0] + 0.587 * rgba[1] + 0.114 * rgba[2]
            ax.text(j, i, fmt(v), ha="center", va="center", fontsize=text_size,
                    color="white" if luminance < 0.5 else "black")
    return image


# ---------------------------------------------------------------------------------------------------------------
# data
# ---------------------------------------------------------------------------------------------------------------
sessions = pd.read_csv(os.path.join(PROC, "sessions_2025.csv"), index_col="date", parse_dates=True)
crossings = pd.read_csv(os.path.join(PROC, "crossings_2025.csv"), index_col="date", parse_dates=True)
daily = pd.read_csv(os.path.join(PROC, "daily_inputs.csv"), index_col="date", parse_dates=True)
jumps = pd.read_csv(os.path.join(PROC, "jump_days.csv"), index_col="date", parse_dates=True)
parts = [pd.read_csv(f, parse_dates=["session_date"]) for f in sorted(glob.glob(os.path.join(PROC, "minute", "*.csv.gz")))]
clean = pd.concat(parts, ignore_index=True)
sessions["anchor"] = crossings["anchor"]
recovery = pd.read_csv(os.path.join(P1, "recovery_test.csv"))
cells = pd.read_csv(os.path.join(P1, "undercount_by_b_and_sigma.csv"))
curve = pd.read_csv(os.path.join(P1, "undercount_curve.csv"), index_col="rho")
theory = pd.read_csv(os.path.join(P1, "pricing_comparison_matched_inputs.csv"))
fixed = pd.read_csv(os.path.join(P3, "fixed_b_pooled_sigma.csv"))
sweep = pd.read_csv(os.path.join(P3, "b_sweep_by_session.csv"))
grid = pd.read_csv(os.path.join(P3, "pricing_grid.csv.gz"), parse_dates=["date"])
session_mse = pd.read_csv(os.path.join(P3, "pricing_session_mse.csv"), index_col="date", parse_dates=True)
forecasts = pd.read_csv(os.path.join(P3, "forecast_comparison.csv"), index_col=[0, 1, 2]).sort_index()
year = daily.loc["2025"]

# ---------------------------------------------------------------------------------------------------------------
# Fig 1: simulation, recovery heat map + undercount curve
# ---------------------------------------------------------------------------------------------------------------
fig, axes = plt.subplots(1, 3, figsize=(WIDE, 2.25), width_ratios=[1.05, 1.05, 1.25])
table = recovery.pivot(index="sigma", columns="b", values="pooled_over_input")
table.index = [f"{s:.0%}" for s in table.index]
table.columns = [f"{b:.2f}" for b in table.columns]
heat(axes[0], (table - 1) * 100, lambda v: f"{v:+.1f}", "RdBu_r", norm=TwoSlopeNorm(0, -5, 5))
axes[0].set_xlabel("barrier width $b$ (USD)")
axes[0].set_ylabel(r"input $\sigma$")
panel(axes[0], "a", r"$\hat\sigma_{gc}/\sigma-1$ (%)")
hl = cells.pivot(index="sigma", columns="b", values="high_low_ratio")
hl.index = [f"{s:.0%}" for s in hl.index]
hl.columns = [f"{b:.2f}" for b in hl.columns]
heat(axes[1], hl, lambda v: f"{v:.2f}", "cividis", vmin=0.55, vmax=1.0)
axes[1].set_xlabel("barrier width $b$ (USD)")
panel(axes[1], "b", "observed / true count")
axes[2].plot(curve.index, curve["high_low_ratio"], color=BLUE, label="high-low bracketing")
axes[2].fill_between(curve.index, curve["high_low_ratio"] - curve["high_low_ratio_sd"],
                     curve["high_low_ratio"] + curve["high_low_ratio_sd"], color=BLUE, alpha=0.15, lw=0)
axes[2].plot(curve.index, curve["closes_ratio"], color=RED, label="closes only")
axes[2].fill_between(curve.index, curve["closes_ratio"] - curve["closes_ratio_sd"],
                     curve["closes_ratio"] + curve["closes_ratio_sd"], color=RED, alpha=0.15, lw=0)
axes[2].scatter(cells["rho"], cells["high_low_ratio"], s=7, color=BLUE, zorder=3)
axes[2].scatter(cells["rho"], cells["closes_ratio"], s=7, color=RED, zorder=3)
axes[2].axvline(0.555, color=GREY, ls=":", lw=0.9)
axes[2].set_xscale("log")
axes[2].set_xticks([0.15, 0.3, 0.555, 1, 2])
axes[2].xaxis.set_major_formatter(mticker.FuncFormatter(lambda v, _: f"{v:g}"))
axes[2].xaxis.set_minor_formatter(mticker.NullFormatter())
axes[2].set_ylim(0, 1.08)
axes[2].set_xlabel(r"$\rho=\sigma_{1\mathrm{min}}/b$")
axes[2].legend(loc="lower left")
panel(axes[2], "c", r"collapse onto $\rho$")
fig.tight_layout(w_pad=0.6)
save(fig, "fig01_simulation")

# ---------------------------------------------------------------------------------------------------------------
# Fig 2: Skellam vs Black-Scholes with matched variance
# ---------------------------------------------------------------------------------------------------------------
fig, axes = plt.subplots(1, 3, figsize=(WIDE, 2.2))
spy = theory[theory["b"] == 0.74]
colors = {"1 day": BLUE, "3.25 h": GREEN, "2 h": ORANGE, "1 h": RED, "30 min": PURPLE}
for label, color in colors.items():
    part = spy[spy["time"] == label]
    axes[0].plot(part["strike"], part["gc_minus_bs"] * 100, color=color, label=label)
    axes[1].plot(part["moneyness_sd"], part["gc"] / part["bs"], color=color, label=label)
axes[0].axhline(0, color="black", lw=0.6)
axes[0].set_xlabel("strike (USD), spot = 600")
axes[0].set_ylabel("GC $-$ BS (cents)")
axes[0].legend(title="time to expiry", title_fontsize=7, fontsize=6.5)
panel(axes[0], "a", "price gap, $b=\\$0.74$")
axes[1].axhline(1, color="black", lw=0.6)
axes[1].set_xlim(-3.2, 3.2)
axes[1].set_ylim(0.7, 2.4)
axes[1].set_xlabel("moneyness (s.d. to expiry)")
axes[1].set_ylabel("GC / BS")
panel(axes[1], "b", "relative price")
gap = theory.groupby(["b", "time"])[["abs_gap_bs", "abs_gap_bachelier"]].max().reset_index()
one = gap[gap["time"] == "1 day"]
half = gap[gap["time"] == "30 min"]
axes[2].plot(one["b"], one["abs_gap_bachelier"], marker="s", ms=3, color=BLUE, label="|GC $-$ Bachelier|, 1 day")
axes[2].plot(one["b"], one["abs_gap_bs"], marker="o", ms=3, color=RED, label="|GC $-$ BS|, 1 day")
axes[2].plot(half["b"], half["abs_gap_bs"], marker="o", ms=3, color=RED, ls="--", label="|GC $-$ BS|, 30 min")
axes[2].set_xscale("log")
axes[2].set_yscale("log")
axes[2].set_xlabel("barrier width $b$ (USD)")
axes[2].set_ylabel("largest gap over strikes (USD)")
axes[2].legend(fontsize=6.3, loc="upper left")
panel(axes[2], "c", r"convergence as $b\to0$")
fig.tight_layout(w_pad=0.8)
save(fig, "fig02_skellam_vs_bs")

# ---------------------------------------------------------------------------------------------------------------
# Fig 3: the data: price, jump days, volatility
# ---------------------------------------------------------------------------------------------------------------
fig, axes = plt.subplots(2, 1, figsize=(WIDE, 3.3), sharex=True, height_ratios=[1, 1])
axes[0].plot(year.index, year["close"], color=BLUE)
axes[0].scatter(jumps.index, year.loc[jumps.index, "close"], s=10, color=RED, zorder=3, label="jump day (rule fixed in advance)")
axes[0].set_ylabel("SPY close, bid (USD)")
axes[0].legend(loc="lower right")
panel(axes[0], "a", "SPY 2025 and the 35 jump days")
axes[1].plot(sessions.index, sessions["rv5_annual"] * 100, color=LIGHT, lw=0.8, label="daily 5-minute realised vol")
axes[1].plot(sessions.index, sessions["rv5_annual"].rolling(21, min_periods=10).mean() * 100, color=BLUE,
             label="its 21-session mean")
axes[1].plot(sessions.index, sessions["sigma_21d_annual"] * 100, color=RED, ls="--",
             label=r"trailing 21-day close-to-close $\sigma_{21d}$")
axes[1].set_ylabel("annualised vol (%)")
axes[1].set_ylim(0, 105)
axes[1].legend(ncol=3, loc="upper right")
panel(axes[1], "b", "volatility profile")
fig.tight_layout(h_pad=0.5)
save(fig, "fig03_data")

# ---------------------------------------------------------------------------------------------------------------
# Fig 4: calibration over time
# ---------------------------------------------------------------------------------------------------------------
fig, axes = plt.subplots(3, 1, figsize=(WIDE, 4.6), sharex=True)
axes[0].plot(sessions.index, sessions["b_21d"], color=BLUE)
axes[0].axhline(0.74, color=GREY, ls=":", lw=0.9)
axes[0].text(sessions.index[2], 0.78, "roadmap reference 0.74 USD", fontsize=6.5, color=GREY)
axes[0].set_ylabel("$b_t$ (USD)")
panel(axes[0], "a", r"calibrated barrier $b_t=\sigma_{21d}\,C_{t-1}/\sqrt{120}$")
axes[1].plot(crossings.index, crossings["rate_hl_raw"], color=LIGHT, lw=0.8, label="observed, raw")
axes[1].plot(crossings.index, crossings["rate_hl_corrected"], color=BLUE, lw=1.0, label="observed, corrected")
axes[1].axhline(120, color=RED, lw=1.2, label=r"pinned $\lambda_0=120$")
jd = crossings[crossings["jump_day"]]
axes[1].scatter(jd.index, jd["rate_hl_corrected"], s=8, color=RED, zorder=3, label="jump day")
axes[1].set_yscale("log")
axes[1].set_yticks([5, 10, 30, 120, 400, 1000])
axes[1].set_ylim(4, 6000)
axes[1].yaxis.set_major_formatter(mticker.ScalarFormatter())
axes[1].set_ylabel("crossings per session")
axes[1].legend(ncol=4, loc="upper right", fontsize=6.8)
panel(axes[1], "b", "observed crossing rate against the pin")
ratio = crossings["ratio_corrected"]
axes[2].plot(ratio.index, ratio.rolling(21, min_periods=10).median(), color=BLUE, label="observed / 120, 21-session median")
rv_ratio = crossings["rv_implied_rate"] / 120
axes[2].plot(rv_ratio.index, rv_ratio.rolling(21, min_periods=10).median(), color=ORANGE, ls="--",
             label=r"$RV_t/\sigma^2_{21d}$, 21-session median")
axes[2].axhline(1, color=RED, lw=1.0)
axes[2].axhline(0.6, color=GREY, ls=":", lw=0.9)
axes[2].text(sessions.index[2], 0.64, "1 $-$ overnight share = 0.60", fontsize=6.5, color=GREY)
axes[2].set_ylabel("ratio")
axes[2].set_ylim(0, 2.6)
axes[2].legend(ncol=2, loc="upper right", fontsize=6.8)
panel(axes[2], "c", "where the calibration sits through the year")
fig.tight_layout(h_pad=0.4)
save(fig, "fig04_calibration_over_time")

# ---------------------------------------------------------------------------------------------------------------
# Fig 5: heat map month x time of day
# ---------------------------------------------------------------------------------------------------------------
windows = gclib.window_counts(clean, sessions, "b_21d", "high_low", 30)
full_days = sessions.index[sessions["bars"] == 390]
windows = windows[windows["date"].isin(full_days)].copy()
windows["month"] = windows["date"].dt.strftime("%b")
order = ["Jan", "Feb", "Mar", "Apr", "May", "Jun", "Jul", "Aug", "Sep", "Oct", "Nov", "Dec"]
slot_labels = [f"{(570 + 30 * w) // 60:02d}:{(570 + 30 * w) % 60:02d}" for w in range(13)]
month_slot = windows.groupby(["month", "window"])["n"].mean().unstack("window").reindex(order)
month_slot.columns = slot_labels
relative = month_slot / (120 / 13)
fig, axes = plt.subplots(1, 2, figsize=(WIDE, 2.9), width_ratios=[2.6, 1])
image = heat(axes[0], np.log2(relative), lambda v: f"{2 ** v:.1f}", "RdBu_r", norm=TwoSlopeNorm(0, -3, 3), text_size=5.8)
axes[0].set_xticklabels(slot_labels, rotation=60, ha="right")
axes[0].set_xlabel("30-minute slot (ET)")
panel(axes[0], "a", r"crossings $\div$ calibrated expectation ($120/13$ per slot)")
bar = fig.colorbar(image, ax=axes[0], fraction=0.035, pad=0.015, ticks=[-3, -2, -1, 0, 1, 2, 3])
bar.ax.set_yticklabels(["1/8", "1/4", "1/2", "1", "2", "4", "8"])
bar.ax.tick_params(labelsize=6.5)
day_total = windows.groupby("date")["n"].transform("sum")
windows["share"] = windows["n"] / day_total
profile = windows.groupby("window")["share"].mean()
axes[1].barh(range(13), profile * 100, color=BLUE)
axes[1].axvline(100 / 13, color=RED, ls="--", lw=1.0, label="flat clock")
axes[1].set_yticks(range(13))
axes[1].set_yticklabels(slot_labels, fontsize=6.3)
axes[1].invert_yaxis()
axes[1].set_xlabel("share of day's crossings (%)")
axes[1].legend(loc="center right")
panel(axes[1], "b", "intraday profile")
fig.tight_layout(w_pad=0.5)
save(fig, "fig05_heatmap_month_slot")

# ---------------------------------------------------------------------------------------------------------------
# Fig 6: sigma_gc against b
# ---------------------------------------------------------------------------------------------------------------
fig, axes = plt.subplots(1, 2, figsize=(WIDE, 2.3))
lo, hi = sessions["b_21d"].quantile(0.05), sessions["b_21d"].quantile(0.95)
rv5_pooled = np.sqrt((crossings["sigma_rv5_annual"] ** 2).mean())
for rule, color, name in [("high_low", BLUE, "high-low"), ("closes", RED, "closes only")]:
    part = fixed[fixed["rule"] == rule]
    axes[0].plot(part["b"], part["sigma_gc_corrected"] * 100, marker="o", ms=2.5, color=color, label=f"{name}, corrected")
    axes[0].plot(part["b"], part["sigma_gc_raw"] * 100, ls="--", color=color, alpha=0.7, label=f"{name}, raw")
axes[0].axvspan(lo, hi, color=GREEN, alpha=0.13, lw=0, label="calibrated $b_t$, 5–95%")
axes[0].axhline(rv5_pooled * 100, color="black", ls=":", lw=0.9, label="pooled 5-min RV")
axes[0].set_xscale("log")
axes[0].set_xticks([0.1, 0.2, 0.5, 1, 2, 3])
axes[0].xaxis.set_major_formatter(mticker.ScalarFormatter())
axes[0].xaxis.set_minor_formatter(mticker.NullFormatter())
axes[0].set_xlabel("fixed barrier width $b$ (USD)")
axes[0].set_ylabel(r"pooled 2025 $\sigma_{gc}$ (%)")
axes[0].legend(fontsize=6.2, ncol=2, loc="lower center")
axes[0].set_ylim(4, 17.5)
panel(axes[0], "a", r"$\sigma_{gc}$ against $b$, SPY 2025")
base = sweep[sweep["multiplier"] == 1.0].set_index(["date", "rule"])
for rule, color, name in [("high_low", BLUE, "high-low"), ("closes", RED, "closes only")]:
    part = sweep[sweep["rule"] == rule].copy()
    key = pd.MultiIndex.from_arrays([part["date"], part["rule"]])
    for column, style in [("sigma_gc_corrected", "-"), ("sigma_gc_raw", "--")]:
        rel = part[column].to_numpy() / base[column].reindex(key).to_numpy()
        med = pd.Series(rel).groupby(part["multiplier"].to_numpy()).median()
        axes[1].plot(med.index, med, style, marker="o" if style == "-" else None, ms=2.5, color=color,
                     alpha=1 if style == "-" else 0.7, label=f"{name}, {'corrected' if style == '-' else 'raw'}")
axes[1].axvline(1, color=GREEN, lw=1.2)
axes[1].axhline(1, color="black", lw=0.6)
axes[1].set_xscale("log")
axes[1].set_xticks([0.25, 0.5, 1, 2, 4])
axes[1].xaxis.set_major_formatter(mticker.ScalarFormatter())
axes[1].xaxis.set_minor_formatter(mticker.NullFormatter())
axes[1].set_xlabel("multiple $m$ of each session's $b_t$")
axes[1].set_ylabel(r"median $\sigma_{gc}(m b_t)/\sigma_{gc}(b_t)$")
axes[1].legend(fontsize=6.2)
panel(axes[1], "b", "per-session sweep around the calibrated $b_t$")
fig.tight_layout(w_pad=1.0)
save(fig, "fig06_sigma_vs_b")

# ---------------------------------------------------------------------------------------------------------------
# Fig 7: Skellam fit
# ---------------------------------------------------------------------------------------------------------------
fit = windows.copy()
fit["expected"] = fit.groupby("date")["n"].transform("mean") * fit.groupby("window")["n"].transform("mean") / fit["n"].mean()
fit = fit[fit["expected"] > 0.5].copy()
mu = fit["expected"] / 2
rng = np.random.default_rng(7)
fit["pit"] = stats.skellam.cdf(fit["x_net"] - 1, mu, mu) + rng.random(len(fit)) * stats.skellam.pmf(fit["x_net"], mu, mu)
fit["z"] = fit["x_net"] / np.sqrt(fit["expected"])
fig, axes = plt.subplots(1, 3, figsize=(WIDE, 2.2))
hist, edges = np.histogram(fit["pit"], bins=10, range=(0, 1))
axes[0].bar(edges[:-1], hist / len(fit), width=0.1, align="edge", color=BLUE, edgecolor="white", lw=0.5)
axes[0].axhline(0.1, color=RED, ls="--", lw=1.0, label="uniform")
axes[0].set_ylim(0, 0.15)
axes[0].set_xlabel(r"PIT of $x_{net}$")
axes[0].set_ylabel("share of windows")
axes[0].legend(loc="upper center")
panel(axes[0], "a", "body: PIT histogram")
ks = np.arange(0.5, 5.01, 0.25)
empirical = [(fit["z"].abs() >= k).mean() for k in ks]
model = [(2 * stats.skellam.sf(np.ceil(k * np.sqrt(fit["expected"])) - 1, mu, mu)).mean() for k in ks]
axes[1].semilogy(ks, empirical, marker="o", ms=2.5, color=BLUE, label="SPY 2025")
axes[1].semilogy(ks, model, color=RED, ls="--", label="fitted Skellam")
axes[1].set_xlabel("$k$ (s.d.)")
axes[1].set_ylabel(r"$P(|x_{net}|\geq k\sqrt{E})$")
axes[1].legend()
panel(axes[1], "b", "tails")
disp = pd.read_csv(os.path.join(P3, "poisson_dispersion.csv"), index_col=[0, 1])
labels = ["$N^+$\n30 min", "$N^-$\n30 min", "$N^+$\n60 min", "$N^-$\n60 min"]
vals = [disp.loc[("30 min", "n_up"), "adjusted dispersion"], disp.loc[("30 min", "n_down"), "adjusted dispersion"],
        disp.loc[("60 min", "n_up"), "adjusted dispersion"], disp.loc[("60 min", "n_down"), "adjusted dispersion"]]
axes[2].bar(labels, vals, color=[BLUE, RED, BLUE, RED], width=0.6)
axes[2].axhline(1, color="black", lw=0.9, label="Poisson")
axes[2].axhline(2, color=GREY, ls=":", lw=0.9, label="falsification line")
axes[2].legend(loc="upper left", fontsize=6.5)
for i, v in enumerate(vals):
    axes[2].text(i, v + 0.05, f"{v:.2f}", ha="center", fontsize=6.8)
axes[2].set_ylim(0, 3.6)
axes[2].set_ylabel("adjusted dispersion")
panel(axes[2], "c", "variance / mean")
fig.tight_layout(w_pad=0.8)
save(fig, "fig07_skellam_fit")

# ---------------------------------------------------------------------------------------------------------------
# Fig 8: estimators through the year + forecast losses;  Fig 9: comparison maps
# ---------------------------------------------------------------------------------------------------------------
ref, t_days = sessions["prev_close"], sessions["t_days"]
est = pd.DataFrame(index=sessions.index)
est["GC corrected"] = crossings["b"] ** 2 * crossings["rate_hl_corrected"] / ref ** 2
est["GC raw"] = crossings["b"] ** 2 * crossings["rate_hl_raw"] / ref ** 2
est["RV 1-min"] = sessions["rv_1min"] / t_days
est["RV 5-min"] = sessions["rv_5min"] / t_days
est["bipower 5-min"] = sessions["bv_5min"] / t_days
est["Parkinson"] = sessions["parkinson"] / t_days
est["close-to-close"] = sessions["log_return"] ** 2

fig, axes = plt.subplots(1, 2, figsize=(WIDE, 2.4), width_ratios=[1.7, 1])
roll = np.sqrt(est[["GC corrected", "close-to-close", "Parkinson"]].rolling(5).mean() * 252) * 100
for date in sessions.index[sessions["jump_day"].astype(bool)]:
    axes[0].axvline(date, color=RED, alpha=0.10, lw=1.5)
axes[0].plot(roll.index, roll["close-to-close"], color=RED, lw=0.9, label="close-to-close")
axes[0].plot(roll.index, roll["Parkinson"], color=GREEN, lw=0.9, label="Parkinson")
axes[0].plot(roll.index, roll["GC corrected"], color=BLUE, lw=1.3, label=r"$\sigma_{gc}$ (corrected)")
axes[0].set_ylabel("annualised vol, 5-session window (%)")
axes[0].legend(loc="upper right")
panel(axes[0], "a", "three estimators, jump days shaded")
names = ["GC corrected", "GC raw", "RV 1-min", "RV 5-min", "bipower 5-min", "Parkinson"]
q = forecasts.loc["RV 5-min"]["mean QLIKE"].unstack("k").reindex(names)
x = np.arange(len(names))
for i, (k, color) in enumerate([(1, BLUE), (5, ORANGE), (21, GREY)]):
    axes[1].bar(x + (i - 1) * 0.27, q[k], width=0.27, color=color, label=f"$k={k}$")
axes[1].set_xticks(x)
axes[1].set_xticklabels(["GC\ncorr.", "GC\nraw", "RV\n1 min", "RV\n5 min", "bi-\npower", "Park."], fontsize=6.5)
axes[1].set_ylabel("mean QLIKE (lower is better)")
axes[1].legend(ncol=3, loc="upper left", fontsize=6.5, columnspacing=0.8, handlelength=1.0)
axes[1].set_ylim(0, 0.72)
panel(axes[1], "b", "next-session forecast loss")
fig.tight_layout(w_pad=0.8)
save(fig, "fig08_estimators")

next_gap = (sessions.index.to_series().shift(-1) - sessions.index.to_series()).dt.days
target = est["RV 5-min"].shift(-1)
valid = (next_gap <= 4) & target.notna() & est.notna().all(axis=1) & (target > 0)
order_est = ["GC corrected", "GC raw", "RV 1-min", "RV 5-min", "bipower 5-min", "Parkinson", "close-to-close"]
loss = {name: gclib.qlike_loss(target[valid], est.loc[valid, name]) for name in order_est}


def dm_matrix(losses, names):
    out = pd.DataFrame(np.nan, index=names, columns=names)
    for a in names:
        for b in names:
            if a != b:
                out.loc[a, b] = gclib.diebold_mariano(losses[a], losses[b], 5)[1]
    return out


dm_est = dm_matrix(loss, order_est)
order_models = ["GC daily", "GC same-day (oracle)", "GC pinned 120", "BS realized prior day", "BS realized 21d"]
dm_price = dm_matrix({m: session_mse[m] for m in order_models}, order_models)
short_est = ["GC corr.", "GC raw", "RV 1m", "RV 5m", "bipower", "Parkinson", "close-close"]
short_models = ["GC daily", "GC oracle", "GC pin 120", "BS prior-day RV", "BS 21-day RV"]
fig, axes = plt.subplots(1, 2, figsize=(WIDE, 2.9), width_ratios=[1.25, 1], layout="constrained")
for ax, matrix, short, title, letter in [(axes[0], dm_est, short_est, "volatility forecasts ($k=1$, QLIKE)", "a"),
                                         (axes[1], dm_price, short_models, "0-DTE pricing (session MSE)", "b")]:
    shown = matrix.copy()
    shown.index, shown.columns = short, short
    image = heat(ax, shown, lambda v: f"{v:+.1f}" + ("*" if abs(v) > 1.96 else ""), "RdBu", norm=TwoSlopeNorm(0, -4.5, 4.5),
                 text_size=6.2)
    ax.set_xticklabels(short, rotation=40, ha="right")
    panel(ax, letter, title)
fig.colorbar(image, ax=axes, fraction=0.02, pad=0.01).ax.tick_params(labelsize=6.5)
save(fig, "fig09_comparison_maps")

# ---------------------------------------------------------------------------------------------------------------
# Fig 10: pricing error by moneyness; Fig 11: heat maps moneyness x time
# ---------------------------------------------------------------------------------------------------------------
otm = grid[grid["otm_type"] != "at spot"].copy()
edges = [0, 0.5, 1.0, 1.5, 2.0, 3.0, np.inf]
blabels = ["0–0.5", "0.5–1", "1–1.5", "1.5–2", "2–3", "3+"]
otm["dist"] = pd.cut(otm["moneyness"].abs(), edges, labels=blabels, right=False).astype(str)
otm["bucket"] = np.where(otm["otm_type"] == "put", "P ", "C ") + otm["dist"]
border = [f"P {l}" for l in blabels[::-1]] + [f"C {l}" for l in blabels]
models = ["GC daily", "BS realized prior day", "BS realized 21d"]
mcolor = {"GC daily": BLUE, "BS realized prior day": ORANGE, "BS realized 21d": RED}
mname = {"GC daily": r"GC daily $\lambda_{0,t}$", "BS realized prior day": "BS, prior-day 1-min RV", "BS realized 21d": "BS, 21-day close-to-close"}
for m in models:
    otm[f"err::{m}"] = otm[f"otm::{m}"] - otm["otm_payoff"]
ecols = [f"err::{m}" for m in models]
by_session = otm.groupby(["bucket", "date"])[ecols + ["otm_payoff"]].mean()
mean = by_session.groupby(level="bucket").mean().reindex(border)
se = (by_session.groupby(level="bucket").std() / np.sqrt(by_session.groupby(level="bucket").size().to_numpy()[:, None])).reindex(border)
payoff = otm.groupby("bucket")["otm_payoff"].mean().reindex(border)
fig, axes = plt.subplots(1, 2, figsize=(WIDE, 2.5), width_ratios=[1.25, 1])
x = np.arange(len(border))
for i, m in enumerate(models):
    axes[0].bar(x + (i - 1) * 0.27, mean[f"err::{m}"], width=0.27, yerr=1.96 * se[f"err::{m}"], color=mcolor[m],
                error_kw={"lw": 0.6, "capsize": 1.2}, label=mname[m])
axes[0].axhline(0, color="black", lw=0.6)
axes[0].axvline(5.5, color=GREY, lw=0.6, ls=":")
axes[0].set_xticks(x)
axes[0].set_xticklabels(border, rotation=55, ha="right", fontsize=6.5)
axes[0].set_ylabel("mean (price $-$ payoff), USD")
axes[0].set_ylim(-0.3, 1.3)
axes[0].legend(fontsize=6.5, loc="upper left")
panel(axes[0], "a", "dollar error by moneyness (95% CI)")
inner = border[1:-2]
for m in models:
    axes[1].plot(range(len(inner)), (otm.groupby("bucket")[f"err::{m}"].mean() / payoff).reindex(inner) * 100, marker="o", ms=2.5,
                 color=mcolor[m], label=mname[m])
axes[1].axhline(0, color="black", lw=0.6)
axes[1].set_xticks(range(len(inner)))
axes[1].set_xticklabels(inner, rotation=55, ha="right", fontsize=6.5)
axes[1].set_ylabel("mean error / mean payoff (%)")
axes[1].set_ylim(-100, 160)
panel(axes[1], "b", "relative error: the put-wing shortfall")
fig.tight_layout(w_pad=0.8)
save(fig, "fig10_pricing_moneyness")

times = ["09:30", "10:30", "12:00", "13:30", "15:00", "15:30"]
rows = [f"C {l}" for l in blabels[-2::-1]] + [f"P {l}" for l in blabels[:-1]]
short_name = {"GC daily": "GC daily", "BS realized prior day": "BS, prior-day RV", "BS realized 21d": "BS, 21-day RV"}
fig, axes = plt.subplots(1, 3, figsize=(WIDE, 2.9), sharey=True, layout="constrained")
for ax, m, letter in zip(axes, models, "abc"):
    cell_err = otm.groupby(["bucket", "time"])[f"err::{m}"].mean().unstack("time")
    cell_pay = otm.groupby(["bucket", "time"])["otm_payoff"].mean().unstack("time")
    rel = (cell_err / cell_pay).where(cell_pay > 0.01).reindex(index=rows, columns=times)
    image = heat(ax, rel * 100, lambda v: f"{v:+.0f}", "RdBu_r", norm=TwoSlopeNorm(0, -150, 150), text_size=5.8)
    ax.set_xticklabels(times, rotation=50, ha="right", fontsize=6.5)
    ax.set_yticklabels(rows, fontsize=6.5)
    panel(ax, letter, short_name[m])
axes[0].set_ylabel("moneyness bucket (s.d.)")
bar = fig.colorbar(image, ax=axes, fraction=0.018, pad=0.012)
bar.set_label("mean error / mean payoff (%)", fontsize=7)
bar.ax.tick_params(labelsize=6.5)
save(fig, "fig11_pricing_heatmap")

# ---------------------------------------------------------------------------------------------------------------
# Fig 12: pricing through the year
# ---------------------------------------------------------------------------------------------------------------
fig, axes = plt.subplots(1, 2, figsize=(WIDE, 2.4), width_ratios=[1.35, 1])
axes[0].plot(session_mse.index, (session_mse["BS realized 21d"] - session_mse["GC daily"]).cumsum(), color=RED,
             label="BS 21-day RV $-$ GC daily")
axes[0].plot(session_mse.index, (session_mse["BS realized prior day"] - session_mse["GC daily"]).cumsum(), color=ORANGE,
             label="BS prior-day RV $-$ GC daily")
axes[0].plot(session_mse.index, (session_mse["GC same-day (oracle)"] - session_mse["GC daily"]).cumsum(), color=GREY, ls="--",
             label="GC oracle $-$ GC daily")
axes[0].axhline(0, color="black", lw=0.6)
axes[0].set_ylabel("cumulative session-MSE difference")
axes[0].legend(fontsize=6.5, loc="center right")
panel(axes[0], "a", "where the pricing gain accrues (up = GC daily better)")
quarter = session_mse.index.to_period("Q").astype(str)
qmean = session_mse.groupby(quarter)[["GC daily", "BS realized prior day", "BS realized 21d"]].mean()
x = np.arange(len(qmean))
for i, m in enumerate(models):
    axes[1].bar(x + (i - 1) * 0.27, qmean[m], width=0.27, color=mcolor[m], label=mname[m])
axes[1].set_xticks(x)
axes[1].set_xticklabels([s.replace("2025", "") for s in qmean.index])
axes[1].set_yscale("log")
axes[1].set_ylabel("mean session MSE (log scale)")
panel(axes[1], "b", "by quarter")
fig.tight_layout(w_pad=0.8)
save(fig, "fig12_pricing_over_time")

# numbers quoted in the paper that are computed here
print("monthly relative crossings, min/max:", float(relative.min().min()), float(relative.max().max()))
print("profile first/last/min slot share:", profile.iloc[0], profile.iloc[-1], profile.min())
print(qmean.round(3))
print("cum diff final:", (session_mse["BS realized 21d"] - session_mse["GC daily"]).sum(),
      (session_mse["BS realized prior day"] - session_mse["GC daily"]).sum())
ex_april = session_mse[(session_mse.index < "2025-04-01") | (session_mse.index > "2025-05-15")]
print("ex Apr1-May15 mean MSE:", ex_april[["GC daily", "BS realized 21d", "BS realized prior day"]].mean().round(4).to_dict(),
      "DM vs 21d", gclib.diebold_mariano(ex_april["GC daily"], ex_april["BS realized 21d"], 5),
      "DM vs prior", gclib.diebold_mariano(ex_april["GC daily"], ex_april["BS realized prior day"], 5))
print(relative.round(2).to_string())
print(dm_est.round(2).to_string()); print(dm_price.round(2).to_string())
monthly = pd.DataFrame({"b": sessions["b_21d"], "N": crossings["exit_high_low_n"], "rate": crossings["rate_hl_corrected"],
                        "ratio": crossings["ratio_corrected"], "sig21": sessions["sigma_21d_annual"] * 100,
                        "siggc": crossings["sigma_gc_corrected"] * 100, "rv5": crossings["sigma_rv5_annual"] * 100})
mm = monthly.groupby(monthly.index.to_period("Q")).median()
mm["sessions"] = monthly.groupby(monthly.index.to_period("Q")).size()
mm["mse_gc"] = session_mse.groupby(session_mse.index.to_period("Q"))["GC daily"].mean()
mm["mse_bs21"] = session_mse.groupby(session_mse.index.to_period("Q"))["BS realized 21d"].mean()
mm["mse_bs1"] = session_mse.groupby(session_mse.index.to_period("Q"))["BS realized prior day"].mean()
print(mm.round(3).to_string())
