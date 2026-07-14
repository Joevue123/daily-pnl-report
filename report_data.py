"""Computes P&L, win rate, and R-multiple stats from a day's closed trades
— pure logic, no network/DB. Expects trade dicts shaped like rows from
Project #31's `trades` table (this project only reads it): ticker,
direction, cq, qty, entry_fill_price, intended_stop, pnl_usd, outcome.
"""
import statistics

R_BUCKETS = [
    ("< -2R", None, -2.0),
    ("-2R to -1R", -2.0, -1.0),
    ("-1R to 0R", -1.0, 0.0),
    ("0R to 1R", 0.0, 1.0),
    ("1R to 2R", 1.0, 2.0),
    ("> 2R", 2.0, None),
]


def compute_r_multiple(trade: dict) -> float | None:
    """pnl_usd expressed as a multiple of the dollar risk the trade was
    entered with (entry vs. intended stop, times size). None if the risk
    can't be determined (missing stop/entry, or zero risk).
    """
    entry = trade.get("entry_fill_price")
    stop = trade.get("intended_stop")
    qty = trade.get("qty")
    pnl = trade.get("pnl_usd")

    if entry is None or stop is None or qty is None or pnl is None:
        return None

    risk_per_share = abs(entry - stop)
    if risk_per_share <= 0:
        return None

    total_risk = risk_per_share * qty
    if total_risk <= 0:
        return None

    return pnl / total_risk


def r_multiple_distribution(r_multiples: list[float]) -> dict[str, int]:
    dist = {label: 0 for label, _, _ in R_BUCKETS}
    for r in r_multiples:
        for label, lo, hi in R_BUCKETS:
            if (lo is None or r >= lo) and (hi is None or r < hi):
                dist[label] += 1
                break
    return dist


def build_report(trades: list[dict]) -> dict:
    """Returns the full set of stats a daily report needs. Trades with an
    unknown outcome value are counted toward `trade_count`/P&L but not
    toward win rate's win/loss buckets.
    """
    if not trades:
        return {
            "trade_count": 0, "total_pnl": 0.0, "win_rate": None,
            "wins": 0, "losses": 0, "other": 0,
            "avg_r": None, "r_distribution": r_multiple_distribution([]),
            "best_trade": None, "worst_trade": None,
        }

    total_pnl = sum(t["pnl_usd"] for t in trades)
    wins = sum(1 for t in trades if t.get("outcome") == "WIN")
    losses = sum(1 for t in trades if t.get("outcome") == "LOSS")
    other = len(trades) - wins - losses
    win_rate = wins / len(trades) * 100

    r_multiples = [compute_r_multiple(t) for t in trades]
    valid_rs = [r for r in r_multiples if r is not None]
    avg_r = statistics.mean(valid_rs) if valid_rs else None

    best_trade = max(trades, key=lambda t: t["pnl_usd"])
    worst_trade = min(trades, key=lambda t: t["pnl_usd"])

    return {
        "trade_count": len(trades),
        "total_pnl": total_pnl,
        "win_rate": win_rate,
        "wins": wins,
        "losses": losses,
        "other": other,
        "avg_r": avg_r,
        "r_distribution": r_multiple_distribution(valid_rs),
        "best_trade": best_trade,
        "worst_trade": worst_trade,
    }
