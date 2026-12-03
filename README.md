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

<p align="center"><img src="paper/pages/page-01.png" width="860" alt="Page 1 of 15 of the paper"></p>

<p align="center"><img src="paper/pages/page-02.png" width="860" alt="Page 2 of 15 of the paper"></p>

<p align="center"><img src="paper/pages/page-03.png" width="860" alt="Page 3 of 15 of the paper"></p>

<p align="center"><img src="paper/pages/page-04.png" width="860" alt="Page 4 of 15 of the paper"></p>

<p align="center"><img src="paper/pages/page-05.png" width="860" alt="Page 5 of 15 of the paper"></p>

<p align="center"><img src="paper/pages/page-06.png" width="860" alt="Page 6 of 15 of the paper"></p>

<p align="center"><img src="paper/pages/page-07.png" width="860" alt="Page 7 of 15 of the paper"></p>

<p align="center"><img src="paper/pages/page-08.png" width="860" alt="Page 8 of 15 of the paper"></p>

<p align="center"><img src="paper/pages/page-09.png" width="860" alt="Page 9 of 15 of the paper"></p>

<p align="center"><img src="paper/pages/page-10.png" width="860" alt="Page 10 of 15 of the paper"></p>

<p align="center"><img src="paper/pages/page-11.png" width="860" alt="Page 11 of 15 of the paper"></p>

<p align="center"><img src="paper/pages/page-12.png" width="860" alt="Page 12 of 15 of the paper"></p>

<p align="center"><img src="paper/pages/page-13.png" width="860" alt="Page 13 of 15 of the paper"></p>

<p align="center"><img src="paper/pages/page-14.png" width="860" alt="Page 14 of 15 of the paper"></p>

<p align="center"><img src="paper/pages/page-15.png" width="860" alt="Page 15 of 15 of the paper"></p>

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
