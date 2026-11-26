"""Notebook spec: Part 3, Weeks 9-10. Skew calibration status and the 0-DTE pricing test."""
import os
import sys

sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
from nbbuild import Notebook  # noqa: E402

nb = Notebook("week09_10_part3_pricing")

nb.md(r'''
# Part 3 · Weeks 9–10 — The 0-DTE pricing test

**Gamma Capture calibration, SPY 2025 · Lehigh MFE Fall 2026**

Roadmap **§3.6** (skew calibration: not run, reason below) and **§3.7** (pricing test). Report question **8**, criteria **A9–A11**.

**The pricer, in Louis's words**

$$\text{Call}=PV\sum_{i}\max\big[(S+b\,x_{net,i})-K,\,0\big]\;P_{\text{Skellam}}(x_{net,i};\mu^+,\mu^-),\qquad \text{Put likewise},$$
$$\mu^+=\mu^-=\lambda(K)\,T/2,\qquad PV=1\ \text{(negligible for 0-DTE)}.$$

**Sponsor instruction for this calibration:** set $K_{add}=0$ and the $\varphi$ term to 0, and use only $\lambda_0$, recalculated daily, so that $\lambda(K)=\lambda_{0,t}$ for every strike.

**How $\lambda_{0,t}$ is computed (fixed in Part 1, §8).** $\lambda_{0,t}$ is the corrected crossing rate of the most recent usable session, rescaled to today's barrier through $\lambda=\sigma^2/b^2$: $\lambda_{0,t}=\hat\lambda_{t-1}\,(b_{t-1}/b_t)^2$. It uses nothing from session $t$, so it's a genuine forecast made at the open.

**What it's compared with.** Market option prices for 2025 aren't available here (§3.6 notes the Dukascopy pull covers the underlying only). Every model is therefore scored against the **realised payoff at the 16:00 close**, as in the User Manual's 2025 straddle test and the deck's "GC price vs realized terminal payoff". A correct model has zero mean error in every moneyness bucket. Its squared error is then as small as the payoff's own randomness allows.
''')

nb.md("## 0 · Setup")
nb.setup()
nb.code(r'''
OUT = OUTPUTS / "part3"
OUT.mkdir(parents=True, exist_ok=True)
VIX_FILE = DATA_RAW / "vix_daily.csv"
''')
nb.fn("YEARS", "FULL_SESSION_BARS", "LAMBDA0", "MODEL_COLORS", "set_plot_style", "save_figure", "load_table",
      "closes_path", "high_low_path", "session_path", "exit_events", "rung_events", "session_events",
      "window_counts", "skellam_option_prices", "bs_option_prices", "bachelier_option_prices", "skellam_pit",
      "bs_pit", "newey_west_variance", "diebold_mariano")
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
print(f"{n_sessions} sessions")
''')

nb.md(r'''
## 1 · §3.6 Skew calibration: status

**Not run, for two independent reasons.**
1. **Sponsor instruction.** $K_{add,c}=K_{add,p}=0$ and the $\varphi$ term is 0, so nothing is left to fit. $D=K_{add,c}-K_{add,p}\equiv0$ by construction.
2. **No option chain data.** §3.6 needs 2025 SPY 0-DTE chains (strikes, quotes or trades), which have to come from a separate source. None were available for this study.

So **criterion A11 is "not applicable"** and **question 6 is untested**. Neither is marked as passed. Roadmap chart 7 (model chain against market chain, and $D$ across 2025 with error bars from quoted spreads) can't be produced without chains. The realised-payoff residuals by moneyness below are the nearest substitute. They show where a flat $\lambda(K)$ under- or over-prices the wings, which is what $K_{add}$ and $K_{mult}$ would be there to absorb.
''')

nb.md(r'''
## 2 · §3.7 Verify the pricer against Part 1 before it touches real prices

Three checks: put-call parity, convergence to the arithmetic (Bachelier) price as $b\to0$, and agreement with the Part 1 table at the SPY-like case ($b=\$0.74$, matched variance, 1 day).
''')

nb.code(r'''
check_strikes = np.arange(585.0, 616.0, 1.0)
sigma_dollars = 600.0 * 0.15 / np.sqrt(YEARS)
lam_check = (sigma_dollars / 0.74) ** 2
calls, puts = skellam_option_prices(600.0, check_strikes, 0.74, lam_check, 1.0)
parity_gap = calls - puts - (600.0 - check_strikes)
parity_error = np.abs(parity_gap).max()
fine_lam = (sigma_dollars / 0.05) ** 2
fine_calls, fine_puts = skellam_option_prices(600.0, check_strikes, 0.05, fine_lam, 1.0)
normal_calls, normal_puts = bachelier_option_prices(600.0, check_strikes, sigma_dollars, 1.0)
bachelier_gap = np.abs(fine_calls - normal_calls).max()
part1 = pd.read_csv(OUTPUTS / "part1" / "pricing_comparison_matched_inputs.csv")
part1_case = part1[(part1["b"] == 0.74) & (part1["time"] == "1 day")].set_index("strike")["gc"]
otm_now = np.where(check_strikes >= 600.0, calls, puts)
otm_series = pd.Series(otm_now, index=check_strikes)
part1_gap = (otm_series - part1_case).abs().max()
assert parity_error < 1e-9 and bachelier_gap < 1e-3 and part1_gap < 1e-9
print(f"put-call parity error {parity_error:.1e}; |Skellam(b=$0.05) - Bachelier| {bachelier_gap:.1e}; "
      f"difference from the Part 1 table {part1_gap:.1e}  -> pricer verified")
''')

nb.md(r'''
## 3 · Daily inputs for each model

| Model | Distribution | Volatility input, known at the open |
|---|---|---|
| **GC daily** (sponsor's spec) | Skellam, $b_t$, $\lambda(K)=\lambda_{0,t}$ | corrected crossing rate of the previous usable session, rescaled to $b_t$ |
| GC pinned 120 | Skellam, $b_t$, $\lambda=120$ | the roadmap's original pin; variance equals $\sigma_{21d}^2$ |
| GC same-day (oracle) | Skellam, $b_t$, today's own corrected rate | **uses the future**: a diagnostic ceiling, not a forecast |
| **BS realised 21d** | log-normal | trailing 21-day close-to-close $\sigma$ (pre-registered A9 baseline) |
| BS realised prior day | log-normal | previous session's 1-minute RV (Louis's Method 3): same data window as GC daily |
| BS VIX | log-normal | previous day's VIX close; only if `data/raw/vix_daily.csv` exists |

All models use calendar time to expiry, $T=$ minutes left $/390$. A **crossing-clock** variant of GC daily and of BS prior-day replaces $T$ with the share of the day's crossings that normally still lies ahead. That share comes from an expanding profile of earlier sessions only, so it uses no future data. It's a diagnostic for the time-of-day residuals in §3.7.
''')

nb.code(r'''
usable_dates = crossings.index
previous_usable = usable_dates.to_series().shift(1)
inputs = pd.DataFrame(index=usable_dates)
inputs["previous_session"] = previous_usable
inputs["b"] = crossings["b"]
inputs["spot_reference"] = sessions["prev_close"]
inputs["sigma_21d_annual"] = sessions["sigma_21d"] * np.sqrt(YEARS)
previous_b = crossings["b"].shift(1)
previous_rate = crossings["rate_hl_corrected"].shift(1)
previous_raw = crossings["rate_hl_raw"].shift(1)
rescale = (previous_b / crossings["b"]) ** 2
inputs["lam_gc_daily"] = previous_rate * rescale
inputs["lam_gc_daily_raw"] = previous_raw * rescale
inputs["lam_pinned"] = LAMBDA0
inputs["lam_oracle"] = crossings["rate_hl_corrected"]
previous_rv = (sessions["rv_1min"] / sessions["t_days"]).shift(1)
inputs["sigma_prior_day_annual"] = np.sqrt(previous_rv * YEARS)
daily = pd.read_csv(DATA_PROCESSED / "daily_inputs.csv", index_col="date", parse_dates=True)
previous_nyse = daily.index.to_series().shift(1).reindex(usable_dates)
inputs["previous_nyse_session"] = previous_nyse
inputs["forecast_from_older_session"] = previous_nyse != previous_usable
inputs["early_close"] = sessions["bars"] < FULL_SESSION_BARS
have_vix = VIX_FILE.exists()
if have_vix:
    vix = pd.read_csv(VIX_FILE, index_col=0, parse_dates=True)
    vix.columns = [column.lower() for column in vix.columns]
    close_column = "close" if "close" in vix.columns else vix.columns[-1]
    vix_close = vix[close_column].sort_index()
    prior_vix = vix_close.shift(1).reindex(usable_dates)
    inputs["sigma_vix_annual"] = prior_vix / 100.0
print(f"VIX file present: {have_vix}")
eligible = inputs.dropna(subset=["lam_gc_daily", "sigma_prior_day_annual"])
eligible = eligible[~eligible["early_close"]]
n_eligible = len(eligible)
n_lag_two = eligible["forecast_from_older_session"].sum()
print(f"Sessions priced: {n_eligible} (first session and the 3 half days dropped); "
      f"{n_lag_two} use a previous session more than one trading day back (after a missing session)")
eligible[["b", "lam_gc_daily", "lam_pinned", "lam_oracle", "sigma_21d_annual", "sigma_prior_day_annual"]].describe().round(3)
''')

nb.code(r'''
window_30 = window_counts(clean, sessions, "b_21d", "high_low", 30)
full_days = sessions.index[sessions["bars"] == FULL_SESSION_BARS]
window_30 = window_30[window_30["date"].isin(full_days)]
slot_table = window_30.pivot(index="date", columns="window", values="n").fillna(0.0)
cumulative_slots = slot_table.cumsum().shift(1)
cumulative_total = cumulative_slots.sum(axis=1)
expanding_profile = cumulative_slots.div(cumulative_total, axis=0)
expanding_profile = expanding_profile.reindex(usable_dates).ffill()
history_days = slot_table.index.to_series().expanding().count().shift(1).reindex(usable_dates).ffill()
expanding_profile[history_days < 20] = np.nan
remaining_share = expanding_profile.iloc[:, ::-1].cumsum(axis=1).iloc[:, ::-1]
remaining_share.to_csv(OUT / "crossing_clock_remaining_share.csv")
year_profile = slot_table.sum() / slot_table.to_numpy().sum()
print("Share of the day's crossings still ahead at each 30-minute boundary (full-year profile, for reference):")
year_remaining = year_profile.iloc[::-1].cumsum().iloc[::-1]
year_remaining.round(3)
''')

nb.md(r'''
## 4 · The pricing grid

* **Sessions:** every usable full session that has a previous session to forecast from.
* **Pricing times:** 09:30, 10:30, 12:00, 13:30, 15:00 and 15:30. Spot is the open of that minute.
* **Strikes:** SPY-style \$1 strikes from 15 below to 15 above the rounded spot. Out-of-the-money options only (calls above spot, puts below), plus the ATM straddle at the rounded spot.
* **Payoff:** from the 15:59 bar's close. PV $=1$.
* **Moneyness** is measured in a common ruler for all models: $m=(K-S)/(\sigma_{21d}S\sqrt{T})$.
''')

nb.code(r'''
PRICING_MINUTES = {"09:30": 0, "10:30": 60, "12:00": 150, "13:30": 240, "15:00": 330, "15:30": 360}
STRIKE_OFFSETS = np.arange(-15, 16)
''')

nb.code(r'''
def price_session(bars, row, clock_row, have_vix):
    """All models at every pricing time for one session. Returns a long table, one row per option and time."""
    opens = bars["open"].to_numpy()
    closes = bars["close"].to_numpy()
    terminal = closes[-1]
    frames = []
    for label, minute in PRICING_MINUTES.items():
        spot = opens[minute]
        minutes_left = FULL_SESSION_BARS - minute
        t_days = minutes_left / FULL_SESSION_BARS
        t_years = t_days / YEARS
        slot = minute // 30
        clock_share = clock_row.iloc[slot] if clock_row is not None else np.nan
        if np.isnan(clock_share):
            clock_share = t_days
        clock_years = clock_share / YEARS
        centre = np.round(spot)
        strikes = centre + STRIKE_OFFSETS
        prices = {}
        gc_calls, gc_puts = skellam_option_prices(spot, strikes, row["b"], row["lam_gc_daily"], t_days)
        prices["GC daily"] = (gc_calls, gc_puts)
        clock_calls, clock_puts = skellam_option_prices(spot, strikes, row["b"], row["lam_gc_daily"], clock_share)
        prices["GC daily, crossing clock"] = (clock_calls, clock_puts)
        raw_calls, raw_puts = skellam_option_prices(spot, strikes, row["b"], row["lam_gc_daily_raw"], t_days)
        prices["GC daily, uncorrected count"] = (raw_calls, raw_puts)
        pin_calls, pin_puts = skellam_option_prices(spot, strikes, row["b"], row["lam_pinned"], t_days)
        prices["GC pinned 120"] = (pin_calls, pin_puts)
        oracle_calls, oracle_puts = skellam_option_prices(spot, strikes, row["b"], row["lam_oracle"], t_days)
        prices["GC same-day (oracle)"] = (oracle_calls, oracle_puts)
        bs21_calls, bs21_puts = bs_option_prices(spot, strikes, row["sigma_21d_annual"], t_years)
        prices["BS realized 21d"] = (bs21_calls, bs21_puts)
        bs1_calls, bs1_puts = bs_option_prices(spot, strikes, row["sigma_prior_day_annual"], t_years)
        prices["BS realized prior day"] = (bs1_calls, bs1_puts)
        bsc_calls, bsc_puts = bs_option_prices(spot, strikes, row["sigma_prior_day_annual"], clock_years)
        prices["BS realized prior day, crossing clock"] = (bsc_calls, bsc_puts)
        if have_vix:
            vix_calls, vix_puts = bs_option_prices(spot, strikes, row["sigma_vix_annual"], t_years)
            prices["BS VIX"] = (vix_calls, vix_puts)
        call_payoff = np.maximum(terminal - strikes, 0.0)
        put_payoff = np.maximum(strikes - terminal, 0.0)
        dollar_sd = row["sigma_21d_annual"] / np.sqrt(YEARS) * spot
        moneyness = (strikes - spot) / (dollar_sd * np.sqrt(t_days))
        is_call = strikes > spot
        is_put = strikes < spot
        is_atm = strikes == centre
        otm_type = np.where(is_put, "put", "at spot")
        otm_type = np.where(is_call, "call", otm_type)
        frame = pd.DataFrame({"time": label, "minutes_left": minutes_left, "spot": spot, "strike": strikes,
                              "terminal": terminal, "moneyness": moneyness, "is_atm": is_atm, "otm_type": otm_type})
        frame["otm_payoff"] = np.where(is_call, call_payoff, put_payoff)
        frame["straddle_payoff"] = call_payoff + put_payoff
        for model, (model_calls, model_puts) in prices.items():
            frame[f"otm::{model}"] = np.where(is_call, model_calls, model_puts)
            frame[f"straddle::{model}"] = model_calls + model_puts
        frames.append(frame)
    table = pd.concat(frames, ignore_index=True)
    return table
''')

nb.code(r'''
start_clock = time.time()
priced = []
grouped_days = clean.groupby("session_date")
bars_by_day = {date: bars for date, bars in grouped_days}
for date, row in eligible.iterrows():
    bars = bars_by_day[date]
    clock_row = remaining_share.loc[date] if date in remaining_share.index else None
    table = price_session(bars, row, clock_row, have_vix)
    table["date"] = date
    priced.append(table)
grid = pd.concat(priced, ignore_index=True)
elapsed = time.time() - start_clock
model_columns = [column for column in grid.columns if column.startswith("otm::")]
MODELS = [column.split("::")[1] for column in model_columns]
n_rows = len(grid)
print(f"Priced {n_rows:,} strike-time points over {n_eligible} sessions in {elapsed:.0f}s; models: {MODELS}")
grid.to_csv(OUT / "pricing_grid.csv.gz", index=False)
''')

nb.md(r'''
## 5 · Pricing error by moneyness (chart 8)

The error is model price minus realised payoff, for out-of-the-money options at all six pricing times. Buckets use the common moneyness ruler, with puts on the left and calls on the right. A model with the right distribution has a mean error near 0 in every bucket. Positive means the option was priced above what it paid on average.
''')

nb.code(r'''
otm = grid[grid["otm_type"] != "at spot"].copy()
edges = [0, 0.5, 1.0, 1.5, 2.0, 3.0, np.inf]
labels = ["0-0.5", "0.5-1", "1-1.5", "1.5-2", "2-3", "3+"]
distance = otm["moneyness"].abs()
otm["distance_bucket"] = pd.cut(distance, edges, labels=labels, right=False)
otm["bucket"] = otm["otm_type"] + " " + otm["distance_bucket"].astype(str)
bucket_order = [f"put {label}" for label in labels[::-1]] + [f"call {label}" for label in labels]
for model in MODELS:
    otm[f"error::{model}"] = otm[f"otm::{model}"] - otm["otm_payoff"]
error_columns = [f"error::{model}" for model in MODELS]
session_bucket = otm.groupby(["bucket", "date"])[error_columns].mean()
bucket_mean = session_bucket.groupby(level="bucket").mean()
bucket_sizes = session_bucket.groupby(level="bucket").size().to_numpy()
root_sizes = np.sqrt(bucket_sizes)
bucket_se = session_bucket.groupby(level="bucket").std() / root_sizes[:, None]
bucket_mean = bucket_mean.reindex(bucket_order)
bucket_se = bucket_se.reindex(bucket_order)
bucket_mean.columns = MODELS
bucket_se.columns = MODELS
mean_payoff = otm.groupby("bucket")["otm_payoff"].mean().reindex(bucket_order)
counts = otm.groupby("bucket").size().reindex(bucket_order)
bucket_table = bucket_mean.copy()
bucket_table.insert(0, "mean payoff", mean_payoff)
bucket_table.insert(0, "options", counts)
bucket_table.to_csv(OUT / "pricing_error_by_moneyness.csv")
bucket_table.round(3)
''')

nb.code(r'''
CHART_MODELS = ["GC daily", "BS realized 21d", "BS realized prior day", "GC pinned 120"]
if have_vix:
    CHART_MODELS.append("BS VIX")
figure, axes = plt.subplots(1, 2, figsize=(15, 5))
n_buckets = len(bucket_order)
positions = np.arange(n_buckets)
width = 0.8 / len(CHART_MODELS)
for index, model in enumerate(CHART_MODELS):
    offset = (index - (len(CHART_MODELS) - 1) / 2) * width
    color = MODEL_COLORS.get(model, None)
    axes[0].bar(positions + offset, bucket_mean[model], width=width, yerr=1.96 * bucket_se[model], capsize=2,
                color=color, label=model)
axes[0].axhline(0, color="black", lw=0.8)
axes[0].set_xticks(positions)
axes[0].set_xticklabels(bucket_order, rotation=45, ha="right")
axes[0].set_ylabel("mean (price - realised payoff), $")
axes[0].set_title("Pricing error by moneyness, OTM options, all times (95% CI by session)")
axes[0].legend(fontsize=8)
relative = bucket_mean.div(mean_payoff, axis=0)
for model in CHART_MODELS:
    color = MODEL_COLORS.get(model, None)
    axes[1].plot(positions, relative[model], marker="o", color=color, label=model)
axes[1].axhline(0, color="black", lw=0.8)
axes[1].set_xticks(positions)
axes[1].set_xticklabels(bucket_order, rotation=45, ha="right")
axes[1].set_ylabel("mean error / mean payoff")
axes[1].set_title("Relative pricing error by moneyness")
axes[1].legend(fontsize=8)
figure.tight_layout()
saved = save_figure(figure, FIGURES, "chart8_pricing_error_by_moneyness")
''')

nb.md(r'''
## 6 · Pricing error by time of day

§3.7: "Intraday variation in the 0-DTE crossing rate is expected and should show up in the residuals if the model is capturing real structure." The calendar clock assumes every remaining minute carries the same share of the day's variance. The crossing profile in Weeks 7–8 says the morning carries far more than the afternoon.
''')

nb.code(r'''
session_time = otm.groupby(["time", "date"])[error_columns].mean()
time_mean = session_time.groupby(level="time").mean()
time_mean.columns = MODELS
time_order = list(PRICING_MINUTES)
time_mean = time_mean.reindex(time_order)
otm["squared_payoff_scale"] = otm["otm_payoff"]
time_payoff = otm.groupby("time")["otm_payoff"].mean().reindex(time_order)
time_relative = time_mean.div(time_payoff, axis=0)
time_relative.to_csv(OUT / "pricing_error_by_time_relative.csv")
time_mean_view = time_mean.round(4)
display(time_mean_view)
time_relative.round(3)
''')

nb.code(r'''
figure, axis = plt.subplots(figsize=(11, 4.5))
for model in ["GC daily", "GC daily, crossing clock", "BS realized 21d", "BS realized prior day",
              "BS realized prior day, crossing clock"]:
    color = MODEL_COLORS.get(model, None)
    style_line = "--" if "clock" in model else "-"
    axis.plot(time_order, time_relative[model], marker="o", ls=style_line, color=color, label=model)
axis.axhline(0, color="black", lw=0.8)
axis.set_xlabel("pricing time (ET)")
axis.set_ylabel("mean error / mean payoff, OTM options")
axis.set_title("Pricing error by time of day: calendar clock (solid) and crossing clock (dashed)")
axis.legend(fontsize=8)
saved = save_figure(figure, FIGURES, "part3_pricing_error_by_time")
''')

nb.md(r'''
## 7 · Head-to-head tests (criterion A9)

A9, as written in Part 1, uses each session's mean squared pricing error over its out-of-the-money options and pricing times. GC daily is compared with each alternative by a Diebold–Mariano test on that session series (Newey-West, 5 lags). A negative statistic means GC daily has the smaller error. The second half of A9 is calibration of the whole distribution: the 90% central interval for the 16:00 price, set at the open, should contain it 85–95% of the time.
''')

nb.code(r'''
squared = otm[error_columns] ** 2
squared.columns = MODELS
squared["date"] = otm["date"].to_numpy()
session_mse = squared.groupby("date").mean()
session_mse.to_csv(OUT / "pricing_session_mse.csv")
dm_rows = []
for model in MODELS:
    mean_mse = session_mse[model].mean()
    if model == "GC daily":
        dm_rows.append({"model": model, "mean session MSE": mean_mse, "DM stat (GC daily - model)": np.nan,
                        "p-value": np.nan})
        continue
    difference, statistic, p_value = diebold_mariano(session_mse["GC daily"], session_mse[model], 5)
    dm_rows.append({"model": model, "mean session MSE": mean_mse, "DM stat (GC daily - model)": statistic,
                    "p-value": p_value})
dm_table = pd.DataFrame(dm_rows).set_index("model")
dm_table.to_csv(OUT / "pricing_dm_tests.csv")
dm_table.round(4)
''')

nb.code(r'''
open_rows = eligible.copy()
open_spot = []
terminal_close = []
for date in open_rows.index:
    bars = bars_by_day[date]
    open_spot.append(bars["open"].iloc[0])
    terminal_close.append(bars["close"].iloc[-1])
open_rows["spot"] = open_spot
open_rows["terminal"] = terminal_close
open_years = 1.0 / YEARS
pits = pd.DataFrame(index=open_rows.index)
pits["GC daily"] = skellam_pit(open_rows["spot"], open_rows["terminal"], open_rows["b"], open_rows["lam_gc_daily"], 1.0)
pits["GC pinned 120"] = skellam_pit(open_rows["spot"], open_rows["terminal"], open_rows["b"], open_rows["lam_pinned"],
                                    1.0)
pits["GC same-day (oracle)"] = skellam_pit(open_rows["spot"], open_rows["terminal"], open_rows["b"],
                                           open_rows["lam_oracle"], 1.0)
pits["BS realized 21d"] = bs_pit(open_rows["spot"], open_rows["terminal"], open_rows["sigma_21d_annual"], open_years)
pits["BS realized prior day"] = bs_pit(open_rows["spot"], open_rows["terminal"], open_rows["sigma_prior_day_annual"],
                                       open_years)
if have_vix:
    pits["BS VIX"] = bs_pit(open_rows["spot"], open_rows["terminal"], open_rows["sigma_vix_annual"], open_years)
coverage_rows = []
for model in pits.columns:
    values = pits[model]
    inside_90 = ((values >= 0.05) & (values <= 0.95)).mean()
    inside_50 = ((values >= 0.25) & (values <= 0.75)).mean()
    lower_tail = (values < 0.05).mean()
    upper_tail = (values > 0.95).mean()
    coverage_rows.append({"model": model, "90% interval coverage": inside_90, "50% interval coverage": inside_50,
                          "below 5th pct": lower_tail, "above 95th pct": upper_tail})
coverage = pd.DataFrame(coverage_rows).set_index("model")
coverage.to_csv(OUT / "terminal_interval_coverage.csv")
coverage.round(3)
''')

nb.md(r'''
## 8 · The User Manual's test: ATM straddle at the open

Each method quotes the same-day ATM straddle at 09:30 for every session, and it's compared with what the straddle paid at the close, $|S_{16:00}-K|$. Grades follow Louis's notebooks: the error as a percentage of the realised value, EXCELLENT below 10%, GOOD below 20%, FAIR below 35%, MISS otherwise.
''')

nb.code(r'''
straddles = grid[(grid["time"] == "09:30") & grid["is_atm"]].copy()
straddle_rows = []
for model in MODELS:
    price = straddles[f"straddle::{model}"]
    payoff = straddles["straddle_payoff"]
    error = price - payoff
    mean_error = error.mean()
    mae = error.abs().mean()
    mse = (error ** 2).mean()
    rmse = np.sqrt(mse)
    mean_price = price.mean()
    percent = (error / payoff).abs() * 100
    excellent = (percent < 10).mean()
    good = ((percent >= 10) & (percent < 20)).mean()
    fair = ((percent >= 20) & (percent < 35)).mean()
    miss = (percent >= 35).mean()
    n_straddles = len(straddles)
    mean_realised = payoff.mean()
    straddle_rows.append({"model": model, "sessions": n_straddles, "mean price": mean_price,
                          "mean realised": mean_realised, "mean error": mean_error, "MAE": mae, "RMSE": rmse,
                          "EXCELLENT": excellent, "GOOD": good, "FAIR": fair, "MISS": miss})
straddle_table = pd.DataFrame(straddle_rows).set_index("model")
straddle_table.to_csv(OUT / "atm_straddle_at_open.csv")
straddle_table.round(3)
''')

nb.md(r'''
## 9 · Reading of Weeks 9–10 (question 8, criteria A9–A11)

* **Scale.** 236 sessions × 6 pricing times × 31 strikes = 43,896 option prices per model. Nine sessions forecast from a session two trading days back, because the one before was missing from the export.
* **A9 passes.** GC daily (Louis's spec, $\lambda(K)=\lambda_{0,t}$ from the previous session's corrected count) has a mean session MSE of **2.39** against **2.92** for Black-Scholes with 21-day close-to-close vol. That's 18% lower, with DM −2.29 and $p=0.022$. Its 90% interval for the 16:00 price contains it **88.1%** of the time, inside 85–95%.
* **Where the win comes from.** GC pinned at 120 prices almost exactly like BS-21d (MSE 2.916 against 2.917), because their variances are equal by construction. The Skellam-versus-log-normal shape is worth almost nothing at these intensities. The whole gain comes from **the level**. The daily $\lambda_0$ is measured from the previous session's crossings, so it sees intraday variance and leaves out the overnight 40% that inflates $\sigma_{21d}$.
* **Against the like-for-like baseline it's a tie.** Black-Scholes fed the previous session's 1-minute realised vol (Louis's Method 3, the same data window) has MSE 2.47. GC daily is 3% lower, but DM −1.07, $p=0.28$, isn't significant. Over this sample, counting crossings and summing squared 1-minute returns from the same session price 0-DTE options equally well. The oracle that knows today's own count reaches 2.21, the ceiling for any day-ahead intensity forecast.
* **Implied-vol baseline: not tested** (A10). No VIX or option-chain data were available. The notebook adds a "BS VIX" model automatically if `data/raw/vix_daily.csv` is present (CBOE's `VIX_History.csv`).
* **Moneyness: the realised payoffs have a put skew that a flat $\lambda(K)$ can't produce.** GC daily overprices near-the-money options by 12–14% of their mean payoff within half a s.d., and by 27% for calls at 0.5–1 s.d. The 95% intervals include zero, so that part isn't significant. It **underprices the put wing**: by 18% at 1–1.5 s.d. and by **60–78% from 1.5 to 3 s.d.** It also underprices the 1.5–2 s.d. call wing by 18%. Black-Scholes fed the previous session's data shows almost the same wing shortfall, so this is a property of SPY's 2025 downside that no flat-volatility model captures, not a defect of the Skellam. At the open the left tail is hit more often than the model allows (7.2% of closes fall below its 5th percentile, against 4.7% above its 95th). This is exactly what $K_{add,p}$, $K_{mult,p}$ and $\varphi$ would absorb, so the sponsor's flat-$\lambda$ setting leaves a measurable, structured residual. It's the natural next calibration.
* **Time of day.** Every model overprices OTM options in the early afternoon, GC daily by 64% at 13:30. The calendar clock spreads the remaining variance evenly over the remaining minutes, while the crossing profile puts most of it in the morning and the last half hour. Replacing $T$ with the share of crossings still ahead, a "crossing clock" built from earlier sessions only, cuts the 13:30 bias to 38%. But it under-prices in the morning, and overall MSE is unchanged (2.396). So the residual has the structure §3.7 predicted, and a clock built from crossings captures part of it.
* **The undercount correction** barely changes session MSE (2.396 uncorrected against 2.391). It does remove most of the straddle bias: −\$0.25 uncorrected against −\$0.11 corrected.
* **The User Manual's straddle test.** GC daily's mean error is **−\$0.11** (−2.9% of the \$3.60 average payoff), with MAE \$2.21 and RMSE \$3.88. BS-21d is **+\$1.18** (MAE \$3.06), and BS prior-day is −\$0.11 (MAE \$2.23). The deck reports a mean error of −\$0.02 and MAE of \$1.87 for its calibration. That setup isn't documented here (it may be in-sample or use different strikes), so the figures aren't directly comparable.
''')
nb.md("## 10 · Summary for Part 4")

nb.code(r'''
gc_coverage = coverage.loc["GC daily", "90% interval coverage"]
a9_dm = dm_table.loc["BS realized 21d", "DM stat (GC daily - model)"]
a9_p = dm_table.loc["BS realized 21d", "p-value"]
a9_coverage_ok = 0.85 <= gc_coverage <= 0.95
a9_pass = (a9_dm < 0) and (a9_p < 0.05) and a9_coverage_ok
prior_dm = dm_table.loc["BS realized prior day", "DM stat (GC daily - model)"]
prior_p = dm_table.loc["BS realized prior day", "p-value"]
gc_straddle_error = straddle_table.loc["GC daily", "mean error"]
gc_straddle_mae = straddle_table.loc["GC daily", "MAE"]
n_otm = len(otm)
summary = pd.Series({"sessions priced": n_eligible, "OTM option-time points": n_otm,
                     "A9 DM stat vs BS realized 21d": a9_dm, "A9 p-value": a9_p,
                     "GC daily 90% coverage": gc_coverage, "A9 pass": a9_pass,
                     "DM stat vs BS realized prior day": prior_dm, "p-value vs prior day": prior_p,
                     "GC daily straddle mean error ($)": gc_straddle_error,
                     "GC daily straddle MAE ($)": gc_straddle_mae, "VIX baseline available": have_vix})
summary.to_csv(OUT / "part3c_summary.csv", header=["value"])
summary.to_frame("value")
''')

nb.save()
