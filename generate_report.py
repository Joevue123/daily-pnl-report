#!/usr/bin/env python3
"""CLI entrypoint for the daily P&L & risk report generator.

    python generate_report.py                       # today (ET), saves PDF, prints summary
    python generate_report.py --date 2026-07-10      # a specific past day
    python generate_report.py --email                # also emails the PDF if SMTP is configured

Meant to run once per trading day via cron, after the close, once Project
#31's trade journal has settled the day's fills.
"""
import argparse
import os
from datetime import datetime, timezone
from zoneinfo import ZoneInfo

from dotenv import load_dotenv

load_dotenv()

import db
import emailer
import report_data
import report_html

ET = ZoneInfo("America/New_York")


def generate(trading_date: str | None = None) -> dict:
    trading_date = trading_date or datetime.now(timezone.utc).astimezone(ET).strftime("%Y-%m-%d")
    trades = db.fetch_closed_trades_for_date(trading_date)
    report = report_data.build_report(trades)
    html = report_html.render_html(report, trading_date)
    pdf_bytes = report_html.render_pdf(html)
    return {"trading_date": trading_date, "report": report, "html": html, "pdf_bytes": pdf_bytes}


def main():
    parser = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    parser.add_argument("--date", help="YYYY-MM-DD (ET); defaults to today")
    parser.add_argument("--email", action="store_true", help="also send via email if SMTP is configured")
    parser.add_argument("--out", help="PDF output path; defaults to out/report_<date>.pdf")
    args = parser.parse_args()

    result = generate(args.date)
    report = result["report"]
    trading_date = result["trading_date"]

    print(f"=== Daily Report {trading_date} ===")
    print(f"{report['trade_count']} trade(s) | P&L ${report['total_pnl']:+,.2f} | "
          f"Win rate {report['win_rate']:.1f}%" if report["win_rate"] is not None else
          f"{report['trade_count']} trade(s) | P&L ${report['total_pnl']:+,.2f} | Win rate n/a")

    out_path = args.out or os.path.join("out", f"report_{trading_date}.pdf")
    os.makedirs(os.path.dirname(out_path) or ".", exist_ok=True)
    with open(out_path, "wb") as f:
        f.write(result["pdf_bytes"])
    print(f"Saved {out_path}")

    if args.email:
        win_rate_str = f"{report['win_rate']:.1f}%" if report["win_rate"] is not None else "n/a"
        subject = f"Daily Trading Report — {trading_date} (P&L ${report['total_pnl']:+,.2f})"
        body = (
            f"{report['trade_count']} trade(s), P&L ${report['total_pnl']:+,.2f}, "
            f"win rate {win_rate_str}. Full report attached."
        )
        sent = emailer.send_report_email(subject, body, result["pdf_bytes"], out_path)
        print("Email sent." if sent else "Email skipped (not configured).")


if __name__ == "__main__":
    main()
