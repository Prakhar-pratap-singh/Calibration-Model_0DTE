"""Build progress/GC_Project_Progress.xlsx: the roadmap, week by week, with status, outputs, results and the real
completion date of each item (taken from the git commit that delivered it)."""
import os
import subprocess

import pandas as pd
from openpyxl import Workbook
from openpyxl.formatting.rule import CellIsRule
from openpyxl.styles import Alignment, Border, Font, PatternFill, Side
from openpyxl.utils import get_column_letter
from openpyxl.worksheet.datavalidation import DataValidation

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
OUT = os.path.join(ROOT, "outputs")


def commit_info(message_prefix):
    log = subprocess.run(["git", "-C", ROOT, "log", "--format=%h|%ad|%s", "--date=short"],
                         capture_output=True, text=True).stdout.splitlines()
    for line in log:
        short, date, subject = line.split("|", 2)
        if subject.startswith(message_prefix):
            return short, date
    return "", ""


C1 = commit_info("Part 1")
C2 = commit_info("Part 2")
C3A = commit_info("Part 3 Weeks 5-6")
C3B = commit_info("Part 3 Weeks 7-8")
C3C = commit_info("Part 3 Weeks 9-10")
C4 = commit_info("Part 4")
DOWNLOAD = ("", "2026-11-25")

key = pd.to_numeric(pd.read_csv(os.path.join(OUT, "key_numbers.csv"), index_col=0)["value"], errors="coerce")
scorecard = pd.read_csv(os.path.join(OUT, "acceptance_scorecard.csv"))

NB1 = "notebooks/week01_02_part1_model_comparison.ipynb"
NB2 = "notebooks/week03_04_part2_data_cleaning.ipynb"
NBD = "notebooks/week03_01_download_data_colab.ipynb"
NB3A = "notebooks/week05_06_part3_counter_and_b.ipynb"
NB3B = "notebooks/week07_08_part3_skellam_and_benchmarks.ipynb"
NB3C = "notebooks/week09_10_part3_pricing.ipynb"
NB4 = "notebooks/week11_12_part4_findings.ipynb"

# (weeks, part, section, task, status, output, key result, commit)
TASKS = [
    ("1-2", "Part 1", "1.1", "Structural comparison GC vs Black-Scholes", "Done", f"{NB1}; docs/part1_comparison_memo.md",
     "Comparison table and the testable divergences", C1),
    ("1-2", "Part 1", "1.2", "Derive lambda = sigma^2 / b^2 by hand; units; halving b -> 4x", "Done", NB1,
     "Exit-time derivation; halving b gives 3.97-3.99x with the re-centering counter", C1),
    ("1-2", "Part 1", "1.2a", "How b is set: b_t = sigma_21d x Close / sqrt(lambda_0)", "Done", NB1,
     "Worked example; calibration pins rho = sqrt(120/390) = 0.555", C1),
    ("1-2", "Part 1", "1.2 / 3.2", "Test both counters: rung (no hysteresis) vs re-centering", "Done", NB1,
     "Rung count grows with sampling (12x at 1 s); re-centering matches sigma^2/b^2", C1),
    ("1-2", "Part 1", "Q1", "Recovery test across the b sweep (simulated 1-s GBM)", "Done",
     "outputs/part1/recovery_test.csv; chart1",
     f"Pooled sigma_gc within {key['Q1 largest pooled recovery error (simulation, N >= 30)']:.2%} of input (N >= 30)", C1),
    ("1-2", "Part 1", "1.5", "Skellam vs BS pricing with matched inputs; convergence as b -> 0", "Done",
     "outputs/part1/pricing_comparison_matched_inputs.csv", "Converges to Bachelier within $0.0001 at b = $0.10", C1),
    ("1-2", "Part 1", "1.6", "Skew: implications of the sponsor's flat lambda(K) = lambda_0", "Done", NB1,
     "K_add = 0, phi term = 0; 3.6 not run", C1),
    ("1-2", "Part 1", "1.7", "Minute-bar undercount by b and sigma, closes-only and high-low", "Done",
     "outputs/part1/undercount_curve.csv",
     f"At rho=0.555: high-low {key['Q9 high-low ratio at rho=0.555 (simulation)']:.1%}, closes {key['Q9 closes ratio at rho=0.555 (simulation)']:.1%}", C1),
    ("1-2", "Part 1", "Deliverable", "Acceptance criteria written before any SPY data", "Done", "docs/acceptance_criteria.md",
     "11 criteria; committed before Part 2 ran", C1),
    ("3-4", "Part 2", "2.1-2.2", "Scripted Dukascopy download (bid, ask) with session check", "Done", NBD,
     "Colab downloader; blocked by Dukascopy 403 on Colab, data supplied instead", DOWNLOAD),
    ("3-4", "Part 2", "2.2", "Verify row counts; spot check against a second source", "Done",
     "outputs/part2/spot_check_vs_listed_spy.csv", "Median gap to listed SPY close -$0.05; no CFD offset", C2),
    ("3-4", "Part 2", "2.4", "Time zone, DST, session definition, half days", "Done", NB2,
     "237 full + 3 half sessions; 10 missing (exclusive end-date bug)", C2),
    ("3-4", "Part 2", "2.4", "Off-hours, flat vs missing bars, weekends excluded from t", "Done",
     "outputs/part2/bars_excluded_by_rule.csv", "No movement outside 09:30-15:59; flat bars 0.05%", C2),
    ("3-4", "Part 2", "2.4", "Ex-dividend dates flagged; price resolution vs b", "Done", "docs/data_quality_report.md",
     "4 ex-dates; smallest b is 22 ticks", C2),
    ("3-4", "Part 2", "2.6", "Storage: monthly files, single column set, raw kept", "Done", "data/processed/minute/",
     "12 monthly files (Parquet when pyarrow is available)", C2),
    ("3-4", "Part 2", "2.7", "Volatility profile and fixed jump-day list", "Done", "data/processed/jump_days.csv",
     "35 jump days in 2025, 32 in the minute sample", C2),
    ("3-4", "Part 2", "Deliverable", "Data quality report and written decisions", "Done", "docs/data_quality_report.md",
     "Rule, session definition, overnight treatment stated", C2),
    ("5-6", "Part 3", "3.2", "Crossing counter with unit tests (4 hand cases + suite)", "Done", "tests/test_gclib.py",
     "22 tests pass", C3A),
    ("5-6", "Part 3", "3.3 (1-5)", "b series with inputs; vs price and sigma_21; tick check", "Done",
     "outputs/part3/b_series_2025.csv; chart3",
     f"Median b ${key['Q2 median calibrated b ($)']:.2f}; pooled-sigma b $0.66 vs $0.74 reference", C3A),
    ("5-6", "Part 3", "3.3 (6)", "Observed count vs lambda_0 = 120, session by session", "Done",
     "data/processed/crossings_2025.csv; chart4",
     f"Median observed/expected {key['Q3 observed / expected, median']:.2f}; Spearman with next session {key['Q3 Spearman with next-session RV ratio']:.2f}", C3A),
    ("5-6", "Part 3", "3.3 (7)", "Diagnostic b sweep; sigma_gc vs b", "Done", "outputs/part3/b_sweep_by_session.csv; chart2",
     f"Median abs. elasticity {key['Q2 median abs. elasticity at calibrated b']:.3f} (stable)", C3A),
    ("5-6", "Part 3", "3.3 (8)", "Test the lambda_0 pin", "Done", NB3A,
     f"Data would choose {key['Q7 mean corrected crossing rate (pin 120)']:.0f}; overnight share {key['Q7 overnight share of close-to-close variance']:.0%}", C3A),
    ("5-6", "Part 3", "3.3 (9-11)", "Window 10/21/63; anchor convention; fixed b", "Done",
     "outputs/part3/window_length_comparison.csv", "21 days most informative; anchor shifts N by +0.3%", C3A),
    ("7-8", "Part 3", "3.4", "Directional counts; Poisson dispersion; independence", "Done",
     "outputs/part3/poisson_dispersion.csv",
     f"CE {key['Q4 Crossing Efficiency 30 min']:.2f} (30 min); adjusted dispersion up to {key['Q4 worst adjusted dispersion']:.2f}", C3B),
    ("7-8", "Part 3", "3.4", "phi from the previous five sessions (lag verified)", "Done", "outputs/part3/phi_lag5_series.csv",
     "Median 1.02; never <= 0; lag carries no same-day information", C3B),
    ("7-8", "Part 3", "3.4", "x_net vs fitted Skellam, body and tails", "Done", "outputs/part3/x_net_skellam_tails.csv; chart6",
     "Body fits; 99.8% tail 2.1x nominal", C3B),
    ("7-8", "Part 3", "3.5", "Benchmark vs close-to-close and Parkinson; jump vs ordinary days", "Done",
     "outputs/part3/estimator_agreement_jump_vs_ordinary.csv; chart5",
     f"Jump distortion GC {key['Q5 jump-day distortion GC']:+.2f}, CC {key['Q5 jump-day distortion close-to-close']:+.2f}, Parkinson {key['Q5 jump-day distortion Parkinson']:+.2f}", C3B),
    ("7-8", "Part 3", "3.5", "Forecast next-session RV; estimator noise", "Done", "outputs/part3/forecast_comparison.csv",
     "GC corrected lowest QLIKE at 1- and 5-session windows", C3B),
    ("9-10", "Part 3", "3.6", "Skew calibration (K_add_c, K_add_p, D) on option chains", "Not applicable",
     NB3C, "K_add = 0 by sponsor instruction; no chain data", C3C),
    ("9-10", "Part 3", "3.7", "Verify Skellam pricer against Part 1", "Done", NB3C, "Parity, Bachelier limit and Part 1 table match", C3C),
    ("9-10", "Part 3", "3.7", "Price 0-DTE options vs BS realised vol (like-for-like)", "Done",
     "outputs/part3/pricing_dm_tests.csv; chart8",
     f"Session MSE GC {key['Q8 session MSE GC daily']:.2f} vs BS-21d {key['Q8 session MSE BS realised 21d']:.2f} (p=0.022); vs prior-day RV {key['Q8 session MSE BS realised prior day']:.2f} (tie)", C3C),
    ("9-10", "Part 3", "3.7", "Price vs BS with market implied vol", "Not tested", NB3C,
     "Needs VIX or option-chain data (data/raw/vix_daily.csv)", C3C),
    ("9-10", "Part 3", "3.7", "Errors by moneyness and time of day; straddle at the open", "Done",
     "outputs/part3/pricing_error_by_moneyness.csv",
     "Put wing beyond 1.5 s.d. underpriced 60-78%; straddle mean error -$0.11", C3C),
    ("11-12", "Part 4", "4.1", "Answer the ten questions", "Done", "report/REPORT.md; " + NB4, "All ten answered; Q6 untested", C4),
    ("11-12", "Part 4", "4.2", "Report structure: scorecard, scope, method, parameters, results", "Done", "report/REPORT.md",
     "Generated from outputs by tools/build_report.py", C4),
    ("11-12", "Part 4", "4.3", "Charts to produce (8)", "Done", "outputs/figures/", "7 of 8; chart 7 needs option chains", C4),
    ("11-12", "Part 4", "4.4", "Falsification checks", "Done", "outputs/falsification_checks.csv",
     "One trigger met: overdispersion", C4),
    ("11-12", "Part 4", "4.5", "Next steps", "Done", "report/REPORT.md", "Chains, skew terms, intraday b, intensity model", C4),
]

ARIAL = "Arial"
HEADER_FILL = PatternFill("solid", start_color="1F3864")
HEADER_FONT = Font(name=ARIAL, bold=True, color="FFFFFF", size=10)
BODY_FONT = Font(name=ARIAL, size=10)
BOLD = Font(name=ARIAL, size=10, bold=True)
TITLE = Font(name=ARIAL, size=14, bold=True)
SUBTLE = Font(name=ARIAL, size=9, italic=True, color="595959")
THIN = Side(style="thin", color="BFBFBF")
BORDER = Border(left=THIN, right=THIN, top=THIN, bottom=THIN)
WRAP = Alignment(wrap_text=True, vertical="top")
STATUS_FILLS = {"Done": "C6EFCE", "Not applicable": "D9D9D9", "Not tested": "FFEB9C", "Blocked": "FFC7CE"}


def header_row(sheet, row, headers, widths):
    for column, (title, width) in enumerate(zip(headers, widths), start=1):
        cell = sheet.cell(row=row, column=column, value=title)
        cell.font = HEADER_FONT
        cell.fill = HEADER_FILL
        cell.alignment = Alignment(wrap_text=True, vertical="center")
        cell.border = BORDER
        sheet.column_dimensions[get_column_letter(column)].width = width
    sheet.row_dimensions[row].height = 30


workbook = Workbook()

# ---- Sheet 1: progress by week -----------------------------------------------------------------------------------
progress = workbook.active
progress.title = "Progress by week"
progress["A1"] = "Gamma Capture calibration, SPY 2025: progress against the three-month plan"
progress["A1"].font = TITLE
progress["A2"] = ("Organised by the roadmap's weeks. 'Completed on' is the real date of the git commit that delivered the "
                  "item; the roadmap weeks are the plan's schedule, not dates. Status is chosen from the list in column E.")
progress["A2"].font = SUBTLE
progress.merge_cells("A2:I2")
headers = ["Roadmap weeks", "Part", "Roadmap section", "Task", "Status", "Output file(s)", "Key result",
           "Completed on", "Commit"]
widths = [10, 8, 12, 46, 14, 46, 58, 13, 10]
header_row(progress, 4, headers, widths)
first = 5
for offset, (weeks, part, section, task, status, output, result, commit) in enumerate(TASKS):
    row = first + offset
    values = [weeks, part, section, task, status, output, result, commit[1], commit[0] or "-"]
    for column, value in enumerate(values, start=1):
        cell = progress.cell(row=row, column=column, value=value)
        cell.font = BODY_FONT
        cell.alignment = WRAP
        cell.border = BORDER
    date_cell = progress.cell(row=row, column=8)
    if commit[1]:
        date_cell.value = pd.Timestamp(commit[1]).to_pydatetime()
        date_cell.number_format = "yyyy-mm-dd"
last = first + len(TASKS) - 1
progress.freeze_panes = "A5"
progress.auto_filter.ref = f"A4:I{last}"
status_range = f"E{first}:E{last}"
validation = DataValidation(type="list", formula1='"Done,Not applicable,Not tested,Blocked,In progress"',
                            allow_blank=False)
progress.add_data_validation(validation)
validation.add(status_range)
for status, color in STATUS_FILLS.items():
    rule = CellIsRule(operator="equal", formula=[f'"{status}"'], fill=PatternFill("solid", start_color=color))
    progress.conditional_formatting.add(status_range, rule)

# ---- Sheet 2: summary by part (formulas) --------------------------------------------------------------------------
summary = workbook.create_sheet("Summary by part")
summary["A1"] = "Summary by part (formulas count the Progress sheet)"
summary["A1"].font = TITLE
header_row(summary, 3, ["Part", "Roadmap weeks", "Tasks", "Done", "Not applicable", "Not tested", "Share done",
                        "Share done or not applicable"], [10, 14, 9, 9, 15, 12, 12, 26])
parts = [("Part 1", "1-2"), ("Part 2", "3-4"), ("Part 3", "5-10"), ("Part 4", "11-12")]
src = "'Progress by week'"
for index, (part, weeks) in enumerate(parts):
    row = 4 + index
    summary.cell(row=row, column=1, value=part)
    summary.cell(row=row, column=2, value=weeks)
    summary.cell(row=row, column=3, value=f"=COUNTIFS({src}!$B${first}:$B${last},A{row})")
    summary.cell(row=row, column=4, value=f'=COUNTIFS({src}!$B${first}:$B${last},A{row},{src}!$E${first}:$E${last},"Done")')
    summary.cell(row=row, column=5,
                 value=f'=COUNTIFS({src}!$B${first}:$B${last},A{row},{src}!$E${first}:$E${last},"Not applicable")')
    summary.cell(row=row, column=6,
                 value=f'=COUNTIFS({src}!$B${first}:$B${last},A{row},{src}!$E${first}:$E${last},"Not tested")')
    summary.cell(row=row, column=7, value=f"=IF(C{row}=0,0,D{row}/C{row})")
    summary.cell(row=row, column=8, value=f"=IF(C{row}=0,0,(D{row}+E{row})/C{row})")
total_row = 4 + len(parts)
summary.cell(row=total_row, column=1, value="Total")
for column in range(3, 7):
    letter = get_column_letter(column)
    summary.cell(row=total_row, column=column, value=f"=SUM({letter}4:{letter}{total_row - 1})")
summary.cell(row=total_row, column=7, value=f"=IF(C{total_row}=0,0,D{total_row}/C{total_row})")
summary.cell(row=total_row, column=8, value=f"=IF(C{total_row}=0,0,(D{total_row}+E{total_row})/C{total_row})")
for row in range(4, total_row + 1):
    for column in range(1, 9):
        cell = summary.cell(row=row, column=column)
        cell.font = BOLD if row == total_row else BODY_FONT
        cell.border = BORDER
    summary.cell(row=row, column=7).number_format = "0.0%"
    summary.cell(row=row, column=8).number_format = "0.0%"
summary.cell(row=total_row + 2, column=1,
             value="'Not tested' items wait on data that was not available (option chains or VIX); see Open items.").font = SUBTLE

# ---- Sheet 3: acceptance scorecard ---------------------------------------------------------------------------------
score = workbook.create_sheet("Acceptance scorecard")
score["A1"] = "Acceptance criteria (fixed in Part 1, docs/acceptance_criteria.md) and results"
score["A1"].font = TITLE
header_row(score, 3, ["Criterion", "Question", "Measured", "Verdict"], [10, 40, 80, 46])
for offset, record in enumerate(scorecard.itertuples(index=False)):
    row = 4 + offset
    for column, value in enumerate(record, start=1):
        cell = score.cell(row=row, column=column, value=value)
        cell.font = BODY_FONT
        cell.alignment = WRAP
        cell.border = BORDER
    verdict = score.cell(row=row, column=4)
    text = str(record[3])
    if text.startswith("PASS"):
        verdict.fill = PatternFill("solid", start_color="C6EFCE")
    elif text.startswith("FAIL"):
        verdict.fill = PatternFill("solid", start_color="FFC7CE")
    else:
        verdict.fill = PatternFill("solid", start_color="FFEB9C")
score.cell(row=6 + len(scorecard), column=1, value="Source: outputs/acceptance_scorecard.csv, computed by "
           "notebooks/week11_12_part4_findings.ipynb from the saved outputs of Parts 1-3.").font = SUBTLE

# ---- Sheet 4: key numbers ------------------------------------------------------------------------------------------
numbers = workbook.create_sheet("Key numbers")
numbers["A1"] = "Key numbers behind the ten report questions"
numbers["A1"].font = TITLE
header_row(numbers, 3, ["Quantity", "Value", "Source"], [64, 14, 44])
for offset, (name, value) in enumerate(key.items()):
    row = 4 + offset
    numbers.cell(row=row, column=1, value=name).font = BODY_FONT
    cell = numbers.cell(row=row, column=2, value=float(value))
    cell.font = Font(name=ARIAL, size=10, color="0000FF")
    lowered = name.lower()
    if "share" in lowered or "coverage" in lowered or "error (simulation" in lowered or "ratio at rho" in lowered \
            or "rate - 1" in lowered:
        cell.number_format = "0.0%"
    else:
        cell.number_format = "0.000"
    numbers.cell(row=row, column=3, value="outputs/key_numbers.csv").font = SUBTLE
    for column in range(1, 4):
        numbers.cell(row=row, column=column).border = BORDER

# ---- Sheet 5: open items -------------------------------------------------------------------------------------------
items = workbook.create_sheet("Open items")
items["A1"] = "Open items and what each one unlocks"
items["A1"].font = TITLE
header_row(items, 3, ["Item", "Owner", "Unlocks", "Status"], [58, 16, 60, 14])
OPEN = [
    ("2025 SPY 0-DTE option chains (quotes or trades)", "Prakhar / Louis", "3.6 skew calibration, A10, chart 7, Q6",
     "Open"),
    ("CBOE daily VIX (and VIX1D) file as data/raw/vix_daily.csv", "Prakhar", "BS implied-vol proxy baseline (A10)", "Open"),
    ("Re-pull the 10 missing sessions with the fixed download notebook", "Prakhar", "Full 250-session sample", "Open"),
    ("Confirm the daily lambda_0 definition (previous session's corrected count)", "Louis",
     "Pricing specification sign-off", "Open"),
    ("Confirm the $0.74 b reference (window and price basis)", "Louis", "3.3 step 3 sanity check", "Open"),
    ("Confirm the counter definition used in production (re-centering vs rung)", "Louis",
     "Consistency of sigma_gc = b sqrt(N/t) with production", "Open"),
    ("Empty GitHub repository for this project", "Prakhar", "Push of the full repository", "Open"),
]
for offset, record in enumerate(OPEN):
    row = 4 + offset
    for column, value in enumerate(record, start=1):
        cell = items.cell(row=row, column=column, value=value)
        cell.font = BODY_FONT
        cell.alignment = WRAP
        cell.border = BORDER

for sheet in workbook.worksheets:
    sheet.sheet_view.showGridLines = False

os.makedirs(os.path.join(ROOT, "progress"), exist_ok=True)
path = os.path.join(ROOT, "progress", "GC_Project_Progress.xlsx")
workbook.save(path)
print(f"wrote {path}: {len(TASKS)} tasks")
