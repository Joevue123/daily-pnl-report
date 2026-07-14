# Daily P&L & Risk Report Generator

Auto-generates an end-of-day PDF (and optional email) summary from the trade journal: total P&L,
win rate, R-multiple distribution, and the day's best/worst trade. Reviewing the day's trading
currently means manually querying the trade journal — a daily report makes that a passive habit
instead of a chore.

Read-only against the `trades` table owned by Project #31 (Trade Journal Database) — this repo
never writes to it, and never creates that table itself. On-demand/cron CLI, not a service.

## Setup

```bash
cp .env.example .env   # fill in DATABASE_URL; EMAIL_* only if you want emailed reports
pip install -r requirements-dev.txt
```

WeasyPrint needs Pango/Cairo/GDK-Pixbuf at the OS level, not just `pip install` — see the
Dockerfile for the exact apt packages if installing outside Docker.

## Usage

```bash
docker build -t daily-pnl-report .

docker run --rm --network spx-scanner_default --env-file .env -v $(pwd)/out:/app/out daily-pnl-report
docker run --rm --network spx-scanner_default --env-file .env -v $(pwd)/out:/app/out daily-pnl-report \
  --date 2026-07-10 --email
```

```
=== Daily Report 2026-07-13 ===
3 trade(s) | P&L $-90.00 | Win rate 66.7%
Saved report_2026-07-13.pdf
```

Defaults to today (ET). `--email` sends the same PDF as an attachment if `EMAIL_FROM` /
`EMAIL_PASSWORD` / `EMAIL_TO` are set — otherwise it's skipped with a message, not an error.

## Scheduling

```cron
0 22 * * 1-5 cd /path/to/daily-pnl-report && docker run --rm --network spx-scanner_default --env-file .env -v $(pwd)/out:/app/out daily-pnl-report --email >> /path/to/daily-pnl-report/cron.log 2>&1
```
Run after the close, once Project #31's trade journal has settled the day's exits.

## How it works

1. **`db.py`** — one read-only query: closed trades whose `exit_filled_at` (converted to
   `America/New_York`) falls on the requested date — same date-boundary convention as Project
   #29's `risk_check.py`.
2. **`report_data.py`** — pure stats: total P&L, win rate (wins ÷ all closed trades, timeouts
   included in the denominator), R-multiple per trade (`pnl_usd` ÷ `|entry - intended_stop| × qty`,
   `None` when the risk can't be determined), an R-multiple bucket distribution, and the best/worst
   trade by P&L.
3. **`report_html.py`** — renders those stats into an HTML report, then to PDF via WeasyPrint
   (pure-Python-installable at the pip level; the OS-level rendering libraries are the only real
   dependency difference from the rest of this portfolio).
4. **`emailer.py`** — same SMTP env var convention as `live_spx_scanner.py`'s `_send_email`, but
   this one supports a PDF attachment.

## Tests

```bash
pytest tests/ -v
```

- `test_report_data.py` — pure logic, no network/DB: R-multiple edge cases (missing stop, zero
  risk), distribution bucketing, win-rate/P&L aggregation, best/worst trade selection.
- `test_report_html.py` — a **real** WeasyPrint render (not mocked): confirms actual `%PDF-`
  bytes come out for both a populated and an empty-day report.
- `test_db.py` — seeds the `trades` table exactly as Project #31 defines it, in a real disposable
  Postgres at `DATABASE_URL` (point it at a disposable database, not production): ET-date-boundary
  filtering, excluding open trades, and native-float (not `Decimal`) row values.
- `test_generate_report.py` — full CLI flow against seeded Postgres with a real PDF generated,
  and `smtplib.SMTP` mocked so the email-sending path is exercised (correct recipient, subject,
  attachment) without ever sending real mail or needing real credentials.

## Notes

- A trade with `intended_stop == entry_fill_price` (zero risk) is excluded from the R-multiple
  average and distribution rather than dividing by zero — its P&L still counts toward the day's
  total.
- `win_rate` divides by every closed trade that day, including timeouts/breakevens — not just
  decided wins+losses — matching the live scanner's own backtest aggregation convention.
