"""Seeds the `trades` table exactly as Project #31 (Trade Journal Database)
defines it — this repo never creates that table itself — then verifies
fetch_closed_trades_for_date's ET-date-boundary filtering. Requires a
reachable Postgres at DATABASE_URL; point it at a disposable database,
not production.
"""
import psycopg2
import pytest

import db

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


def test_fetches_only_trades_closed_on_the_requested_et_date():
    _insert_trade("order-1", "SPY", "2026-07-13 15:30:00", pnl=50.0)
    _insert_trade("order-2", "QQQ", "2026-07-14 10:00:00", pnl=75.0)  # different day

    trades = db.fetch_closed_trades_for_date("2026-07-13")

    assert len(trades) == 1
    assert trades[0]["ticker"] == "SPY"


def test_excludes_open_trades():
    _insert_trade("order-1", "SPY", "2026-07-13 15:30:00", status="open")
    trades = db.fetch_closed_trades_for_date("2026-07-13")
    assert trades == []


def test_returns_native_floats_not_decimal():
    _insert_trade("order-1", "SPY", "2026-07-13 15:30:00", pnl=50.0)
    trades = db.fetch_closed_trades_for_date("2026-07-13")
    assert isinstance(trades[0]["pnl_usd"], float)
    assert isinstance(trades[0]["qty"], float)


def test_no_trades_returns_empty_list():
    assert db.fetch_closed_trades_for_date("2026-01-01") == []
