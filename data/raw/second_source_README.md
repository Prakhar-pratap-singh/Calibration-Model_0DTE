# Second source for the roadmap 2.2 step 6 spot check

`second_source_spy_closes_2025Q4.csv`: listed SPY (NYSE Arca) unadjusted daily closes, 2025-09-24 to 2025-12-23
(64 sessions), from https://www.financialcontent.com/quote/NY:SPY/historical (retrieved 2026-11-26 with a web tool
that transcribes the page). Only closes are used. One row on that page (2025-10-08) had a low above its open,
so the open/high/low columns were not taken. The download notebook (week03_01) runs the same check against
Yahoo Finance for the whole year when it is run in Colab or on a laptop.
