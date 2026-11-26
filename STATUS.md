# Gamma Capture calibration: where things stand (paused 2026-11-25)

## Decisions so far
- **Sample:** January–June 2026 (123 NYSE sessions, 47,970 regular-hours minute bars), instead of the roadmap's calendar 2025. The report's scope section must say so.
- **Model (Louis's instruction):** K_add = 0 and the φ term = 0, so λ(K) = λ₀ for every strike, with λ₀ a daily calculation. φ is still measured as a diagnostic (roadmap §3.4). §3.6 (fitting K_add) drops out.
- **Daily λ₀ (working assumption, not yet confirmed):** the prior session's crossing count, λ₀,t = N₍t−1₎, counted on day t's grid with b_t = σ_21d · Close / √120.
- **Pricing benchmark:** both comparisons. (1) GC vs realized terminal payoff, with Black-Scholes baselines (prior-day VIX, and realized vol). (2) GC vs market 0-DTE option prices, which needs an options-quote source.
- **Code:** Colab-ready notebooks plus plain .py copies, following the roadmap's rules (one function per cell, no nested calls). The lint tool is `tools/check_coding_rules.py`.
- **Repo:** a new GitHub repo on Prakhar's account. He creates it empty and shares the name; Claude pushes.
- **Progress Excel:** organized by roadmap week, with real completion dates.

## Done
- `week03_01_download_data_colab.ipynb` and `week03_01_download_data.py` (saved in this project). They pull Dukascopy SPY 1-minute bid and ask in half-month chunks, Dukascopy daily bars, and Yahoo SPY (with dividends), VIX and VIX1D. They run the NYSE session check, the spot check against the listed ETF, and a manifest with SHA-256 hashes, and zip everything as `gc_data_2026H1.zip`. Tested end to end against a simulated feed.
- Finding: `dukascopy-node`'s `-to` is exclusive, so the earlier 2025 monthly pulls each lost the month's last day (239 sessions instead of 250).

## Blocked
- Dukascopy returns **HTTP 403 (firewall)** to Colab's Google servers, so every download fails there. The notebook now stops at the first 403.
- Next try: run the `.py` script on a laptop on a home or Lehigh network (needs Node.js LTS and `pip install pandas numpy yfinance`).
- Fallbacks: a manual export from the Dukascopy website, or ask Louis to run the script.

## Waiting on
1. `gc_data_2026H1.zip` (the minute and daily data)
2. The new GitHub repo name
3. A source for 2026 SPY 0-DTE option quotes

## Next when resuming
- Part 1 (Weeks 1–2: theory memo, simulated recovery test, minute-bar undercount simulation) needs no data and can start right away.
- Then the Part 2 cleaning notebook once the zip arrives, then Parts 3 and 4, the progress Excel, and the repo push.
