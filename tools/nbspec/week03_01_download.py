"""Builds notebooks/week03_01_download_data_colab.ipynb (plain JSON, nbformat 4)."""
import json
import os
import sys

OUT = sys.argv[1] if len(sys.argv) > 1 else os.path.join(os.path.dirname(os.path.dirname(os.path.dirname(os.path.abspath(__file__)))), "notebooks", "week03_01_download_data_colab.ipynb")
cells = []


def md(text):
    cells.append(("markdown", text.strip("\n")))


def code(text):
    cells.append(("code", text.strip("\n")))


md(r'''
# Gamma Capture Calibration · Part 2, Week 3 — Download the SPY 2025 data (Colab or laptop)

**Lehigh MFE · Fall 2026 · Sponsor: Louis Pellathy (Gamma Capture)**

This notebook carries out roadmap **§2.1 The Pull** and **§2.2 Export Procedure**. It downloads:

| Data | Source | Range | Used for |
|---|---|---|---|
| SPY 1-minute bars, **bid** and **ask** | Dukascopy (`spyususd`, through `dukascopy-node`) | 2025-01-01 → 2025-12-31 | Barrier crossing counts. Mid = average of bid and ask (§2.1) |
| SPY daily bars | Dukascopy `d1` | 2024-09-01 → 2025-12-31 | The CFD's own daily series |
| SPY daily, listed ETF, unadjusted, with dividends | Yahoo Finance | 2024-09-01 → 2025-12-31 | Barrier width $b_t$ from 21-day close-to-close vol, warm-up for 10/21/63-day windows (§3.3), ex-dividend dates (§2.4), spot check (§2.2 step 6) |
| VIX and VIX1D daily | Yahoo Finance | 2024-09-01 → 2025-12-31 | Black-Scholes implied-vol baseline (§3.7) |

### Before you run
- **You don't need to create any folders.** The notebook makes them itself. In Colab it creates `MyDrive/GammaCapture_Lehigh2026` in your Google Drive (after you allow access). On a laptop it creates a `gc_data` folder next to this notebook.
- **Where to run it.** Dukascopy's firewall blocks some cloud servers, and Colab runs on Google's. If section 4 stops with *"Dukascopy refused the download (HTTP 403)"*, run it on your laptop on a home or Lehigh network instead. First check that [Dukascopy's historical data page](https://www.dukascopy.com/swiss/english/marketwatch/historical/) opens in your browser.
- **Colab:** nothing to install. Node.js is already there, and section 2 installs the Dukascopy downloader.
- **Your laptop (PyCharm, Jupyter or VS Code):**
  1. Install Node.js, the LTS version, from [nodejs.org](https://nodejs.org), then restart PyCharm so it can find it.
  2. Install the Python packages once: `pip install pandas numpy yfinance`.
  3. Run this notebook, or run the plain script `week03_01_download_data.py`, which has the same code. Files go into a `gc_data` folder next to it.

### How to run
1. `Runtime → Run all`, and allow Google Drive access when asked.
2. Every finished piece is saved to Drive (`MyDrive/GammaCapture_Lehigh2026`). If Colab disconnects, run all again and it continues from where it stopped.
3. The last cell downloads **`gc_data_2025.zip`** (in Colab) or leaves it in `gc_data/` (on a laptop).

**Sample:** calendar 2025, as the roadmap specifies (250 NYSE sessions, 96,960 regular-hours minute bars). The dates are one setting in section 1, so the same notebook pulls any other range, for example a second year (§4.5). Its session check knows the NYSE calendar for 2025 and 2026.

**Note on access:** Dukascopy's firewall refused Colab's servers in November 2026 (HTTP 403). The notebook stops with a clear message in that case; run it on a laptop instead.

Expect roughly 10–30 minutes, almost all of it waiting on Dukascopy.

### Coding rules (from the roadmap)
One function definition per cell, and no function call nested inside another call: each value is assigned on its own line so it can be inspected.
''')

md(r'''
### A note on end dates

`dukascopy-node` treats `-to` as **exclusive**: it stops at 00:00 on that date, so a pull from `2025-01-16` to `2025-01-31` ends on January 30. The monthly pulls in the earlier notebooks ended each request on the month's last day, which drops that day. That is why those files hold 239 sessions rather than the 250 NYSE sessions in 2025.

Here every chunk ends on the **first day of the next chunk**, and the session check in section 7 confirms that every session in the sample arrived.
''')

md(r'''
### A note on quiet minutes

`dukascopy-node` also **drops every minute with zero volume** (a "flat") unless it is run with `--flats`. Afterwards a dropped quiet minute and a minute that never arrived look the same, and roadmap §2.4 treats them differently: a flat minute adds no crossings, which is correct, while a missing minute corrupts $t$.

So the minute pulls keep flats (`INCLUDE_FLATS = True`). Rows with volume 0 then appear wherever nothing traded, which can include nights, weekends and holidays. The session check in section 7 counts the bars present and the bars that traded separately, so those rows do not show up as false alarms.
''')

md("## 1 · Settings")

code(r'''
import os
import sys
import glob
import json
import time
import shutil
import hashlib
import zipfile
import subprocess
from datetime import datetime, timezone

import numpy as np
import pandas as pd
''')

code(r'''
# Dukascopy symbol for the SPDR S&P 500 ETF (the same symbol the earlier notebooks use)
INSTRUMENT = "spyususd"
PRICE_SIDES = ["bid", "ask"]

# Sample: calendar 2025. End dates are exclusive.
SAMPLE_LABEL = "2025"
MINUTE_FROM = "2025-01-01"
MINUTE_TO = "2026-01-01"

# Daily bars start early enough to warm up the 10, 21 and 63 day windows before January 2025
DAILY_FROM = "2024-09-01"
DAILY_TO = "2026-01-01"

# Keep zero-volume minutes in the minute pulls, so a quiet minute can be told apart from a missing one (§2.4)
INCLUDE_FLATS = True
# Volumes as plain counts, so a small nonzero volume is never rounded down to 0
VOLUME_UNITS = "units"

# Yahoo Finance tickers, with the short name used in file names
YAHOO_TICKERS = {"SPY": "spy", "^VIX": "vix", "^VIX1D": "vix1d"}

# Download behaviour
MAX_ATTEMPTS = 4        # attempts per chunk before giving up on it
BASE_WAIT_SEC = 20      # the wait between attempts grows: 20s, 40s, 60s
PAUSE_SEC = 5           # pause between chunks
PIECE_DAYS = 4          # a chunk that keeps failing is retried in pieces this many days long

# Save into Google Drive so a disconnect never loses finished chunks
USE_DRIVE = True
DRIVE_FOLDER = "/content/drive/MyDrive/GammaCapture_Lehigh2026"
''')

code(r'''
try:
    from google.colab import drive
    from google.colab import files as colab_files
    IN_COLAB = True
except ImportError:
    IN_COLAB = False

print(f"Running in Colab: {IN_COLAB}")
''')

code(r'''
if IN_COLAB and USE_DRIVE:
    drive.mount("/content/drive")
    BASE_DIR = DRIVE_FOLDER
else:
    BASE_DIR = os.path.abspath("gc_data")

RAW_MINUTE_DIR = f"{BASE_DIR}/raw/minute_chunks"
RAW_DAILY_DIR = f"{BASE_DIR}/raw/daily"
COMBINED_DIR = f"{BASE_DIR}/combined"
LOG_DIR = f"{BASE_DIR}/logs"
TMP_DIR = "/content/dukascopy_tmp" if IN_COLAB else f"{BASE_DIR}/tmp"
TOOLS_DIR = "/content/gc_tools" if IN_COLAB else f"{BASE_DIR}/tools"
ZIP_PATH = f"{BASE_DIR}/gc_data_{SAMPLE_LABEL}.zip"

for folder in [RAW_MINUTE_DIR, RAW_DAILY_DIR, COMBINED_DIR, LOG_DIR, TMP_DIR, TOOLS_DIR]:
    os.makedirs(folder, exist_ok=True)

print(f"Data folder: {BASE_DIR}")
''')

md(r'''
## 2 · Find Node.js and install the Dukascopy downloader

`dukascopy-node` is a Node.js program, so the notebook first finds Node.js and npm (its installer), then installs `dukascopy-node` into a tools folder and calls it by its full path. It never relies on `npx`, which is what failed before.
''')

code(r'''
def run_command(args, cwd=None, timeout_sec=900):
    """Run a command given as a list of strings. Returns (return_code, stdout, stderr)."""
    try:
        result = subprocess.run(args, cwd=cwd, capture_output=True, text=True, timeout=timeout_sec)
    except subprocess.TimeoutExpired:
        return 124, "", f"timed out after {timeout_sec}s"
    except FileNotFoundError as err:
        message = str(err)
        return 127, "", message
    return result.returncode, result.stdout, result.stderr
''')

code(r'''
def find_program(name):
    """Full path of a command-line program, or None if it is not installed.
    Also looks in the usual Node.js folders, which are not always on PATH (Colab keeps Node in /tools/node/bin)."""
    found = shutil.which(name)
    if found:
        return found
    extra_dirs = ["/tools/node/bin", "/usr/local/bin", "/usr/bin", "C:\\Program Files\\nodejs"]
    search_path = os.pathsep.join(extra_dirs)
    found = shutil.which(name, path=search_path)
    return found
''')

code(r'''
NODE = find_program("node")
if NODE is None and IN_COLAB:
    print("Node.js not found, installing it with apt-get (about a minute) ...")
    update_result = run_command(["apt-get", "update", "-qq"])
    apt_result = run_command(["apt-get", "install", "-y", "-qq", "nodejs", "npm"])
    NODE = find_program("node")
if NODE is None:
    raise RuntimeError("Node.js was not found. On a laptop, install the LTS version from https://nodejs.org, "
                       "restart PyCharm or Jupyter so it picks up the new PATH, then run the notebook again.")

NPM = find_program("npm")
if NPM is None:
    raise RuntimeError("npm was not found next to Node.js. Reinstall Node.js from https://nodejs.org (npm comes with it).")

node_code, node_out, node_err = run_command([NODE, "--version"])
NODE_VERSION = node_out.strip()
print(f"Node.js {NODE_VERSION}: {NODE}")
print(f"npm: {NPM}")
''')

code(r'''
install_code, install_out, install_err = run_command([NPM, "install", "--prefix", TOOLS_DIR, "dukascopy-node",
                                                      "--no-audit", "--no-fund"])
BIN_DIR = f"{TOOLS_DIR}/node_modules/.bin"
DUKASCOPY = shutil.which("dukascopy-node", path=BIN_DIR)
if DUKASCOPY is not None:
    DUKASCOPY = os.path.abspath(DUKASCOPY)
if DUKASCOPY is None:
    print(install_out[-800:])
    print(install_err[-800:])
    raise RuntimeError("dukascopy-node did not install. The npm messages above say why (most often no internet access).")

version_code, version_out, version_err = run_command([DUKASCOPY, "--version"])
DUKASCOPY_VERSION = version_out.strip()
print(f"dukascopy-node {DUKASCOPY_VERSION}: {DUKASCOPY}")
''')

md(r'''
## 3 · Download helpers

The sample is pulled in **half-month chunks** (the 1st to the 16th, then the 16th to the next 1st) for each price side: 24 chunks × 2 sides for the year. Smaller requests fail less often than one large one, and a failure only costs that chunk.

Each chunk gets up to 4 attempts with a growing wait. A chunk that still fails is retried once more in 4-day pieces that are stitched back together.
''')

code(r'''
def chunk_boundaries(date_from, date_to):
    """Split [date_from, date_to) into half-month pieces: the 1st to the 16th, and the 16th to the next 1st.
    Each piece ends where the next one starts, because dukascopy-node's end date is exclusive."""
    start = pd.Timestamp(date_from)
    stop = pd.Timestamp(date_to)
    firsts = pd.date_range(start, stop, freq="MS")
    sixteenths = firsts + pd.Timedelta(days=15)
    edges = firsts.union(sixteenths)
    ends = pd.DatetimeIndex([start, stop])
    edges = edges.union(ends)
    edges = edges[(edges >= start) & (edges <= stop)]
    lefts = edges[:-1]
    rights = edges[1:]
    pairs = [(left, right) for left, right in zip(lefts, rights)]
    return pairs
''')

code(r'''
def download_chunk(side, date_from, date_to, timeframe, outfile):
    """Download one date range with dukascopy-node and move the CSV to outfile.
    date_to is exclusive. Minute pulls keep zero-volume minutes when INCLUDE_FLATS is on. Returns (ok, message)."""
    work_dir = f"{TMP_DIR}/{timeframe}_{side}_{date_from}"
    if os.path.exists(work_dir):
        shutil.rmtree(work_dir)
    os.makedirs(work_dir)
    args = [DUKASCOPY,
            "-i", INSTRUMENT,
            "-from", date_from,
            "-to", date_to,
            "-t", timeframe,
            "-p", side,
            "-f", "csv",
            "--volumes",
            "--volume-units", VOLUME_UNITS,
            "--retries", "5"]
    keep_flats = INCLUDE_FLATS and timeframe == "m1"
    if keep_flats:
        args.append("--flats")
    code, out, err = run_command(args, cwd=work_dir)
    produced = glob.glob(f"{work_dir}/download/*.csv")
    if code != 0 or not produced:
        tail = err if err else out
        tail = tail[-300:]
        tail = tail.strip()
        return False, f"exit {code}: {tail}"
    source = produced[0]
    size = os.path.getsize(source)
    if size == 0:
        return False, "empty file"
    shutil.move(source, outfile)
    shutil.rmtree(work_dir)
    return True, "ok"
''')

code(r'''
def download_with_retry(side, date_from, date_to, timeframe, outfile):
    """Call download_chunk up to MAX_ATTEMPTS times, waiting longer after each failure.
    An HTTP 403 means Dukascopy is refusing this computer, so it returns at once instead of retrying.
    Returns (ok, attempts_used, last_message)."""
    message = ""
    for attempt in range(1, MAX_ATTEMPTS + 1):
        ok, message = download_chunk(side, date_from, date_to, timeframe, outfile)
        if ok:
            return True, attempt, message
        blocked = "403" in message
        if blocked:
            return False, attempt, message
        wait = BASE_WAIT_SEC * attempt
        print(f"    attempt {attempt} failed ({message})")
        if attempt < MAX_ATTEMPTS:
            print(f"    waiting {wait}s")
            time.sleep(wait)
    return False, MAX_ATTEMPTS, message
''')

code(r'''
def download_in_pieces(side, date_from, date_to, outfile):
    """Fallback for a chunk that keeps failing: pull it in PIECE_DAYS-day pieces and stitch them together.
    Returns (ok, message)."""
    start = pd.Timestamp(date_from)
    stop = pd.Timestamp(date_to)
    edges = pd.date_range(start, stop, freq=f"{PIECE_DAYS}D")
    stop_index = pd.DatetimeIndex([stop])
    edges = edges.union(stop_index)
    piece_files = []
    for left, right in zip(edges[:-1], edges[1:]):
        piece_from = left.strftime("%Y-%m-%d")
        piece_to = right.strftime("%Y-%m-%d")
        piece_file = f"{TMP_DIR}/piece_m1_{side}_{piece_from}.csv"
        ok, attempts, message = download_with_retry(side, piece_from, piece_to, "m1", piece_file)
        if not ok:
            return False, f"piece {piece_from} failed: {message}"
        piece_files.append(piece_file)
        time.sleep(PAUSE_SEC)
    frames = [pd.read_csv(p) for p in piece_files]
    stitched = pd.concat(frames, ignore_index=True)
    ts_col = stitched.columns[0]
    stitched = stitched.drop_duplicates(subset=ts_col, keep="first")
    stitched.to_csv(outfile, index=False)
    n_pieces = len(piece_files)
    return True, f"stitched from {n_pieces} pieces"
''')

code(r'''
def find_timestamp_column(columns):
    """Name of the timestamp column in a dukascopy-node CSV (normally 'timestamp')."""
    names = [c for c in columns if "time" in c.lower() or "date" in c.lower()]
    if not names:
        found = list(columns)
        raise ValueError(f"No timestamp column among {found}")
    return names[0]
''')

code(r'''
def read_dukascopy_csv(path):
    """Read a dukascopy-node CSV. Millisecond UTC timestamps become a UTC DatetimeIndex; columns are lower case."""
    frame = pd.read_csv(path)
    frame.columns = [c.strip().lower() for c in frame.columns]
    ts_col = find_timestamp_column(frame.columns)
    stamps = pd.to_datetime(frame[ts_col], unit="ms", utc=True)
    frame = frame.drop(columns=[ts_col])
    frame.index = pd.DatetimeIndex(stamps, name="timestamp_utc")
    frame = frame.sort_index()
    return frame
''')

code(r'''
def summarize_minute_file(path):
    """Row count, time span, zero-volume rows, duplicate timestamps and impossible prices for one minute-bar file."""
    frame = read_dukascopy_csv(path)
    rows = len(frame)
    duplicates = frame.index.duplicated().sum()
    prices = frame[["open", "high", "low", "close"]]
    null_prices = prices.isnull().sum().sum()
    nonpositive = (prices <= 0).sum().sum()
    high_below_low = (frame["high"] < frame["low"]).sum()
    has_volume = "volume" in frame.columns
    zero_volume = (frame["volume"] == 0).sum() if has_volume else 0
    first_utc = frame.index.min() if rows else None
    last_utc = frame.index.max() if rows else None
    summary = {"rows": rows,
               "first_utc": str(first_utc),
               "last_utc": str(last_utc),
               "zero_volume_rows": int(zero_volume),
               "duplicates": int(duplicates),
               "null_prices": int(null_prices),
               "nonpositive_prices": int(nonpositive),
               "high_below_low": int(high_below_low)}
    return summary
''')

md("## 4 · Download SPY 1-minute bars, bid and ask (§2.1–2.2)")

code(r'''
BLOCKED_HELP = ("Dukascopy refused the download (HTTP 403). Its firewall blocks some cloud servers, and Colab "
                "runs on Google's. Nothing is wrong with the notebook or your settings. Run it on your laptop on a "
                "home or Lehigh network instead (see 'Before you run' at the top), after checking that "
                "https://www.dukascopy.com/swiss/english/marketwatch/historical/ opens in your browser.")

chunk_pairs = chunk_boundaries(MINUTE_FROM, MINUTE_TO)
n_chunks = len(chunk_pairs)
print(f"{n_chunks} half-month chunks for each side: {PRICE_SIDES}")

log_rows = []
for side in PRICE_SIDES:
    for left, right in chunk_pairs:
        date_from = left.strftime("%Y-%m-%d")
        date_to = right.strftime("%Y-%m-%d")
        outfile = f"{RAW_MINUTE_DIR}/{INSTRUMENT}_m1_{side}_{date_from}_to_{date_to}.csv"
        cached = os.path.exists(outfile) and os.path.getsize(outfile) > 0
        if cached:
            status, attempts, message = "cached", 0, "already saved"
        else:
            print(f"{side} {date_from} -> {date_to} (end exclusive) ...")
            ok, attempts, message = download_with_retry(side, date_from, date_to, "m1", outfile)
            status = "ok" if ok else "failed"
            if not ok and "403" in message:
                raise RuntimeError(BLOCKED_HELP)
            time.sleep(PAUSE_SEC)
        row = {"side": side, "from": date_from, "to_exclusive": date_to, "status": status,
               "attempts": attempts, "message": message, "file": outfile}
        if status != "failed":
            summary = summarize_minute_file(outfile)
            row.update(summary)
        log_rows.append(row)
        n_rows = row.get("rows", 0)
        print(f"  {side} {date_from}: {status}, {n_rows} rows")
''')

code(r'''
failed_rows = [r for r in log_rows if r["status"] == "failed"]
n_failed = len(failed_rows)
print(f"Chunks still failing after {MAX_ATTEMPTS} attempts: {n_failed}")

for row in failed_rows:
    print(f"Retrying {row['side']} {row['from']} in {PIECE_DAYS}-day pieces ...")
    ok, message = download_in_pieces(row["side"], row["from"], row["to_exclusive"], row["file"])
    row["status"] = "ok_in_pieces" if ok else "failed"
    row["message"] = message
    if ok:
        summary = summarize_minute_file(row["file"])
        row.update(summary)
    print(f"  {row['status']}: {message}")
''')

code(r'''
download_log = pd.DataFrame(log_rows)
download_log_path = f"{LOG_DIR}/minute_download_log.csv"
download_log.to_csv(download_log_path, index=False)

status_counts = download_log.groupby(["side", "status"]).size()
print(status_counts)

still_failed = download_log[download_log["status"] == "failed"]
n_still_failed = len(still_failed)
if n_still_failed:
    print("\nSome chunks are missing. Run all again later; finished chunks are kept.")
    print(still_failed[["side", "from", "to_exclusive", "message"]])
else:
    print("\nAll minute chunks downloaded.")
''')

md("## 5 · Daily data: Dukascopy SPY, Yahoo SPY, VIX and VIX1D")

code(r'''
daily_duka_file = f"{RAW_DAILY_DIR}/{INSTRUMENT}_d1_bid_{DAILY_FROM}_to_{DAILY_TO}.csv"
have_daily_duka = os.path.exists(daily_duka_file) and os.path.getsize(daily_duka_file) > 0
if have_daily_duka:
    daily_message = "already saved"
else:
    daily_ok, daily_attempts, daily_message = download_with_retry("bid", DAILY_FROM, DAILY_TO, "d1", daily_duka_file)
    have_daily_duka = daily_ok
print(f"Dukascopy daily bars saved: {have_daily_duka} ({daily_message})")
''')

code(r'''
try:
    import yfinance as yf
except ImportError:
    pip_code, pip_out, pip_err = run_command([sys.executable, "-m", "pip", "install", "-q", "yfinance"])
    import yfinance as yf

YFINANCE_VERSION = yf.__version__
print(f"yfinance {YFINANCE_VERSION}")
''')

code(r'''
def fetch_yahoo_daily(ticker, start, end):
    """Daily bars for one ticker from Yahoo Finance: unadjusted prices plus dividends and splits.
    end is exclusive. Retries on failure and returns an empty frame if nothing comes back."""
    frame = pd.DataFrame()
    for attempt in range(1, MAX_ATTEMPTS + 1):
        try:
            frame = yf.download(ticker, start=start, end=end, interval="1d",
                                auto_adjust=False, actions=True, progress=False)
        except Exception as err:
            print(f"  {ticker} attempt {attempt}: {err}")
            frame = pd.DataFrame()
        if len(frame) > 0:
            break
        time.sleep(BASE_WAIT_SEC)
    if len(frame) == 0:
        return frame
    if isinstance(frame.columns, pd.MultiIndex):
        frame.columns = frame.columns.get_level_values(0)
    frame.index.name = "date"
    return frame
''')

code(r'''
yahoo_files = {}
for ticker, short_name in YAHOO_TICKERS.items():
    path = f"{RAW_DAILY_DIR}/yahoo_{short_name}_daily_{DAILY_FROM}_to_{DAILY_TO}.csv"
    frame = fetch_yahoo_daily(ticker, DAILY_FROM, DAILY_TO)
    n_rows = len(frame)
    if n_rows == 0:
        print(f"{ticker}: nothing returned, skipped")
        continue
    frame.to_csv(path)
    yahoo_files[short_name] = path
    first_day = frame.index.min()
    last_day = frame.index.max()
    print(f"{ticker}: {n_rows} rows, {first_day:%Y-%m-%d} to {last_day:%Y-%m-%d}")
''')

code(r'''
have_spy = "spy" in yahoo_files
if have_spy:
    spy_daily = pd.read_csv(yahoo_files["spy"], index_col="date", parse_dates=True)
    has_dividends = "Dividends" in spy_daily.columns
else:
    spy_daily = pd.DataFrame()
    has_dividends = False

dividends_path = None
if has_dividends:
    paid = spy_daily["Dividends"] > 0
    dividends = spy_daily.loc[paid, ["Dividends"]]
    dividends_path = f"{RAW_DAILY_DIR}/spy_ex_dividend_dates.csv"
    dividends.to_csv(dividends_path)
    print("SPY ex-dividend dates (roadmap §2.4):")
    print(dividends)
else:
    print("No dividend data returned; Part 2 will flag the ex-dates from a fixed list instead.")
''')

md(r'''
## 6 · Combine the chunks into one file per price side

Values are left exactly as Dukascopy sent them. The only changes are time ordering and dropping a timestamp that appears in two chunks. The chunk files stay in Drive untouched (§2.6).
''')

code(r'''
def combine_side(side):
    """Stack one price side's chunk files into one CSV in time order, dropping repeated timestamps.
    Returns (output path, duplicates removed, rows written)."""
    pattern = f"{RAW_MINUTE_DIR}/{INSTRUMENT}_m1_{side}_*.csv"
    paths = glob.glob(pattern)
    paths.sort()
    if not paths:
        raise FileNotFoundError(f"No chunk files match {pattern}")
    frames = [pd.read_csv(p) for p in paths]
    stacked = pd.concat(frames, ignore_index=True)
    ts_col = find_timestamp_column(stacked.columns)
    rows_before = len(stacked)
    stacked = stacked.drop_duplicates(subset=ts_col, keep="first")
    stacked = stacked.sort_values(ts_col)
    rows_after = len(stacked)
    outfile = f"{COMBINED_DIR}/{INSTRUMENT}_m1_{side}_{SAMPLE_LABEL}.csv"
    stacked.to_csv(outfile, index=False)
    removed = rows_before - rows_after
    return outfile, removed, rows_after
''')

code(r'''
combined_files = {}
for side in PRICE_SIDES:
    outfile, removed, rows = combine_side(side)
    combined_files[side] = outfile
    print(f"{side}: {rows} rows, {removed} repeated timestamps dropped -> {outfile}")
''')

md(r'''
## 7 · Check the bars before doing anything else (§2.2 step 4, §2.5)

The regular session is 09:30–15:59 US/Eastern: **390** one-minute bars, or **210** on an early-close day (3 July, 28 November and 24 December in 2025). Any session that does not match the [official NYSE calendar](https://ir.theice.com/press/news-details/2025/NYSE-Group-Announces-2026-2027-and-2028-Holiday-and-Early-Closings-Calendar/default.aspx) is listed below, including any unscheduled closure.

Each day is counted two ways: the **bars present** and the **bars that traded** (volume above zero). The difference is the flat bars.

- *missing session* and *short session* are judged on the bars present, since a missing bar is what corrupts $t$.
- *trading on a closed day*, *no trading on an open day* and *more traded bars than expected* are judged on the bars that traded, so the flat rows of a weekend or holiday are not flagged.

On an early-close day, "more traded bars than expected" means the CFD feed kept quoting after the 13:00 close. The Part 2 cleaning notebook cuts those bars.
''')

code(r'''
# Official NYSE full closures and 1:00 pm early closes, 2025 and 2026
NYSE_HOLIDAYS = ["2025-01-01", "2025-01-09", "2025-01-20", "2025-02-17", "2025-04-18",
                 "2025-05-26", "2025-06-19", "2025-07-04", "2025-09-01", "2025-11-27",
                 "2025-12-25",
                 "2026-01-01", "2026-01-19", "2026-02-16", "2026-04-03", "2026-05-25",
                 "2026-06-19", "2026-07-03", "2026-09-07", "2026-11-26", "2026-12-25"]
NYSE_EARLY_CLOSES = ["2025-07-03", "2025-11-28", "2025-12-24",
                     "2026-11-27", "2026-12-24"]
FULL_SESSION_BARS = 390   # 09:30 to 15:59 ET
HALF_SESSION_BARS = 210   # 09:30 to 12:59 ET
''')

code(r'''
def expected_sessions(date_from, date_to):
    """NYSE calendar for [date_from, date_to): one row per session with the number of 1-minute bars it should have."""
    weekdays = pd.bdate_range(date_from, date_to, inclusive="left")
    holidays = pd.to_datetime(NYSE_HOLIDAYS)
    early = pd.to_datetime(NYSE_EARLY_CLOSES)
    sessions = weekdays.difference(holidays)
    expected = pd.Series(FULL_SESSION_BARS, index=sessions, name="expected_bars")
    is_early = sessions.isin(early)
    expected[is_early] = HALF_SESSION_BARS
    expected.index.name = "date"
    return expected
''')

code(r'''
def regular_hours_bar_counts(path):
    """Bars per day between 09:30 and 15:59 US/Eastern: the bars present, the bars that traded (volume above zero),
    and the flat bars in between."""
    frame = read_dukascopy_csv(path)
    eastern = frame.tz_convert("America/New_York")
    session = eastern.between_time("09:30", "15:59")
    dates = session.index.date
    traded = session["volume"] > 0
    present_counts = session.groupby(dates).size()
    traded_counts = traded.groupby(dates).sum()
    counts = pd.DataFrame({"actual_bars": present_counts, "traded_bars": traded_counts})
    counts.index = pd.to_datetime(counts.index)
    counts.index.name = "date"
    counts["flat_bars"] = counts["actual_bars"] - counts["traded_bars"]
    return counts
''')

code(r'''
def compare_sessions(expected, actual):
    """Line up the expected bars with the bars present and traded each day, and label every mismatch."""
    table = pd.concat([expected, actual], axis=1, sort=True)
    table = table.fillna(0)
    table = table.astype(int)
    table["difference"] = table["actual_bars"] - table["expected_bars"]
    open_day = table["expected_bars"] > 0
    traded_any = table["traded_bars"] > 0
    closed_with_trading = ~open_day & traded_any
    missing = open_day & (table["actual_bars"] == 0)
    no_trading = open_day & ~missing & ~traded_any
    short = open_day & (table["difference"] < 0) & ~missing
    extra = open_day & (table["traded_bars"] > table["expected_bars"])
    conditions = [closed_with_trading, missing, no_trading, short, extra]
    labels = ["trading on a closed day", "missing session", "no trading on an open day",
              "short session", "more traded bars than expected"]
    table["flag"] = np.select(conditions, labels, default="")
    return table
''')

code(r'''
expected_bars = expected_sessions(MINUTE_FROM, MINUTE_TO)
n_sessions = len(expected_bars)
expected_total = expected_bars.sum()
print(f"NYSE calendar {MINUTE_FROM} to {MINUTE_TO} (end exclusive): {n_sessions} sessions, {expected_total:,} regular-hours bars expected")

session_checks = {}
for side in PRICE_SIDES:
    actual = regular_hours_bar_counts(combined_files[side])
    table = compare_sessions(expected_bars, actual)
    check_path = f"{LOG_DIR}/session_check_{side}.csv"
    table.to_csv(check_path)
    session_checks[side] = table
    open_days = table["expected_bars"] > 0
    open_table = table[open_days]
    present_total = open_table["actual_bars"].sum()
    traded_total = open_table["traded_bars"].sum()
    flat_total = open_table["flat_bars"].sum()
    days_with_flats = (open_table["flat_bars"] > 0).sum()
    sessions_traded = (open_table["traded_bars"] > 0).sum()
    flagged = table[table["flag"] != ""]
    n_flagged = len(flagged)
    label = side.upper()
    print(f"\n{label}: {sessions_traded} of {n_sessions} sessions traded, "
          f"{present_total:,} regular-hours bars present, {traded_total:,} traded")
    print(f"  flat (zero-volume) bars inside sessions: {flat_total:,}, on {days_with_flats} days")
    if n_flagged == 0:
        print("  every session matches the calendar")
    else:
        flag_counts = flagged["flag"].value_counts()
        print(flag_counts)
        top_flagged = flagged.head(30)
        print(top_flagged)
''')

md(r'''
## 8 · Spot check against the listed ETF (§2.2 step 6)

This compares the close of the Dukascopy 15:59 bar (bid side) with the listed SPY close from Yahoo, day by day. The bid should sit a cent or so below the close. A steady gap of more than a few cents would mean the CFD carries a price offset.
''')

code(r'''
def last_regular_close(path):
    """Close of the last regular-hours bar each day (15:59 ET), which is the price going into the 16:00 close."""
    frame = read_dukascopy_csv(path)
    eastern = frame.tz_convert("America/New_York")
    session = eastern.between_time("09:30", "15:59")
    dates = session.index.date
    closes = session.groupby(dates)["close"].last()
    closes.index = pd.to_datetime(closes.index)
    closes.index.name = "date"
    return closes
''')

code(r'''
spot_path = None
if have_spy:
    duka_close = last_regular_close(combined_files["bid"])
    duka_close = duka_close.rename("dukascopy_bid_1559")
    yahoo_close = spy_daily["Close"].rename("yahoo_close")
    both = pd.concat([duka_close, yahoo_close], axis=1, join="inner", sort=True)
    both["difference"] = both["dukascopy_bid_1559"] - both["yahoo_close"]
    abs_difference = both["difference"].abs()
    both["abs_difference"] = abs_difference
    spot_path = f"{LOG_DIR}/spot_check_vs_yahoo.csv"
    both.to_csv(spot_path)
    difference_stats = both["difference"].describe()
    n_far = (abs_difference > 0.25).sum()
    n_days = len(both)
    print("Dukascopy 15:59 bid close minus listed SPY close ($):")
    print(difference_stats)
    print(f"\nDays more than $0.25 apart: {n_far} of {n_days}")
    worst = both.sort_values("abs_difference", ascending=False)
    print("\nLargest gaps (an early-close day, if the sample has one, shows up here):")
    largest_gaps = worst.head(8)
    print(largest_gaps)
else:
    print("Yahoo SPY data missing, spot check skipped.")
''')

md("## 9 · Package everything for upload")

code(r'''
def count_csv_rows(path):
    """Data rows in a CSV file, not counting the header line."""
    with open(path) as handle:
        lines = sum(1 for _ in handle)
    return lines - 1
''')

code(r'''
def file_fingerprint(path):
    """Size in bytes and SHA-256 of a file, so the uploaded copy can be checked against the one in Drive."""
    digest = hashlib.sha256()
    with open(path, "rb") as handle:
        block = handle.read(1048576)
        while block:
            digest.update(block)
            block = handle.read(1048576)
    size = os.path.getsize(path)
    sha = digest.hexdigest()
    return size, sha
''')

code(r'''
yahoo_paths = [p for p in yahoo_files.values()]
check_paths = [f"{LOG_DIR}/session_check_{side}.csv" for side in PRICE_SIDES]
package_files = [combined_files["bid"], combined_files["ask"]] + yahoo_paths
package_files = package_files + [download_log_path] + check_paths
if have_daily_duka:
    package_files.append(daily_duka_file)
if dividends_path:
    package_files.append(dividends_path)
if spot_path:
    package_files.append(spot_path)

entries = []
for path in package_files:
    size, sha = file_fingerprint(path)
    rows = count_csv_rows(path)
    relative = os.path.relpath(path, BASE_DIR)
    entries.append({"file": relative, "rows": rows, "bytes": size, "sha256": sha})

created = datetime.now(timezone.utc)
manifest = {"project": "Gamma Capture calibration, Lehigh MFE Fall 2026",
            "roadmap_sections": "2.1 The Pull, 2.2 Export Procedure, 2.5 Session Check",
            "created_utc": created.isoformat(),
            "instrument": INSTRUMENT,
            "minute_range": {"from": MINUTE_FROM, "to_exclusive": MINUTE_TO},
            "daily_range": {"from": DAILY_FROM, "to_exclusive": DAILY_TO},
            "price_sides": PRICE_SIDES,
            "timestamps": "dukascopy-node CSV: milliseconds since epoch, UTC",
            "minute_flats_included": INCLUDE_FLATS,
            "volume_units": VOLUME_UNITS,
            "node_version": NODE_VERSION,
            "dukascopy_node_version": DUKASCOPY_VERSION,
            "yfinance_version": YFINANCE_VERSION,
            "python_version": sys.version,
            "sample": SAMPLE_LABEL,
            "expected_sessions": n_sessions,
            "expected_regular_hours_bars": int(expected_total),
            "files": entries}

manifest_path = f"{BASE_DIR}/manifest.json"
with open(manifest_path, "w") as handle:
    json.dump(manifest, handle, indent=2)

manifest_table = pd.DataFrame(entries)
print(manifest_table[["file", "rows", "bytes"]])
''')

code(r'''
all_files = package_files + [manifest_path]
with zipfile.ZipFile(ZIP_PATH, "w", compression=zipfile.ZIP_DEFLATED, compresslevel=6) as bundle:
    for path in all_files:
        arcname = os.path.relpath(path, BASE_DIR)
        bundle.write(path, arcname)

zip_bytes = os.path.getsize(ZIP_PATH)
zip_mb = zip_bytes / 1e6
n_files = len(all_files)
print(f"{ZIP_PATH}: {n_files} files, {zip_mb:.1f} MB")
''')

code(r'''
if IN_COLAB:
    colab_files.download(ZIP_PATH)
    print("If the download does not start, the same zip is in your Drive folder.")
else:
    print(f"Zip saved at {ZIP_PATH}")
''')

md(r'''
## Next step

The zip **`gc_data_2025.zip`** holds:

- `combined/spyususd_m1_bid_2025.csv` and `combined/spyususd_m1_ask_2025.csv`: the 2025 minute bars, as sent by Dukascopy, zero-volume minutes included
- `raw/daily/`: Dukascopy daily bars, Yahoo SPY, VIX and VIX1D daily bars, and SPY ex-dividend dates
- `logs/`: the download log, the per-session bar check for each side (bars present, traded and flat), and the spot check against the listed ETF
- `manifest.json`: row counts and SHA-256 hashes for every file

Keep the Drive folder. The Part 2 cleaning notebook (Weeks 3–4) reads the same files when it runs in Colab.
''')


nb_cells = []
for kind, text in cells:
    lines = text.split("\n")
    source = [line + "\n" for line in lines[:-1]] + [lines[-1]]
    cell = {"cell_type": kind, "metadata": {}, "source": source}
    if kind == "code":
        cell["execution_count"] = None
        cell["outputs"] = []
    nb_cells.append(cell)

notebook = {
    "cells": nb_cells,
    "metadata": {
        "colab": {"provenance": [], "toc_visible": True},
        "kernelspec": {"display_name": "Python 3", "language": "python", "name": "python3"},
        "language_info": {"name": "python"},
    },
    "nbformat": 4,
    "nbformat_minor": 0,
}

with open(OUT, "w") as handle:
    json.dump(notebook, handle, indent=1, ensure_ascii=False)

script_lines = ["# Plain-script copy of week03_01_download_data_colab.ipynb, for PyCharm or any Python 3.10+.",
                "# Same code, cell by cell. Each \"# %%\" line starts a notebook cell, so PyCharm and VS Code can run the",
                "# cells one at a time. Run the whole thing with: python week03_01_download_data.py", ""]
for kind, text in cells:
    if kind == "markdown":
        script_lines.append("")
        script_lines.append("# %% [markdown]")
        script_lines.extend("# " + line if line else "#" for line in text.split("\n"))
    else:
        script_lines.append("")
        script_lines.append("# %%")
        script_lines.append(text)
script_path = OUT.replace("_colab.ipynb", ".py")
with open(script_path, "w") as handle:
    handle.write("\n".join(script_lines) + "\n")
print(f"wrote {script_path}")

n_code = sum(1 for k, _ in cells if k == "code")
print(f"wrote {OUT}: {len(cells)} cells ({n_code} code)")
