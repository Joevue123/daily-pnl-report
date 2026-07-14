"""Full-flow test: seeded `trades` table (Project #31's schema) -> real
report computation -> real WeasyPrint PDF -> emailer with smtplib mocked
(so this never sends real mail or needs real credentials). Requires a
reachable Postgres at DATABASE_URL; point it at a disposable database, not
production.
"""
import sys
from unittest.mock import MagicMock

import psycopg2
import pytest

import db
import emailer
import generate_report

TRADES_SCHEMA = """
CREATE TABLE IF NOT EXISTS trades (
    id               BIGSERIAL PRIMARY KEY,
    alpaca_order_id  TEXT UNIQUE NOT NULL,
    ticker           TEXT NOT NULL,
    direction        TEXT NOT NULL,
    score            INT,
    cq               TEXT,
    qty              NUMERIC,
    entry_fill_price NUMERIC,
    intended_stop    NUMERIC,
    exit_fill_price  NUMERIC,
    exit_filled_at   TIMESTAMPTZ,
    outcome          TEXT,
    pnl_usd          NUMERIC,
    status           TEXT NOT NULL DEFAULT 'open'
);
"""


def _insert_trade(order_id, ticker, exit_filled_at_et, status="closed", outcome="WIN", pnl=100.0):
    with psycopg2.connect(db.DATABASE_URL) as conn, conn.cursor() as cur:
        cur.execute(
            "INSERT INTO trades (alpaca_order_id, ticker, direction, qty, entry_fill_price, "
            "intended_stop, exit_fill_price, exit_filled_at, outcome, pnl_usd, status) "
            "VALUES (%s, %s, 'BULL', 10, 100.0, 99.0, 101.0, %s AT TIME ZONE 'America/New_York', %s, %s, %s)",
            (order_id, ticker, exit_filled_at_et, outcome, pnl, status),
        )
        conn.commit()


@pytest.fixture(autouse=True)
def clean_table():
    with psycopg2.connect(db.DATABASE_URL) as conn, conn.cursor() as cur:
        cur.execute(TRADES_SCHEMA)
        cur.execute("DELETE FROM trades")
        conn.commit()
    yield


def test_generate_builds_report_and_real_pdf():
    _insert_trade("order-1", "SPY", "2026-07-13 15:30:00", outcome="WIN", pnl=120.0)
    _insert_trade("order-2", "QQQ", "2026-07-13 14:00:00", outcome="LOSS", pnl=-40.0)

    result = generate_report.generate("2026-07-13")

    assert result["report"]["trade_count"] == 2
    assert result["report"]["total_pnl"] == pytest.approx(80.0)
    assert result["pdf_bytes"][:5] == b"%PDF-"


def test_generate_empty_day_still_produces_pdf():
    result = generate_report.generate("2026-01-01")
    assert result["report"]["trade_count"] == 0
    assert result["pdf_bytes"][:5] == b"%PDF-"


def test_cli_writes_pdf_file_and_skips_email_when_not_configured(tmp_path, monkeypatch, capsys):
    _insert_trade("order-1", "SPY", "2026-07-13 15:30:00", outcome="WIN", pnl=120.0)

    out_path = tmp_path / "report.pdf"
    monkeypatch.setattr(sys, "argv", ["generate_report.py", "--date", "2026-07-13", "--out", str(out_path)])
    monkeypatch.setattr(emailer, "EMAIL_FROM", "")  # not configured

    generate_report.main()

    assert out_path.exists()
    assert out_path.read_bytes()[:5] == b"%PDF-"
    captured = capsys.readouterr()
    assert "Saved" in captured.out


def test_cli_sends_email_with_mocked_smtp(tmp_path, monkeypatch):
    _insert_trade("order-1", "SPY", "2026-07-13 15:30:00", outcome="WIN", pnl=120.0)

    out_path = tmp_path / "report.pdf"
    monkeypatch.setattr(sys, "argv", ["generate_report.py", "--date", "2026-07-13", "--out", str(out_path), "--email"])
    monkeypatch.setattr(emailer, "EMAIL_FROM", "bot@example.com")
    monkeypatch.setattr(emailer, "EMAIL_PASSWORD", "secret")
    monkeypatch.setattr(emailer, "EMAIL_TO", "trader@example.com")

    mock_smtp_instance = MagicMock()
    mock_smtp_cm = MagicMock()
    mock_smtp_cm.__enter__.return_value = mock_smtp_instance
    monkeypatch.setattr(emailer.smtplib, "SMTP", lambda *a, **kw: mock_smtp_cm)

    generate_report.main()

    mock_smtp_instance.starttls.assert_called_once()
    mock_smtp_instance.login.assert_called_once_with("bot@example.com", "secret")
    assert mock_smtp_instance.send_message.call_count == 1

    sent_msg = mock_smtp_instance.send_message.call_args[0][0]
    assert sent_msg["To"] == "trader@example.com"
    assert "120.00" in sent_msg["Subject"] or "120" in sent_msg["Subject"]
