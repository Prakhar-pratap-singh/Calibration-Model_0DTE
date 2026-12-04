"""Charts and formula images for the slide decks, at slide size.

Every chart is drawn from the saved outputs of the study, so the slides use the same numbers as the paper.
Run from the repository root:
    python slides/make_slide_figures.py                    # Lehigh palette, 10-slide deck  -> slides/figures/
    SLIDE_THEME=gamma python slides/make_slide_figures.py  # Gamma Capture theme, 5-minute deck -> slides/figures_gamma/
One inch of figure equals 100 px on the 1920 x 1080 slide.
"""
import os
import sys

import matplotlib

matplotlib.use("Agg")
import matplotlib.pyplot as plt
import matplotlib.ticker as mticker
import numpy as np
import pandas as pd
from matplotlib.colors import LinearSegmentedColormap, TwoSlopeNorm

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
sys.path.insert(0, os.path.join(ROOT, "src"))

THEME = os.environ.get("SLIDE_THEME", "lehigh")
OUT = os.path.join(ROOT, "slides", "figures" if THEME == "lehigh" else "figures_gamma")
os.makedirs(OUT, exist_ok=True)
P1 = os.path.join(ROOT, "outputs", "part1")
P3 = os.path.join(ROOT, "outputs", "part3")
PROC = os.path.join(ROOT, "data", "processed")

# Lehigh palette (validated: lightness band, chroma, CVD and normal-vision separation all pass on #f7f6f5)
SURFACE = "#f7f6f5"
INK = "#1a120c"
INK2 = "#5a4d42"
GRID = "#e4ded7"
GC = "#9f4f16"        # Gamma Capture, the model under test
BS_PRIOR = "#35589c"  # Black-Scholes with the prior session's 1-minute RV
BS_21 = "#bf8a2a"     # Black-Scholes with 21-day close-to-close vol
NEUTRAL = "#b3a89d"
RED = "#ac1d15"
SHADE = "#efe3d3"     # the April shock band
ORACLE = "#d9d1c8"    # hatched oracle bar
MID = "#efece9"       # diverging midpoint
FONT = "Inter"
EMPH = "semibold"
if THEME == "gamma":
    # Gamma Capture theme: cream page, dark-brown ink, deep red accent (validated on #f4f1e7: all checks pass)
    SURFACE, INK, INK2, GRID = "#f4f1e7", "#281b11", "#5b4a3d", "#e3ddd0"
    GC, BS_PRIOR, BS_21, NEUTRAL, RED = "#9e3a32", "#35589c", "#a8792a", "#b5aa9b", "#8a2520"
    SHADE, ORACLE, MID, FONT, EMPH = "#e9dfcd", "#ddd5c8", "#ece6da", "Carlito", "bold"

plt.rcParams.update({
    "font.family": FONT, "mathtext.fontset": "cm",
    "font.size": 17, "axes.labelsize": 17, "xtick.labelsize": 16, "ytick.labelsize": 16, "legend.fontsize": 16,
    "axes.edgecolor": NEUTRAL, "axes.labelcolor": INK2, "xtick.color": INK2, "ytick.color": INK2,
    "axes.spines.top": False, "axes.spines.right": False, "axes.grid": True, "grid.color": GRID,
    "grid.linewidth": 1.0, "axes.axisbelow": True, "legend.frameon": False, "lines.linewidth": 2.6,
    "figure.facecolor": SURFACE, "axes.facecolor": SURFACE, "savefig.facecolor": SURFACE,
    "savefig.bbox": "tight", "savefig.pad_inches": 0.08,
})


def save(fig, name):
    path = os.path.join(OUT, name + ".png")
    fig.savefig(path, dpi=200)
    plt.close(fig)
    print("wrote", name)


# ---------------------------------------------------------------------------------------------------------------
# Slide 4: the minute-bar undercount collapses onto rho
# ---------------------------------------------------------------------------------------------------------------
curve = pd.read_csv(os.path.join(P1, "undercount_curve.csv"), index_col="rho")
cells = pd.read_csv(os.path.join(P1, "undercount_by_b_and_sigma.csv"))
fig, ax = plt.subplots(figsize=(8.4, 6.0))
for column, color, label in [("high_low_ratio", GC, "High-low bracketing"), ("closes_ratio", BS_PRIOR, "Closes only")]:
    sd = curve[column + "_sd"]
    ax.fill_between(curve.index, curve[column] - sd, curve[column] + sd, color=color, alpha=0.13, lw=0)
    ax.plot(curve.index, curve[column], color=color, label=label)
    ax.scatter(cells["rho"], cells[column], s=70, color=color, edgecolor=SURFACE, linewidth=2, zorder=3)
ax.axvline(0.555, color=INK2, ls=(0, (2, 3)), lw=1.6)
ax.annotate("SPY operating point\n" + r"$\rho=\sqrt{120/390}=0.555$", xy=(0.555, 0.08), xytext=(0.62, 0.08),
            fontsize=16, color=INK, va="bottom")
ax.text(1.55, 0.83, "High-low", color=INK, fontsize=16, fontweight=EMPH)
ax.text(0.2, 0.50, "Closes only", color=INK, fontsize=16, fontweight=EMPH)
ax.set_xscale("log")
ax.set_xticks([0.15, 0.3, 0.555, 1, 2])
ax.xaxis.set_major_formatter(mticker.FuncFormatter(lambda v, _: f"{v:g}"))
ax.xaxis.set_minor_formatter(mticker.NullFormatter())
ax.set_ylim(0, 1.05)
ax.yaxis.set_major_formatter(mticker.PercentFormatter(1.0, decimals=0))
ax.set_xlabel(r"$\rho=\sigma_{1\,\mathrm{min}}/b$  (log scale)")
ax.set_ylabel("Share of true crossings seen")
ax.legend(loc="lower left")
save(fig, "s04_undercount_rho")

# ---------------------------------------------------------------------------------------------------------------
# Slide 5: crossings per session against the pin of 120
# ---------------------------------------------------------------------------------------------------------------
crossings = pd.read_csv(os.path.join(PROC, "crossings_2025.csv"), index_col="date", parse_dates=True)
rate = crossings["rate_hl_corrected"]
fig, ax = plt.subplots(figsize=(10.4, 6.0))
ax.axvspan(pd.Timestamp("2025-04-01"), pd.Timestamp("2025-05-15"), color=SHADE, lw=0)
ax.text(pd.Timestamp("2025-04-04"), 2300, "April shock", fontsize=16, color=INK, fontweight=EMPH)
ax.plot(rate.index, rate, color=GC, lw=1.2, alpha=0.45, label="Corrected crossings, each session")
ax.plot(rate.index, rate.rolling(21, min_periods=10).median(), color=GC, lw=3.2, label="21-session median")
ax.axhline(120, color=BS_PRIOR, lw=2.4, ls=(0, (6, 3)))
ax.axhline(72, color=INK2, lw=1.6, ls=(0, (2, 3)))
ax.annotate(r"Pin $\lambda_0=120$", xy=(1.01, 120), xycoords=("axes fraction", "data"), va="center", fontsize=16,
            color=INK, annotation_clip=False)
ax.annotate("120 × 0.6\n(intraday share)", xy=(1.01, 60), xycoords=("axes fraction", "data"), va="center", fontsize=16,
            color=INK, annotation_clip=False)
ax.set_yscale("log")
ax.set_yticks([5, 10, 30, 72, 120, 400, 1000])
ax.yaxis.set_major_formatter(mticker.ScalarFormatter())
ax.yaxis.set_minor_formatter(mticker.NullFormatter())
ax.set_ylim(4, 4000)
ax.xaxis.set_major_formatter(matplotlib.dates.DateFormatter("%b"))
ax.set_xlim(pd.Timestamp("2025-01-01"), pd.Timestamp("2025-12-31"))
ax.set_ylabel("Crossings per session (log scale)")
ax.legend(loc="upper right", ncol=1)
save(fig, "s05_calibration_year")

# ---------------------------------------------------------------------------------------------------------------
# Slide 6: Poisson dispersion of directional counts
# ---------------------------------------------------------------------------------------------------------------
disp = pd.read_csv(os.path.join(P3, "poisson_dispersion.csv"), index_col=[0, 1])
labels = ["Up\n30 min", "Down\n30 min", "Up\n60 min", "Down\n60 min"]
values = [disp.loc[("30 min", "n_up"), "adjusted dispersion"], disp.loc[("30 min", "n_down"), "adjusted dispersion"],
          disp.loc[("60 min", "n_up"), "adjusted dispersion"], disp.loc[("60 min", "n_down"), "adjusted dispersion"]]
fig, ax = plt.subplots(figsize=(8.4, 6.0))
ax.bar(range(4), values, width=0.58, color=GC)
ax.axhline(1, color=BS_PRIOR, lw=2.4)
ax.axhline(2, color=INK2, lw=1.6, ls=(0, (2, 3)))
ax.annotate("Poisson = 1", xy=(1.01, 1), xycoords=("axes fraction", "data"), va="center", fontsize=16, color=INK,
            annotation_clip=False)
ax.annotate("Falsification\nline = 2", xy=(1.01, 2), xycoords=("axes fraction", "data"), va="center", fontsize=16,
            color=INK, annotation_clip=False)
for i, v in enumerate(values):
    ax.text(i, v - 0.08, f"{v:.2f}", ha="center", va="top", fontsize=18, color="white", fontweight=EMPH)
ax.set_xticks(range(4))
ax.set_xticklabels(labels)
ax.set_ylim(0, 3.2)
ax.grid(axis="x", visible=False)
ax.set_ylabel("Variance ÷ mean, after day level and\ntime-of-day profile are removed")
save(fig, "s06_dispersion")

# ---------------------------------------------------------------------------------------------------------------
# Slide 7: next-session forecast loss (QLIKE, k = 1)
# ---------------------------------------------------------------------------------------------------------------
forecasts = pd.read_csv(os.path.join(P3, "forecast_comparison.csv"), index_col=[0, 1, 2]).sort_index()
q1 = forecasts.loc[("RV 5-min", 1)]["mean QLIKE"]
names = ["GC corrected", "GC raw", "RV 1-min", "RV 5-min", "bipower 5-min", "Parkinson"]
shown = ["Crossing count, corrected", "Crossing count, raw", "Realized var., 1-min", "Realized var., 5-min",
         "Bipower var., 5-min", "Parkinson (high-low)"]
vals = q1.reindex(names).to_numpy()
fig, ax = plt.subplots(figsize=(10.0, 6.0))
y = np.arange(len(names))[::-1]
ax.barh(y, vals, height=0.62, color=[GC] + [NEUTRAL] * 5)
for yi, v in zip(y, vals):
    ax.text(v + 0.008, yi, f"{v:.3f}", va="center", fontsize=17, color=INK, fontweight=EMPH)
ax.set_yticks(y)
ax.set_yticklabels(shown, fontsize=17)
ax.get_yticklabels()[0].set_color(INK)
ax.set_xlim(0, 0.62)
ax.grid(axis="y", visible=False)
ax.set_xlabel("Mean QLIKE loss forecasting next-session RV (lower is better)")
save(fig, "s07_qlike")

# ---------------------------------------------------------------------------------------------------------------
# Slide 8: session MSE by model
# ---------------------------------------------------------------------------------------------------------------
session_mse = pd.read_csv(os.path.join(P3, "pricing_session_mse.csv"), index_col="date", parse_dates=True)
models = ["GC same-day (oracle)", "GC daily", "BS realized prior day", "GC pinned 120", "BS realized 21d"]
model_names = ["GC oracle (uses the future)", r"GC daily, $\lambda_{0,t}$", "BS, prior-day RV", "GC pinned, λ = 120", "BS, 21-day RV"]
colors = [ORACLE, GC, BS_PRIOR, NEUTRAL, BS_21]
means = session_mse[models].mean().to_numpy()
fig, ax = plt.subplots(figsize=(10.0, 6.0))
y = np.arange(len(models))[::-1]
bars = ax.barh(y, means, height=0.62, color=colors)
bars[0].set_hatch("//")
bars[0].set_edgecolor(NEUTRAL)
bars[0].set_linewidth(0)
for yi, v in zip(y, means):
    ax.text(v + 0.04, yi, f"{v:.2f}", va="center", fontsize=18, color=INK, fontweight=EMPH)
ax.set_yticks(y)
ax.set_yticklabels(model_names, fontsize=17)
ax.set_xlim(0, 3.5)
ax.grid(axis="y", visible=False)
ax.set_xlabel("Mean session MSE against the realized 16:00 payoff (lower is better)")
save(fig, "s08_session_mse")

# ---------------------------------------------------------------------------------------------------------------
# Slide 9a: heat map of GC daily's relative error by moneyness and time of day
# ---------------------------------------------------------------------------------------------------------------
grid = pd.read_csv(os.path.join(P3, "pricing_grid.csv.gz"), parse_dates=["date"])
otm = grid[grid["otm_type"] != "at spot"].copy()
edges = [0, 0.5, 1.0, 1.5, 2.0, 3.0, np.inf]
blabels = ["0–0.5", "0.5–1", "1–1.5", "1.5–2", "2–3", "3+"]
otm["dist"] = pd.cut(otm["moneyness"].abs(), edges, labels=blabels, right=False).astype(str)
otm["bucket"] = np.where(otm["otm_type"] == "put", "Put ", "Call ") + otm["dist"]
otm["err"] = otm["otm::GC daily"] - otm["otm_payoff"]
times = ["09:30", "10:30", "12:00", "13:30", "15:00", "15:30"]
rows = [f"Call {l}" for l in blabels[-2::-1]] + [f"Put {l}" for l in blabels[:-1]]
cell_err = otm.groupby(["bucket", "time"])["err"].mean().unstack("time")
cell_pay = otm.groupby(["bucket", "time"])["otm_payoff"].mean().unstack("time")
rel = (cell_err / cell_pay).where(cell_pay > 0.01).reindex(index=rows, columns=times) * 100
cmap = LinearSegmentedColormap.from_list("lehigh_div", [BS_PRIOR, MID, RED])
fig, ax = plt.subplots(figsize=(8.6, 5.9))
values = rel.to_numpy(dtype=float)
image = ax.imshow(values, cmap=cmap, norm=TwoSlopeNorm(0, -150, 150), aspect="auto")
for i in range(values.shape[0]):
    for j in range(values.shape[1]):
        v = values[i, j]
        if np.isnan(v):
            continue
        rgba = image.cmap(image.norm(v))
        luminance = 0.299 * rgba[0] + 0.587 * rgba[1] + 0.114 * rgba[2]
        ax.text(j, i, f"{v:+.0f}", ha="center", va="center", fontsize=15,
                color="white" if luminance < 0.5 else INK)
ax.set_xticks(range(len(times)))
ax.set_xticklabels(times)
ax.set_yticks(range(len(rows)))
ax.set_yticklabels([r + " s.d." for r in rows], fontsize=15)
ax.grid(False)
for spine in ax.spines.values():
    spine.set_visible(False)
ax.set_xlabel("Pricing time (ET)")
bar = fig.colorbar(image, ax=ax, fraction=0.04, pad=0.02, ticks=[-150, -75, 0, 75, 150])
bar.ax.tick_params(labelsize=14)
bar.outline.set_visible(False)
bar.set_label("Mean error ÷ mean payoff (%)", fontsize=15, color=INK2)
save(fig, "s09_heatmap_gc_daily")

# ---------------------------------------------------------------------------------------------------------------
# Slide 9b: where the pricing gain accrues through the year
# ---------------------------------------------------------------------------------------------------------------
fig, ax = plt.subplots(figsize=(7.4, 5.9))
ax.axvspan(pd.Timestamp("2025-04-01"), pd.Timestamp("2025-05-15"), color=SHADE, lw=0)
cum21 = (session_mse["BS realized 21d"] - session_mse["GC daily"]).cumsum()
cumprior = (session_mse["BS realized prior day"] - session_mse["GC daily"]).cumsum()
ax.plot(cum21.index, cum21, color=BS_21, lw=3.0)
ax.plot(cumprior.index, cumprior, color=BS_PRIOR, lw=3.0)
ax.axhline(0, color=INK2, lw=1.0)
ax.text(cum21.index[-1], cum21.iloc[-1] + 4, "vs BS, 21-day RV", ha="right", va="bottom", fontsize=16, color=INK,
        fontweight=EMPH)
ax.text(cumprior.index[-1], cumprior.iloc[-1] + 4, "vs BS, prior-day RV", ha="right", va="bottom", fontsize=16,
        color=INK, fontweight=EMPH)
ax.text(pd.Timestamp("2025-05-06"), 60, "April shock", rotation=90, ha="center", va="center", fontsize=16, color=INK,
        fontweight=EMPH)
ax.xaxis.set_major_formatter(matplotlib.dates.DateFormatter("%b"))
ax.xaxis.set_major_locator(matplotlib.dates.MonthLocator(bymonth=[1, 3, 5, 7, 9, 11]))
ax.set_xlim(pd.Timestamp("2025-01-01"), pd.Timestamp("2025-12-31"))
ax.set_ylabel("Cumulative MSE saved by GC daily")
save(fig, "s09_cumulative_gain")
print("final cumulative:", round(cum21.iloc[-1], 1), round(cumprior.iloc[-1], 1))
print(rel.round(0).to_string())


# ---------------------------------------------------------------------------------------------------------------
# Formula images, typeset with matplotlib's Computer Modern mathtext (transparent background)
# ---------------------------------------------------------------------------------------------------------------
def formula(name, tex, size=30, color=INK):
    fig = plt.figure(figsize=(0.01, 0.01))
    fig.text(0, 0, tex, fontsize=size, color=color)
    fig.savefig(os.path.join(OUT, name + ".png"), dpi=300, transparent=True, bbox_inches="tight", pad_inches=0.04)
    plt.close(fig)
    print("wrote", name)


formula("f_sigma_gc", r"$\sigma_{gc}=\frac{b\,\sqrt{N/t}\,\sqrt{252}}{S}$", 34)
formula("f_bridge", r"$\lambda=\frac{\sigma_{\$}^{2}}{b^{2}}$", 34)
formula("f_pricer", r"$C=\sum_{x}\,\max\left[(S+b\,x)-K,\;0\right]\,P_{\mathrm{Skellam}}\left(x;\,\frac{\lambda T}{2},\,\frac{\lambda T}{2}\right)$", 26)
formula("f_flat", r"$\lambda(K)=\lambda_0+K_{add}+n\varphi\;\;\longrightarrow\;\;\lambda(K)=\lambda_{0,t}$", 24)
formula("w_b", r"$b=\frac{\sigma_{21d}\,C_{t-1}}{\sqrt{\lambda_0}}=\frac{0.01036\times592.71}{\sqrt{120}}=\$0.560$", 24)
formula("w_lambda", r"$\lambda_{0,t}=\hat\lambda_{t-1}\left(\frac{b_{t-1}}{b_t}\right)^{2}=41.2\left(\frac{0.559}{0.560}\right)^{2}=41.0$", 24)
formula("w_sd", r"$b\,\sqrt{\lambda_{0,t}}=0.560\,\sqrt{41.0}=\$3.59$", 24)
formula("w_n", r"$N=29\;\;(18\ \mathrm{up},\ 11\ \mathrm{down})\;\;\longrightarrow\;\;\hat N=30.4$", 24)
formula("w_sigma", r"$\sigma_{gc}=\frac{0.560\,\sqrt{30.4}\,\sqrt{252}}{592.71}=8.3\%$", 24)
formula("w_pace", r"$\sqrt{30.4/120}=0.50$", 24)
formula("m_b", r"$b_t=\frac{\sigma_{21d}\,C_{t-1}}{\sqrt{\lambda_0}}$", 24)
formula("m_lambda", r"$\lambda_{0,t}=\hat\lambda_{t-1}\left(\frac{b_{t-1}}{b_t}\right)^{2}$", 24)
formula("m_rho", r"$\rho=\sigma_{1\,\mathrm{min}}/b$", 24)
