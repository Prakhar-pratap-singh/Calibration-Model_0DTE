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
| Paper (PDF) | [`paper/gamma_capture_spy2025.pdf`](paper/gamma_capture_spy2025.pdf), shown page by page below. LaTeX source and figures are in [`paper/`](paper/), and a searchable text version is in [`paper/PAPER.md`](paper/PAPER.md). |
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
Prakhar Singh · December 2026

[Download the PDF](paper/gamma_capture_spy2025.pdf) · [LaTeX source](paper/gamma_capture_spy2025.tex) · [Text version](paper/PAPER.md)
