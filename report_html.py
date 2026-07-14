"""Renders a report_data.build_report() dict into an HTML page, then to PDF
via WeasyPrint (pure-Python-installable, no headless browser needed).
"""
import weasyprint

CSS = """
body { font-family: Helvetica, Arial, sans-serif; color: #222; margin: 40px; }
h1 { font-size: 20px; margin-bottom: 4px; }
h2 { font-size: 13px; text-transform: uppercase; color: #666; margin-top: 28px; }
.pnl-positive { color: #0a7a3d; }
.pnl-negative { color: #b0271e; }
table { border-collapse: collapse; margin-top: 8px; width: 100%; }
td, th { border: 1px solid #ccc; padding: 6px 10px; text-align: left; font-size: 12px; }
th { background: #f2f2f2; }
.callout { padding: 10px; border-radius: 4px; margin-top: 6px; font-size: 12px; }
.callout.worst { background: #fbeceb; }
.callout.best { background: #eaf7ee; }
"""


def _fmt_usd(v) -> str:
    if v is None:
        return "n/a"
    sign = "-" if v < 0 else ""
    return f"{sign}${abs(v):,.2f}"


def _pnl_class(v) -> str:
    if v is None:
        return ""
    return "pnl-positive" if v >= 0 else "pnl-negative"


def _trade_line(trade: dict | None) -> str:
    if trade is None:
        return "n/a"
    return f"{trade['ticker']} ({trade['direction']}) — {_fmt_usd(trade['pnl_usd'])}"


def render_html(report: dict, trading_date: str) -> str:
    dist_rows = "".join(
        f"<tr><td>{label}</td><td>{count}</td></tr>" for label, count in report["r_distribution"].items()
    )

    win_rate_str = f"{report['win_rate']:.1f}%" if report["win_rate"] is not None else "n/a"
    avg_r_str = f"{report['avg_r']:+.2f}R" if report["avg_r"] is not None else "n/a"

    return f"""<!DOCTYPE html>
<html>
<head><meta charset="UTF-8"><style>{CSS}</style></head>
<body>
<h1>Daily Trading Report — {trading_date}</h1>
<p>{report['trade_count']} closed trade(s)</p>

<h2>Summary</h2>
<table>
<tr><th>Total P&amp;L</th><td class="{_pnl_class(report['total_pnl'])}">{_fmt_usd(report['total_pnl'])}</td></tr>
<tr><th>Win Rate</th><td>{win_rate_str} ({report['wins']}W / {report['losses']}L / {report['other']} other)</td></tr>
<tr><th>Avg R-Multiple</th><td>{avg_r_str}</td></tr>
</table>

<h2>R-Multiple Distribution</h2>
<table>
<tr><th>Bucket</th><th>Count</th></tr>
{dist_rows}
</table>

<h2>Notable Trades</h2>
<div class="callout best"><strong>Best:</strong> {_trade_line(report['best_trade'])}</div>
<div class="callout worst"><strong>Worst:</strong> {_trade_line(report['worst_trade'])}</div>
</body>
</html>"""


def render_pdf(html: str) -> bytes:
    return weasyprint.HTML(string=html).write_pdf()
