# Gamma Capture calibration — project status (updated 2026-11-26)

**All four parts of the three-month plan are complete on SPY calendar 2025** (the Jan–Jun 2026 idea was dropped
when the 2025 minute data arrived). Deliverable: repository `gamma-capture-calibration` (zip delivered in chat;
GitHub push waiting on an empty repo), with `report/REPORT.md` and `progress/GC_Project_Progress.xlsx`.

## Decisions
* Sponsor instruction: K_add = 0, phi term = 0, so lambda(K) = lambda_0,t daily, where lambda_0,t is the previous usable
  session's corrected crossing rate rescaled to today's barrier.
* Counter: re-centering (first-exit) on high-low bracketed minute bars, with the simulation undercount correction.
  The roadmap's rung counter (no hysteresis) doesn't satisfy sigma = b sqrt(lambda).
* Pricing scored against the realised 16:00 payoff (no option chains).

## Headline results
* Recovery on simulated data within 0.92%; calibrated b stable (median abs. elasticity 0.063).
* Median session crosses at 0.52 of 120: 40% of 2025 close-to-close variance was overnight. The count still
  predicts next-session vol (Spearman 0.63) and is the best 1- and 5-session forecaster of 7 estimators.
* Pricing: beats BS 21-day realised vol (session MSE 2.39 vs 2.92, p=0.022); ties BS prior-day 1-min RV (p=0.28).
* Failures: overdispersion 1.8–2.6×, tails fatter than the Skellam, realised put skew a flat lambda(K) can't produce.
  Jump claim beats close-to-close but not Parkinson.

## Downloader history (kept from the 2026-11-25 sessions)
* `dukascopy-node`'s `-to` is exclusive (confirmed in its source: it keeps rows with timestamp < end), which is why the
  earlier monthly 2025 pulls lost each month's last trading day; chunks now end on the next chunk's first day.
* `dukascopy-node` drops zero-volume minutes unless run with `--flats`, so a quiet minute and a missing one looked the
  same (§2.4). Minute pulls use `--flats` and `--volume-units units`, and the session check counts bars present,
  traded and flat separately. That fix is now in the repo's 2025 downloader (`notebooks/week03_01_*`).
* Dukascopy's firewall returns HTTP 403 to Colab's servers; the downloader stops at the first 403 and is run on a laptop.

## Open items
1. 2025 SPY 0-DTE option chains (§3.6, implied-vol baseline, chart 7).
2. CBOE VIX file at data/raw/vix_daily.csv.
3. Re-pull the 10 missing sessions (run the download notebook on a laptop; Dukascopy blocks Colab).
4. Confirm with Louis: daily lambda_0 definition, the $0.74 b reference, the production counter.
5. Empty GitHub repo for the push.
