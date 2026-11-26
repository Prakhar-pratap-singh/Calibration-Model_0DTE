# Gamma Capture calibration — SPY 2025

**Lehigh University MFE · Fall 2026 · Three-month plan to test Gamma Capture**
Sponsor: Louis Pellathy (Gamma Capture) · Student: Prakhar Singh

This repository carries out the sponsor's twelve-week plan (*Three Month Plan to Test Gamma Capture*) on SPY one-minute
bars for calendar 2025. Each roadmap stage has its own notebook, with its outputs saved in it. Every number in the
report traces to a file in `outputs/`.

**Sponsor instruction for this calibration.** $\lambda(K)=\lambda_0+K_{add}+n\varphi$ is run with $K_{add}=0$ and
the $\varphi$ term set to 0, so $\lambda(K)=\lambda_{0,t}$, a daily calculation that differs each day. Here
$\lambda_{0,t}$ is the previous session's corrected crossing rate, rescaled to today's barrier.

## Headline results

| | Result |
|---|---|
| Counter | The roadmap's §3.2 code (rung changes, no hysteresis) doesn't satisfy $\sigma=b\sqrt\lambda$. The **re-centering counter** the derivation and the User Manual describe does. |
| Recovery (Q1) | $\sigma_{gc}$ recovers known volatility within 0.92% on simulated data, and within 0.2% on minute bars after the undercount correction |
| $N$ vs $\lambda_0=120$ (Q3, Q7) | Median session at 0.52 of 120. 40% of 2025 close-to-close variance was overnight, which the intraday count can't see. The gap still predicts next-session volatility (Spearman 0.63). |
| Forecasting (§3.5) | Best one- and five-session volatility forecast of seven estimators (QLIKE, Diebold–Mariano) |
| Pricing (Q8) | Beats Black-Scholes with 21-day realised vol (session MSE 2.39 against 2.92, $p=0.022$). Ties BS with the previous session's 1-minute RV ($p=0.28$). |
| Where it breaks | Crossing arrivals are 1.8–2.6× more variable than Poisson; tails are fatter than the Skellam; realised payoffs carry a put skew a flat $\lambda(K)$ can't produce |

Full write-up: **[`report/REPORT.md`](report/REPORT.md)**. Acceptance criteria (fixed before any SPY data):
[`docs/acceptance_criteria.md`](docs/acceptance_criteria.md). Progress by roadmap week:
[`progress/GC_Project_Progress.xlsx`](progress/GC_Project_Progress.xlsx).

## Week by week

| Roadmap weeks | Notebook | What it covers |
|---|---|---|
| 1–2 (Part 1) | [`week01_02_part1_model_comparison`](notebooks/week01_02_part1_model_comparison.ipynb) | §1.1–1.7: theory, simulated recovery test, both counters, Skellam vs BS, minute-bar undercount, acceptance criteria |
| 3 (Part 2) | [`week03_01_download_data_colab`](notebooks/week03_01_download_data_colab.ipynb) (`.py` copy alongside) | §2.1–2.2: scripted Dukascopy download (bid and ask), Yahoo daily/VIX, session check, spot check |
| 3–4 (Part 2) | [`week03_04_part2_data_cleaning`](notebooks/week03_04_part2_data_cleaning.ipynb) | §2.3–2.7: time zone, sessions, gaps, dividends, storage, daily series, jump days, data quality report |
| 5–6 (Part 3) | [`week05_06_part3_counter_and_b`](notebooks/week05_06_part3_counter_and_b.ipynb) | §3.1–3.3: counter tests, $b$ series, $N$ against $\lambda_0$, $b$ sweep, window, anchor, fixed $b$ |
| 7–8 (Part 3) | [`week07_08_part3_skellam_and_benchmarks`](notebooks/week07_08_part3_skellam_and_benchmarks.ipynb) | §3.4–3.5: directional counts, Poisson and independence, $\varphi$, $x_{net}$ fit, estimator benchmark |
| 9–10 (Part 3) | [`week09_10_part3_pricing`](notebooks/week09_10_part3_pricing.ipynb) | §3.6 status, §3.7 pricing test against both BS baselines |
| 11–12 (Part 4) | [`week11_12_part4_findings`](notebooks/week11_12_part4_findings.ipynb) | §4.1–4.5: scorecard, falsification, ten questions, charts, next steps |

## Running it

**Google Colab.** Open any notebook from GitHub (File → Open notebook → GitHub) and run all. The setup cell
clones this repository, data included, into `/content`. If the repository is private, upload the zip to Colab and
unzip it to `/content/gamma-capture-calibration` first. The notebooks are self-contained: every function they use is
defined in its own cell.

**PyCharm, VS Code or Jupyter on a laptop.**
```bash
pip install -r requirements.txt
pytest -q tests/                      # 22 unit tests, including the four roadmap 3.2 hand cases
jupyter notebook notebooks/           # or open the notebooks in PyCharm and run them in order
```
Run the notebooks in week order: each one reads what the previous ones saved. Every notebook already has its outputs
saved, so they can be read without running anything.

**Rebuilding.** The code lives in one place, `src/gclib.py` (the download notebook's code lives in its builder, `tools/nbspec/week03_01_download.py`). The notebooks are generated from it by
`tools/nbspec/*.py`, then executed with `tools/run_notebook.py`, and `tools/build_report.py` regenerates the report:
```bash
for spec in tools/nbspec/week*.py; do python "$spec"; done
python tools/check_coding_rules.py notebooks/*.ipynb src/gclib.py    # one function per cell, no nested calls
for nb in notebooks/week0[1-9]*part*.ipynb notebooks/week1*.ipynb; do python tools/run_notebook.py "$nb"; done
python tools/build_report.py && python tools/build_progress_workbook.py
```

## Repository map

```
data/raw/            the Dukascopy exports exactly as received (gzip), SHA-256 of the uploads, second-source closes
data/processed/      clean minute store by month, sessions_2025.csv, daily_inputs.csv, crossings_2025.csv, jump_days.csv
docs/                acceptance criteria (Part 1), Part 1 memo, data quality report (Part 2)
notebooks/           one notebook per roadmap stage, outputs saved
outputs/part1-3/     every table the notebooks produce; outputs/figures/ every chart
report/REPORT.md     the Part 4 report
progress/            GC_Project_Progress.xlsx, the roadmap week by week with status and results
src/gclib.py         all functions (counters, calendar, cleaning, estimators, Skellam and BS pricers, statistics)
tests/               pytest suite
tools/               notebook builder and runner, coding-rules check, report and workbook builders
```

## Data notes

* **Source:** Dukascopy `spyususd` CFD, 1-minute, **bid only** (the export has no ask or mid). It covers 240 of 250
  NYSE sessions. The missing 10 are 15 January and the last trading day of nine months, lost to the downloader's
  exclusive end date. `week03_01` fixes this; re-run it to fill the gaps.
* **Not available:** 2025 SPY option chains and VIX. §3.6 and the implied-vol baseline are therefore untested. Put
  CBOE's `VIX_History.csv` at `data/raw/vix_daily.csv` and the pricing notebook adds a BS-VIX baseline automatically.
* Processed tables are Parquet when `pyarrow` is installed (Colab) and gzip CSV otherwise.
