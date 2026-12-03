# Status — Gamma Capture calibration, SPY 2025

**All four parts of the three-month plan are complete** (updated 2026-11-26). See `README.md`, `report/REPORT.md` and
`progress/GC_Project_Progress.xlsx`.

## Decisions
* Sample: **calendar 2025**, as the roadmap specifies (the Jan–Jun 2026 idea was dropped once the 2025 data arrived).
* Sponsor instruction: K_add = 0 and the phi term = 0, so lambda(K) = lambda_0,t daily. lambda_0,t is the previous usable
  session's corrected crossing rate, rescaled to today's barrier by lambda = sigma^2 / b^2.
* Counter: re-centering (first-exit) on high-low bracketed minute bars, with the simulation-based undercount
  correction. Closes-only and the roadmap's rung counter are reported alongside.
* Pricing is scored against the realised 16:00 payoff (no option chains); BS baselines use 21-day close-to-close vol
  and the previous session's 1-minute RV.

## Open items
1. 2025 SPY 0-DTE option chains: needed for §3.6, the implied-vol baseline and chart 7.
2. CBOE VIX file at `data/raw/vix_daily.csv` (the BS-VIX baseline then runs automatically).
3. Re-pull the 10 missing sessions with `notebooks/week03_01_download_data_colab.ipynb` (Dukascopy refuses Colab's
   servers; run it on a laptop).
4. Confirm with Louis: the daily lambda_0 definition, the $0.74 b reference, and which counter production uses.
5. Repository: https://github.com/Prakhar-pratap-singh/Calibration-Model_0DTE
