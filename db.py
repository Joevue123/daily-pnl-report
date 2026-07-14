"""Read-only against the `trades` table owned by Project #31 (Trade Journal
Database) — this project never writes to it, only queries closed trades for
a given ET calendar day. Same date-boundary convention as Project #29's
risk_check.py (`get_daily_realized_pnl`): compare exit_filled_at converted
to America/New_York against the requested date.
"""
import os
from contextlib import contextmanager

import psycopg2
import psycopg2.extras

DATABASE_URL = os.getenv("DATABASE_URL")


@contextmanager
def _conn():
    conn = psycopg2.connect(DATABASE_URL)
    try:
        yield conn
    finally:
        conn.close()


def fetch_closed_trades_for_date(trading_date: str) -> list[dict]:
    """trading_date: YYYY-MM-DD (ET calendar date the trade's exit filled on)."""
    with _conn() as conn, conn.cursor(cursor_factory=psycopg2.extras.RealDictCursor) as cur:
        cur.execute(
            "SELECT ticker, direction, cq, qty, entry_fill_price, intended_stop, "
            "exit_fill_price, pnl_usd, outcome, exit_filled_at "
            "FROM trades "
            "WHERE status = 'closed' "
            "AND (exit_filled_at AT TIME ZONE 'America/New_York')::date = %s "
            "ORDER BY exit_filled_at",
            (trading_date,),
        )
        return [
            {**row, "qty": float(row["qty"]) if row["qty"] is not None else None,
             "entry_fill_price": float(row["entry_fill_price"]) if row["entry_fill_price"] is not None else None,
             "intended_stop": float(row["intended_stop"]) if row["intended_stop"] is not None else None,
             "exit_fill_price": float(row["exit_fill_price"]) if row["exit_fill_price"] is not None else None,
             "pnl_usd": float(row["pnl_usd"]) if row["pnl_usd"] is not None else None}
            for row in cur.fetchall()
        ]
