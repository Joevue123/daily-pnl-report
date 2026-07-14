"""Tests report_html.py against a real WeasyPrint render — no network/DB,
but this confirms actual valid PDF bytes come out, not just that the
function doesn't raise.
"""
import report_data
import report_html


def _sample_report():
    trades = [
        {"ticker": "SPY", "direction": "BULL", "cq": "HIGH", "qty": 10,
         "entry_fill_price": 420.0, "intended_stop": 418.0, "pnl_usd": 40.0, "outcome": "WIN"},
        {"ticker": "QQQ", "direction": "BEAR", "cq": "MED", "qty": 5,
         "entry_fill_price": 350.0, "intended_stop": 352.0, "pnl_usd": -30.0, "outcome": "LOSS"},
    ]
    return report_data.build_report(trades)


def test_render_html_includes_key_figures():
    html = report_html.render_html(_sample_report(), "2026-07-13")
    assert "2026-07-13" in html
    assert "SPY" in html
    assert "QQQ" in html
    assert "$40.00" in html or "40.00" in html


def test_render_html_handles_empty_day():
    report = report_data.build_report([])
    html = report_html.render_html(report, "2026-07-14")
    assert "0 closed trade(s)" in html
    assert "n/a" in html  # best/worst trade


def test_render_pdf_produces_valid_pdf_bytes():
    html = report_html.render_html(_sample_report(), "2026-07-13")
    pdf_bytes = report_html.render_pdf(html)
    assert pdf_bytes[:5] == b"%PDF-"
    assert len(pdf_bytes) > 500  # a real rendered document, not an empty stub


def test_render_pdf_handles_empty_day_report():
    report = report_data.build_report([])
    html = report_html.render_html(report, "2026-07-14")
    pdf_bytes = report_html.render_pdf(html)
    assert pdf_bytes[:5] == b"%PDF-"
