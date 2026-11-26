"""gclib: the functions behind the Gamma Capture SPY 2025 calibration study (Lehigh MFE, Fall 2026).

Every notebook in this repository is built from this file: each function below is copied into its own notebook
cell, so the notebooks run on their own in Colab or PyCharm without importing anything from the repository.

The code follows the roadmap's notebook rules:
  * one function definition per cell, and
  * no function call nested inside another call's arguments; every intermediate value is assigned to a name
    so it can be inspected (method chaining such as frame.groupby(key).size() is allowed, as in the roadmap).

Units used everywhere
  * prices and the barrier width b are in dollars;
  * one session-day = 390 regular-hours minutes; t is measured in session-days (bars / 390), so a 210-bar
    half day has t = 0.538;
  * a crossing rate lambda is crossings per session-day;
  * annualised volatility uses YEARS = 252 session-days per year;
  * Black-Scholes time is in years, T_years = minutes / (390 * 252).
"""

import numpy as np
import pandas as pd
from scipy import stats

# --------------------------------------------------------------------------------------------------------------
# Constants
# --------------------------------------------------------------------------------------------------------------

LAMBDA0 = 120                 # pinned daily crossing intensity for SPY (roadmap 1.2a)
YEARS = 252                   # session-days per year
FULL_SESSION_BARS = 390       # 09:30 to 15:59 ET
HALF_SESSION_BARS = 210       # 09:30 to 12:59 ET on an early-close day
SESSION_OPEN_MINUTE = 570     # 09:30 as minutes after midnight

NYSE_HOLIDAYS = ["2024-11-28", "2024-12-25",
                 "2025-01-01", "2025-01-09", "2025-01-20", "2025-02-17", "2025-04-18", "2025-05-26",
                 "2025-06-19", "2025-07-04", "2025-09-01", "2025-11-27", "2025-12-25"]
NYSE_EARLY_CLOSES = ["2024-11-29", "2024-12-24", "2025-07-03", "2025-11-28", "2025-12-24"]

# SPY ex-dividend dates and cash amounts in 2025 (roadmap 2.4)
SPY_EX_DIVIDENDS_2025 = {"2025-03-21": 1.70, "2025-06-20": 1.76, "2025-09-19": 1.83, "2025-12-19": 1.99}

MODEL_COLORS = {"GC daily": "#1f5fa8", "GC pinned 120": "#7aa6d6", "GC same-day (oracle)": "#9e9e9e",
                "BS realized 21d": "#c0392b", "BS realized prior day": "#e67e22", "BS VIX": "#6c3483"}


# --------------------------------------------------------------------------------------------------------------
# Calendar and loading (Part 2)
# --------------------------------------------------------------------------------------------------------------

def nyse_sessions(date_from, date_to, holidays, early_closes):
    """NYSE sessions between two dates (inclusive) with the number of 1-minute bars each should have."""
    weekdays = pd.bdate_range(date_from, date_to)
    closed = pd.to_datetime(holidays)
    early = pd.to_datetime(early_closes)
    sessions = weekdays.difference(closed)
    n_sessions = len(sessions)
    expected = np.full(n_sessions, FULL_SESSION_BARS)
    is_early = sessions.isin(early)
    expected[is_early] = HALF_SESSION_BARS
    table = pd.DataFrame({"expected_bars": expected, "early_close": is_early}, index=sessions)
    table.index.name = "date"
    return table


def load_minute_csv(path):
    """Read the Dukascopy 1-minute export. Timestamps carry their UTC offset; they are parsed to UTC first and
    then converted to US/Eastern, so both 2025 daylight-saving switches are handled by the time-zone database."""
    raw = pd.read_csv(path)
    stamps = pd.to_datetime(raw["datetime"], utc=True)
    eastern = stamps.dt.tz_convert("America/New_York")
    frame = raw.drop(columns=["datetime"])
    frame.columns = [name.lower() for name in frame.columns]
    frame.index = pd.DatetimeIndex(eastern, name="ts_et")
    frame["ts_utc"] = stamps.to_numpy()
    return frame


def load_daily_csv(path):
    """Read the Dukascopy daily export (timestamps are UTC midnight in milliseconds) indexed by session date."""
    raw = pd.read_csv(path)
    stamps = pd.to_datetime(raw["timestamp"], unit="ms", utc=True)
    dates = stamps.dt.tz_localize(None)
    frame = raw.drop(columns=["timestamp"])
    frame.index = pd.DatetimeIndex(dates, name="date")
    frame = frame.sort_index()
    return frame


def minute_of_session(index):
    """Minutes since 09:30 ET for each timestamp (0 for the 09:30 bar, 389 for the 15:59 bar)."""
    hours = index.hour
    minutes = index.minute
    clock = hours * 60 + minutes
    offset = clock - SESSION_OPEN_MINUTE
    return np.asarray(offset)


def session_bar_table(minute, sessions):
    """Per calendar session: rows present inside the session window, bars that actually moved, flat bars, and the
    first and last moving minute. Status is 'ok', 'early_close', 'missing_flat_fill' (rows exist but price never
    moves: the export forward-filled a day it has no data for), 'missing_rows' or 'short'."""
    position = minute_of_session(minute.index)
    dates = minute.index.tz_localize(None).normalize()
    frame = minute.assign(position=position, date=dates)
    frame = frame[frame["date"].isin(sessions.index)]
    expected = sessions["expected_bars"].reindex(frame["date"])
    expected_values = expected.to_numpy()
    inside = (frame["position"] >= 0) & (frame["position"] < expected_values)
    frame = frame[inside]
    moved = (frame["high"] != frame["low"]) | (frame["open"] != frame["close"])
    frame = frame.assign(moved=moved)
    grouped = frame.groupby("date")
    rows = grouped.size()
    moving = grouped["moved"].sum()
    moving_rows = frame[frame["moved"]]
    first_move = moving_rows.groupby("date")["position"].min()
    last_move = moving_rows.groupby("date")["position"].max()
    table = sessions.copy()
    table["rows_present"] = rows.reindex(table.index, fill_value=0)
    table["moving_bars"] = moving.reindex(table.index, fill_value=0)
    table["flat_bars"] = table["rows_present"] - table["moving_bars"]
    table["first_move_minute"] = first_move.reindex(table.index)
    table["last_move_minute"] = last_move.reindex(table.index)
    no_rows = table["rows_present"] == 0
    no_moves = (table["moving_bars"] == 0) & ~no_rows
    short = (table["rows_present"] < table["expected_bars"]) & ~no_rows & ~no_moves
    conditions = [no_rows, no_moves, short, table["early_close"]]
    labels = ["missing_rows", "missing_flat_fill", "short", "early_close"]
    table["status"] = np.select(conditions, labels, default="ok")
    return table


def clean_minute_bars(minute, bar_table):
    """Keep the regular-session bars of every usable session (status ok or early_close), in the roadmap's single
    column set: ts_utc, ts_et, session_date, bar (0..389), open, high, low, close, volume, session_flag and
    quality_flag. Flat bars are kept (they add no crossings, which is correct) and flagged."""
    usable = bar_table[bar_table["status"].isin(["ok", "early_close"])]
    position = minute_of_session(minute.index)
    dates = minute.index.tz_localize(None).normalize()
    frame = minute.assign(bar=position, session_date=dates)
    frame = frame[frame["session_date"].isin(usable.index)]
    expected = usable["expected_bars"].reindex(frame["session_date"])
    expected_values = expected.to_numpy()
    inside = (frame["bar"] >= 0) & (frame["bar"] < expected_values)
    frame = frame[inside].copy()
    early = usable["early_close"].reindex(frame["session_date"])
    early_values = early.to_numpy()
    frame["session_flag"] = np.where(early_values, "early_close", "regular")
    flat = (frame["high"] == frame["low"]) & (frame["open"] == frame["close"])
    frame["quality_flag"] = np.where(flat, "flat", "ok")
    frame["volume"] = np.nan
    frame["ts_et"] = frame.index
    columns = ["ts_utc", "ts_et", "session_date", "bar", "open", "high", "low", "close", "volume",
               "session_flag", "quality_flag"]
    clean = frame[columns].reset_index(drop=True)
    return clean


def save_table(frame, stem):
    """Write a table as Parquet when pyarrow is installed (Colab), otherwise as gzip CSV. Returns the path."""
    try:
        import pyarrow  # noqa: F401
        path = f"{stem}.parquet"
        frame.to_parquet(path, index=False)
    except ImportError:
        path = f"{stem}.csv.gz"
        frame.to_csv(path, index=False)
    return path


def load_table(stem, date_columns):
    """Read a table written by save_table, whichever format exists, and parse the named date columns."""
    import os
    parquet_path = f"{stem}.parquet"
    if os.path.exists(parquet_path):
        frame = pd.read_parquet(parquet_path)
    else:
        csv_path = f"{stem}.csv.gz"
        frame = pd.read_csv(csv_path)
    for column in date_columns:
        parsed = pd.to_datetime(frame[column], utc=True)
        frame[column] = parsed
    return frame


# --------------------------------------------------------------------------------------------------------------
# Daily series and the barrier width (Part 2 and 3.3)
# --------------------------------------------------------------------------------------------------------------

def barrier_width(close_prices, lam0):
    """Roadmap 1.2a, verbatim: b from the last 21 close-to-close log returns and the last close."""
    logs = np.log(close_prices)
    returns = np.diff(logs)
    window = returns[-21:]
    sigma_21d = window.std(ddof=1)
    root_lam = np.sqrt(lam0)
    b = sigma_21d * close_prices[-1] / root_lam
    return b


def trailing_barrier_table(daily_close, window, lam0):
    """For every session t: the close-to-close log return, the trailing window standard deviation of the returns up
    to and including t-1 (known at t's open), the previous close, and b_t = sigma * close_{t-1} / sqrt(lam0)."""
    logs = np.log(daily_close)
    returns = logs.diff()
    rolling = returns.rolling(window).std(ddof=1)
    sigma_known = rolling.shift(1)
    prev_close = daily_close.shift(1)
    root_lam = np.sqrt(lam0)
    b = sigma_known * prev_close / root_lam
    annualize = np.sqrt(YEARS)
    table = pd.DataFrame({"close": daily_close, "log_return": returns, "prev_close": prev_close,
                          "sigma_daily": sigma_known, "annualization": annualize,
                          "sigma_annual": sigma_known * annualize, "lam0": lam0, "b": b})
    table.index.name = "date"
    return table


def daily_inputs_table(daily, dividends, windows, lam0):
    """Daily table for 2.4 and 3.3: close, dividend paid on the ex-date, previous close, dividend-adjusted
    close-to-close log return, dividend-adjusted overnight gap log(open / previous close), and for each window the
    trailing standard deviation of returns known at the open (returns up to t-1) and b = sigma * close_{t-1} /
    sqrt(lam0)."""
    close = daily["close"]
    paid = pd.Series(dividends, dtype=float)
    paid_dates = pd.to_datetime(paid.index)
    paid.index = paid_dates
    dividend = paid.reindex(close.index, fill_value=0.0)
    prev_close = close.shift(1)
    adjusted_close = (close + dividend) / prev_close
    log_return = np.log(adjusted_close)
    adjusted_open = (daily["open"] + dividend) / prev_close
    gap = np.log(adjusted_open)
    table = pd.DataFrame({"open": daily["open"], "high": daily["high"], "low": daily["low"], "close": close,
                          "dividend": dividend, "prev_close": prev_close, "log_return": log_return, "gap": gap})
    root_lam = np.sqrt(lam0)
    for window in windows:
        rolling = log_return.rolling(window).std(ddof=1)
        known = rolling.shift(1)
        table[f"sigma_{window}d"] = known
        table[f"b_{window}d"] = known * prev_close / root_lam
    table.index.name = "date"
    return table


def session_summary(clean):
    """One row per usable session from the clean bars: open, high, low, close, mean price, bar and flat-bar
    counts, t in session-days, and the returns-based variances used in 3.5 (1-minute and 5-minute realised
    variance, 5-minute bipower variation, Parkinson), all per session in log units."""
    rows = []
    for date, bars in clean.groupby("session_date"):
        opens = bars["open"].to_numpy()
        highs = bars["high"].to_numpy()
        lows = bars["low"].to_numpy()
        closes = bars["close"].to_numpy()
        path, _ = closes_path(opens, closes)
        session_high = highs.max()
        session_low = lows.min()
        mean_price = closes.mean()
        flats = bars["quality_flag"] == "flat"
        n_flat = flats.sum()
        n_bars = closes.size
        rv_1 = realized_variance(path, 1)
        rv_5 = realized_variance(path, 5)
        bv_5 = bipower_variance(path, 5)
        park = parkinson_variance(session_high, session_low)
        open_close = np.log(closes[-1] / opens[0])
        rows.append({"date": date, "open": opens[0], "high": session_high, "low": session_low,
                     "close": closes[-1], "mean_price": mean_price, "bars": n_bars, "flat_bars": n_flat,
                     "t_days": n_bars / FULL_SESSION_BARS, "rv_1min": rv_1, "rv_5min": rv_5, "bv_5min": bv_5,
                     "parkinson": park, "open_close_return": open_close})
    table = pd.DataFrame(rows)
    table = table.set_index("date")
    return table


def jump_day_flags(table, sigma_column, return_multiple, gap_threshold):
    """Fixed jump-day rule (Part 1, section 8): |close-to-close log return| >= return_multiple * trailing sigma,
    or |overnight gap| >= gap_threshold. Returns (jump, big_move, big_gap) boolean series."""
    move = table["log_return"].abs()
    limit = return_multiple * table[sigma_column]
    big_move = move >= limit
    gap_size = table["gap"].abs()
    big_gap = gap_size >= gap_threshold
    jump = big_move | big_gap
    return jump, big_move, big_gap


# --------------------------------------------------------------------------------------------------------------
# Price paths inside a session (2.3)
# --------------------------------------------------------------------------------------------------------------

def closes_path(opens, closes):
    """Closes-only rule: the session open followed by every bar close. Point k (k >= 1) is the close of bar k-1."""
    first = opens[:1]
    path = np.concatenate([first, closes])
    n_points = path.size
    points = np.arange(n_points)
    bar_of_point = points - 1
    bar_of_point[0] = 0
    return path, bar_of_point


def high_low_path(opens, highs, lows, closes):
    """High-low bracketing rule: each bar becomes four points, O, L, H, C when the bar closed at or above its open
    and O, H, L, C otherwise. The order inside a bar is unknown; this is the usual assumption."""
    up_bar = closes >= opens
    second = np.where(up_bar, lows, highs)
    third = np.where(up_bar, highs, lows)
    stacked = np.column_stack([opens, second, third, closes])
    path = stacked.ravel()
    n_points = path.size
    points = np.arange(n_points)
    bar_of_point = points // 4
    return path, bar_of_point


def session_path(opens, highs, lows, closes, rule):
    """Price path for one session under the named rule, 'closes' or 'high_low'."""
    if rule == "closes":
        path, bar_of_point = closes_path(opens, closes)
    elif rule == "high_low":
        path, bar_of_point = high_low_path(opens, highs, lows, closes)
    else:
        raise ValueError(f"unknown rule {rule}")
    return path, bar_of_point


# --------------------------------------------------------------------------------------------------------------
# Crossing counters (3.2)
# --------------------------------------------------------------------------------------------------------------

def count_crossings(prices, b, anchor):
    """Roadmap 3.2, verbatim: count rung changes on a grid of levels anchor + k*b, with no hysteresis.
    A price exactly on a level belongs to the rung above it (numpy floor)."""
    levels = (prices - anchor) / b
    rungs = np.floor(levels)
    steps = np.diff(rungs)
    ups = steps[steps > 0]
    downs = steps[steps < 0]
    n_up = ups.sum()
    n_down = -downs.sum()
    return int(n_up), int(n_down)


def rung_events(prices, b, anchor):
    """The no-hysteresis rung counter as a list of events: (point index, ups, downs) at every rung change."""
    levels = (prices - anchor) / b
    rungs = np.floor(levels)
    steps = np.diff(rungs)
    where = np.flatnonzero(steps)
    moves = steps[where]
    points = where + 1
    ups = np.clip(moves, 0, None)
    downs = np.clip(-moves, 0, None)
    return points, ups.astype(int), downs.astype(int)


def exit_events(prices, b, anchor):
    """Re-centering (first-exit, hysteresis) counter on the fixed grid anchor + k*b.

    The first crossing is the first grid level the path reaches. After that the counter sits on the last level it
    touched, L, and counts the next crossing only when price reaches L + b (up) or goes below L - b (down): one full
    barrier away, which is the exit of a centred band of half-width b, the event behind lambda = sigma^2 / b^2.
    Re-crossing L itself, which is what a price oscillating around one level does, is not counted.
    A step that jumps over several levels counts each level. Returns (point index, ups, downs) per event."""
    levels = (prices - anchor) / b
    rungs = np.floor(levels)
    steps = np.diff(rungs)
    where = np.flatnonzero(steps)
    points = where + 1
    after = rungs[points]
    empty = np.zeros(0, dtype=int)
    if points.size == 0:
        return empty, empty, empty
    point_list = points.tolist()
    rung_list = after.tolist()
    start = rungs[0]
    event_points = []
    event_ups = []
    event_downs = []
    first_rung = rung_list[0]
    if first_rung > start:
        event_ups.append(first_rung - start)
        event_downs.append(0)
        last = first_rung
    else:
        event_ups.append(0)
        event_downs.append(start - first_rung)
        last = first_rung + 1
    event_points.append(point_list[0])
    for point, rung in zip(point_list[1:], rung_list[1:]):
        if rung >= last + 1:
            event_points.append(point)
            event_ups.append(rung - last)
            event_downs.append(0)
            last = rung
        elif rung <= last - 2:
            event_points.append(point)
            event_ups.append(0)
            event_downs.append(last - 1 - rung)
            last = rung + 1
    points_out = np.asarray(event_points, dtype=int)
    ups_out = np.asarray(event_ups, dtype=int)
    downs_out = np.asarray(event_downs, dtype=int)
    return points_out, ups_out, downs_out


def count_crossings_exit(prices, b, anchor):
    """Totals of the re-centering counter: (n_up, n_down)."""
    points, ups, downs = exit_events(prices, b, anchor)
    n_up = ups.sum()
    n_down = downs.sum()
    return int(n_up), int(n_down)


def session_events(opens, highs, lows, closes, b, anchor, rule, counter):
    """Crossing events in one session: the bar each event happened in, with its up and down counts.
    rule is 'closes' or 'high_low'; counter is 'exit' (re-centering) or 'rung' (no hysteresis)."""
    path, bar_of_point = session_path(opens, highs, lows, closes, rule)
    if counter == "exit":
        points, ups, downs = exit_events(path, b, anchor)
    elif counter == "rung":
        points, ups, downs = rung_events(path, b, anchor)
    else:
        raise ValueError(f"unknown counter {counter}")
    bars = bar_of_point[points]
    return bars, ups, downs


def session_crossing_table(clean, sessions, b_column, multiplier, rules, counters, include_gap):
    """Count crossings in every usable session. sessions must carry the barrier column, 'anchor', 't_days' and
    'prev_close'. The barrier used is sessions[b_column] * multiplier. With include_gap the path starts at the
    previous close, so the overnight move counts as one multi-barrier step (the second overnight treatment).
    Returns one row per session with up and down counts for every rule and counter."""
    rows = []
    for date, bars in clean.groupby("session_date"):
        info = sessions.loc[date]
        b = info[b_column] * multiplier
        anchor = info["anchor"]
        opens = bars["open"].to_numpy()
        highs = bars["high"].to_numpy()
        lows = bars["low"].to_numpy()
        closes = bars["close"].to_numpy()
        row = {"date": date, "b": b, "anchor": anchor, "t_days": info["t_days"]}
        for rule in rules:
            path, _ = session_path(opens, highs, lows, closes, rule)
            if include_gap:
                start = np.array([info["prev_close"]])
                path = np.concatenate([start, path])
            for counter in counters:
                if counter == "exit":
                    n_up, n_down = count_crossings_exit(path, b, anchor)
                else:
                    n_up, n_down = count_crossings(path, b, anchor)
                row[f"{counter}_{rule}_up"] = n_up
                row[f"{counter}_{rule}_down"] = n_down
                row[f"{counter}_{rule}_n"] = n_up + n_down
        rows.append(row)
    table = pd.DataFrame(rows)
    table = table.set_index("date")
    return table


def window_counts(clean, sessions, b_column, rule, window_bars):
    """Up and down crossings (re-centering counter) in consecutive windows of window_bars minutes inside every
    session, each crossing assigned to the bar it happened in. One row per (session, window)."""
    frames = []
    for date, bars in clean.groupby("session_date"):
        info = sessions.loc[date]
        b = info[b_column]
        anchor = info["anchor"]
        opens = bars["open"].to_numpy()
        highs = bars["high"].to_numpy()
        lows = bars["low"].to_numpy()
        closes = bars["close"].to_numpy()
        event_bars, ups, downs = session_events(opens, highs, lows, closes, b, anchor, rule, "exit")
        n_bars = closes.size
        n_windows = -(-n_bars // window_bars)
        window_of_event = event_bars // window_bars
        up_counts = np.bincount(window_of_event, weights=ups, minlength=n_windows)
        down_counts = np.bincount(window_of_event, weights=downs, minlength=n_windows)
        windows = np.arange(n_windows)
        frame = pd.DataFrame({"date": date, "window": windows, "n_up": up_counts, "n_down": down_counts,
                              "b": b})
        frames.append(frame)
    table = pd.concat(frames, ignore_index=True)
    table["n"] = table["n_up"] + table["n_down"]
    table["x_net"] = table["n_up"] - table["n_down"]
    return table


def exit_counts_bridge(levels, step_sd, u_up, u_down):
    """Re-centering counter for a simulated path that also catches crossings inside each step, using the exact
    Brownian-bridge probability that a step from x0 to x1 touched a barrier u: exp(-2 (u - x0)(u - x1) / s^2).
    The result is the count of the continuous path, the 'true N' of roadmap 1.7.
    levels: path in barrier units, (price - anchor) / b. step_sd: s.d. of each step in barrier units (scalar or
    one value per step). u_up, u_down: one uniform random number per step for the up and down barrier tests."""
    n_steps = levels.size - 1
    sd = np.broadcast_to(step_sd, (n_steps,))
    two_over_var = 2.0 / (sd * sd)
    base = np.floor(levels[0])
    lo = base
    hi = base + 1.0
    n_up = 0
    n_down = 0
    i = 0
    window = 256
    while i < n_steps:
        end = min(i + window, n_steps)
        x0 = levels[i:end]
        x1 = levels[i + 1:end + 1]
        scale = two_over_var[i:end]
        up_end = x1 >= hi
        down_end = x1 <= lo
        gap_up = (hi - x0) * (hi - x1)
        gap_down = (x0 - lo) * (x1 - lo)
        p_up = np.exp(-scale * gap_up)
        p_down = np.exp(-scale * gap_down)
        hit_up = up_end | (u_up[i:end] < p_up)
        hit_down = down_end | (u_down[i:end] < p_down)
        hit = hit_up | hit_down
        if not hit.any():
            i = end
            continue
        first_hit = np.argmax(hit)
        k = int(first_hit)
        j = i + k
        x_next = levels[j + 1]
        go_up = bool(hit_up[k])
        if go_up and bool(hit_down[k]):
            go_up = p_up[k] >= p_down[k]
        if go_up:
            if x_next >= hi:
                top = np.floor(x_next)
                crossed = int(top - hi) + 1
            else:
                crossed = 1
            n_up += crossed
            last = hi + crossed - 1
        else:
            if x_next <= lo:
                bottom = np.ceil(x_next)
                crossed = int(lo - bottom) + 1
            else:
                crossed = 1
            n_down += crossed
            last = lo - crossed + 1
        lo = last - 1.0
        hi = last + 1.0
        while x_next >= hi or x_next <= lo:
            if x_next >= hi:
                n_up += 1
                last = hi
            else:
                n_down += 1
                last = lo
            lo = last - 1.0
            hi = last + 1.0
        i = j + 1
    return n_up, n_down


# --------------------------------------------------------------------------------------------------------------
# Simulation (Part 1)
# --------------------------------------------------------------------------------------------------------------

def simulate_gbm_seconds(spot, sigma_annual, n_seconds, rng):
    """One session of a driftless geometric Brownian motion sampled every second.
    sigma_annual is in trading time: a session-day is 390 minutes and a year is 252 session-days."""
    seconds_per_year = YEARS * FULL_SESSION_BARS * 60
    step_sigma = sigma_annual / np.sqrt(seconds_per_year)
    shocks = rng.standard_normal(n_seconds)
    increments = step_sigma * shocks - 0.5 * step_sigma * step_sigma
    walk = np.cumsum(increments)
    log_path = np.concatenate([[0.0], walk])
    growth = np.exp(log_path)
    path = spot * growth
    return path, step_sigma


def minute_bars_from_seconds(path, seconds_per_bar):
    """Aggregate a 1-second path into OHLC bars, the structure of a Dukascopy export. Bar m opens at point
    m*60 and closes at point m*60 + 60; its high and low include the open."""
    opens = path[:-1:seconds_per_bar]
    inner = path[1:]
    n_bars = opens.size
    rows = inner.reshape(n_bars, seconds_per_bar)
    closes = rows[:, -1]
    row_high = rows.max(axis=1)
    row_low = rows.min(axis=1)
    highs = np.maximum(opens, row_high)
    lows = np.minimum(opens, row_low)
    return opens, highs, lows, closes


def simulate_session_counts(spot, sigma_annual, barrier_widths, rng):
    """Simulate one 390-minute session at 1-second resolution and count crossings for each barrier width:
      true_*      re-centering counter on the continuous path (bridge-exact), the 'true N' of roadmap 1.7
      closes_*    re-centering counter on 1-minute closes
      high_low_*  re-centering counter on 1-minute high-low bracketing
      rung_*      roadmap 3.2 rung counter (no hysteresis) on 1-second points, 1-minute closes and high-low
    The grid anchor has a random offset, as the previous day's mean price would.
    Returns (rows, estimators): one dict per barrier width, and one dict of returns-based variance estimates."""
    n_seconds = FULL_SESSION_BARS * 60
    path, step_sigma = simulate_gbm_seconds(spot, sigma_annual, n_seconds, rng)
    opens, highs, lows, closes = minute_bars_from_seconds(path, 60)
    closes_points, _ = closes_path(opens, closes)
    high_low_points, _ = high_low_path(opens, highs, lows, closes)
    step_dollars = step_sigma * path[:-1]
    u_up = rng.random(n_seconds)
    u_down = rng.random(n_seconds)
    offset = rng.random()
    rows = []
    for b in barrier_widths:
        anchor = spot + offset * b
        levels = (path - anchor) / b
        step_levels = step_dollars / b
        true_up, true_down = exit_counts_bridge(levels, step_levels, u_up, u_down)
        closes_up, closes_down = count_crossings_exit(closes_points, b, anchor)
        hl_up, hl_down = count_crossings_exit(high_low_points, b, anchor)
        rung_s_up, rung_s_down = count_crossings(path, b, anchor)
        rung_c_up, rung_c_down = count_crossings(closes_points, b, anchor)
        rung_hl_up, rung_hl_down = count_crossings(high_low_points, b, anchor)
        rows.append({"sigma": sigma_annual, "b": b, "true_up": true_up, "true_down": true_down,
                     "true_n": true_up + true_down, "closes_n": closes_up + closes_down,
                     "high_low_n": hl_up + hl_down, "rung_1s_n": rung_s_up + rung_s_down,
                     "rung_closes_n": rung_c_up + rung_c_down, "rung_high_low_n": rung_hl_up + rung_hl_down,
                     "x_net_true": true_up - true_down})
    session_high = highs.max()
    session_low = lows.min()
    log_oc = np.log(closes[-1] / opens[0])
    estimators = {"sigma": sigma_annual, "true_variance": sigma_annual ** 2 / YEARS,
                  "rv_1min": realized_variance(closes_points, 1), "rv_5min": realized_variance(closes_points, 5),
                  "bipower_5min": bipower_variance(closes_points, 5),
                  "parkinson": parkinson_variance(session_high, session_low), "open_close_sq": log_oc * log_oc,
                  "mean_price": path.mean()}
    return rows, estimators


# --------------------------------------------------------------------------------------------------------------
# Volatility estimators (3.5)
# --------------------------------------------------------------------------------------------------------------

def gc_sigma_annual(b, n_crossings, t_days, reference_price):
    """sigma_gc = b * sqrt(N / t) * sqrt(Years), divided by the reference price to give a fraction per year."""
    rate = n_crossings / t_days
    root_rate = np.sqrt(rate)
    root_years = np.sqrt(YEARS)
    dollars = b * root_rate * root_years
    return dollars / reference_price


def realized_variance(path, every):
    """Sum of squared log returns of a price path sampled every 'every' points (daily variance, in log units)."""
    sampled = path[::every]
    logs = np.log(sampled)
    returns = np.diff(logs)
    squares = returns * returns
    return squares.sum()


def bipower_variance(path, every):
    """Bipower variation (pi/2) * sum |r_i| |r_(i-1)|: a jump-robust estimate of the continuous variance."""
    sampled = path[::every]
    logs = np.log(sampled)
    returns = np.diff(logs)
    absolute = np.abs(returns)
    products = absolute[1:] * absolute[:-1]
    total = products.sum()
    return 0.5 * np.pi * total


def parkinson_variance(high, low):
    """Parkinson (1980) high-low variance for one session: (ln(H / L))^2 / (4 ln 2)."""
    ratio = high / low
    logs = np.log(ratio)
    denominator = 4.0 * np.log(2.0)
    return logs * logs / denominator


# --------------------------------------------------------------------------------------------------------------
# Undercount correction (1.7)
# --------------------------------------------------------------------------------------------------------------

def correct_counts(observed_rate, curve_observed_rate, curve_true_rate):
    """Map an observed minute-bar crossing rate (per session-day) to the continuous-path rate, by interpolating the
    simulated curve of mean observed rate against true rate. Rates outside the simulated range are extrapolated
    with the end ratios."""
    order = np.argsort(curve_observed_rate)
    xs = curve_observed_rate[order]
    ys = curve_true_rate[order]
    corrected = np.interp(observed_rate, xs, ys)
    low_ratio = ys[0] / xs[0]
    high_ratio = ys[-1] / xs[-1]
    below = observed_rate < xs[0]
    above = observed_rate > xs[-1]
    corrected = np.where(below, observed_rate * low_ratio, corrected)
    corrected = np.where(above, observed_rate * high_ratio, corrected)
    return corrected


# --------------------------------------------------------------------------------------------------------------
# Pricing (1.5 and 3.7)
# --------------------------------------------------------------------------------------------------------------

def skellam_option_prices(spot, strikes, b, lam, t_days):
    """Gamma Capture call and put values, Louis's formula with PV = 1 (negligible for 0-DTE):
    Call = sum_i max(S + b x_i - K, 0) P_Skellam(x_i; mu, mu), Put likewise, mu = lam * T / 2.
    The summation range covers the farthest strike plus 6 standard deviations, so no strike is truncated (1.5)."""
    strikes = np.asarray(strikes, dtype=float)
    if t_days <= 0 or lam <= 0:
        intrinsic_call = np.maximum(spot - strikes, 0.0)
        intrinsic_put = np.maximum(strikes - spot, 0.0)
        return intrinsic_call, intrinsic_put
    mu = lam * t_days / 2.0
    distance = np.abs(strikes - spot) / b
    farthest = distance.max()
    span = np.sqrt(lam * t_days)
    reach = np.ceil(6.0 * span)
    width_float = np.ceil(farthest + reach)
    width = int(width_float)
    ks = np.arange(-width, width + 1)
    probs = stats.skellam.pmf(ks, mu, mu)
    terminal = spot + b * ks
    gap = terminal[None, :] - strikes[:, None]
    call_payoff = np.maximum(gap, 0.0)
    put_payoff = np.maximum(-gap, 0.0)
    calls = call_payoff @ probs
    puts = put_payoff @ probs
    return calls, puts


def bs_option_prices(spot, strikes, sigma_annual, t_years):
    """Black-Scholes call and put values with r = 0 (PV = 1 for 0-DTE)."""
    strikes = np.asarray(strikes, dtype=float)
    if t_years <= 0 or sigma_annual <= 0:
        intrinsic_call = np.maximum(spot - strikes, 0.0)
        intrinsic_put = np.maximum(strikes - spot, 0.0)
        return intrinsic_call, intrinsic_put
    root_t = np.sqrt(t_years)
    vol = sigma_annual * root_t
    moneyness = spot / strikes
    log_m = np.log(moneyness)
    d1 = (log_m + 0.5 * vol * vol) / vol
    d2 = d1 - vol
    n_d1 = stats.norm.cdf(d1)
    n_d2 = stats.norm.cdf(d2)
    calls = spot * n_d1 - strikes * n_d2
    puts = calls - spot + strikes
    return calls, puts


def bachelier_option_prices(spot, strikes, sigma_dollars_per_day, t_days):
    """Arithmetic (normal) model with the dollar s.d. per session-day: the limit of the Skellam model as b -> 0."""
    strikes = np.asarray(strikes, dtype=float)
    root_t = np.sqrt(t_days)
    sd = sigma_dollars_per_day * root_t
    d = (spot - strikes) / sd
    cdf = stats.norm.cdf(d)
    pdf = stats.norm.pdf(d)
    calls = (spot - strikes) * cdf + sd * pdf
    puts = calls - spot + strikes
    return calls, puts


def skellam_pit(spot, terminal, b, lam, t_days):
    """Probability integral transform of a realised terminal price under the Skellam lattice, spreading each
    lattice mass evenly over [k - 1/2, k + 1/2] so the transform is continuous. Uniform under a correct model."""
    mu = lam * t_days / 2.0
    position = (terminal - spot) / b
    nearest = np.round(position)
    below = stats.skellam.cdf(nearest - 1, mu, mu)
    mass = stats.skellam.pmf(nearest, mu, mu)
    fraction = position - (nearest - 0.5)
    return below + mass * fraction


def bs_pit(spot, terminal, sigma_annual, t_years):
    """Probability integral transform of a realised terminal price under the Black-Scholes log-normal (r = 0)."""
    root_t = np.sqrt(t_years)
    vol = sigma_annual * root_t
    ratio = terminal / spot
    log_ratio = np.log(ratio)
    z = (log_ratio + 0.5 * vol * vol) / vol
    return stats.norm.cdf(z)


# --------------------------------------------------------------------------------------------------------------
# Statistics
# --------------------------------------------------------------------------------------------------------------

def dispersion_test(counts):
    """Poisson dispersion index var / mean and its chi-square test: (n - 1) var / mean ~ chi2(n - 1)."""
    values = np.asarray(counts, dtype=float)
    n = values.size
    mean = values.mean()
    var = values.var(ddof=1)
    index = var / mean
    statistic = (n - 1) * index
    upper = stats.chi2.sf(statistic, n - 1)
    lower = stats.chi2.cdf(statistic, n - 1)
    smaller_tail = min(upper, lower)
    p_value = 2.0 * smaller_tail
    return index, p_value


def newey_west_variance(series, lags):
    """Newey-West long-run variance of a series (Bartlett weights)."""
    values = np.asarray(series, dtype=float)
    demeaned = values - values.mean()
    n = demeaned.size
    total = demeaned @ demeaned / n
    for lag in range(1, lags + 1):
        weight = 1.0 - lag / (lags + 1.0)
        cross = demeaned[lag:] @ demeaned[:-lag] / n
        total += 2.0 * weight * cross
    return total


def diebold_mariano(loss_a, loss_b, lags):
    """Diebold-Mariano test of equal mean loss. Negative statistic means A has the smaller loss.
    Returns (mean loss difference A - B, statistic, two-sided p-value)."""
    a = np.asarray(loss_a, dtype=float)
    b = np.asarray(loss_b, dtype=float)
    difference = a - b
    n = difference.size
    mean = difference.mean()
    long_run = newey_west_variance(difference, lags)
    standard_error = np.sqrt(long_run / n)
    statistic = mean / standard_error
    absolute = np.abs(statistic)
    tail = stats.norm.sf(absolute)
    return mean, statistic, 2.0 * tail


def qlike_loss(target, forecast):
    """QLIKE loss of a variance forecast, robust to noise in the realised-variance proxy (Patton 2011)."""
    ratio = target / forecast
    logs = np.log(ratio)
    return ratio - logs - 1.0


# --------------------------------------------------------------------------------------------------------------
# Plotting
# --------------------------------------------------------------------------------------------------------------

def set_plot_style():
    """One consistent chart style for every notebook."""
    import matplotlib.pyplot as plt
    settings = {"figure.figsize": (10, 4.8), "figure.dpi": 110, "axes.grid": True, "grid.alpha": 0.3,
                "axes.spines.top": False, "axes.spines.right": False, "axes.titlesize": 12,
                "axes.titleweight": "bold", "axes.labelsize": 10, "legend.fontsize": 9, "legend.frameon": False,
                "font.size": 10}
    plt.rcParams.update(settings)
    return settings


def save_figure(figure, folder, name):
    """Save a chart as PNG for the report and return its path."""
    import os
    os.makedirs(folder, exist_ok=True)
    path = os.path.join(folder, f"{name}.png")
    figure.savefig(path, dpi=130, bbox_inches="tight")
    return path
