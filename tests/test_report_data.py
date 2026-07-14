"""Offline tests for report_data.py — no network or database needed."""
import pytest

import report_data as rd


def _trade(ticker="SPY", pnl=0.0, outcome="WIN", entry=100.0, stop=99.0, qty=10):
    return {
        "ticker": ticker, "direction": "BULL", "cq": "HIGH", "qty": qty,
        "entry_fill_price": entry, "intended_stop": stop, "pnl_usd": pnl, "outcome": outcome,
    }


# --- compute_r_multiple ---

def test_r_multiple_basic_calculation():
    # risk = |100-99| * 10 = 10; pnl = 20 -> R = 2.0
    trade = _trade(entry=100.0, stop=99.0, qty=10, pnl=20.0)
    assert rd.compute_r_multiple(trade) == pytest.approx(2.0)


def test_r_multiple_negative_for_a_loss():
    trade = _trade(entry=100.0, stop=99.0, qty=10, pnl=-5.0)
    assert rd.compute_r_multiple(trade) == pytest.approx(-0.5)


def test_r_multiple_none_when_stop_missing():
    trade = _trade(entry=100.0, stop=99.0)
    trade["intended_stop"] = None
    assert rd.compute_r_multiple(trade) is None


def test_r_multiple_none_when_entry_equals_stop():
    trade = _trade(entry=100.0, stop=100.0)
    assert rd.compute_r_multiple(trade) is None


def test_r_multiple_none_when_pnl_missing():
    trade = _trade()
    trade["pnl_usd"] = None
    assert rd.compute_r_multiple(trade) is None


# --- r_multiple_distribution ---

def test_distribution_buckets_correctly():
    dist = rd.r_multiple_distribution([-3.0, -1.5, -0.5, 0.5, 1.5, 3.0])
    assert dist["< -2R"] == 1
    assert dist["-2R to -1R"] == 1
    assert dist["-1R to 0R"] == 1
    assert dist["0R to 1R"] == 1
    assert dist["1R to 2R"] == 1
    assert dist["> 2R"] == 1


def test_distribution_empty_list():
    dist = rd.r_multiple_distribution([])
    assert all(count == 0 for count in dist.values())


# --- build_report ---

def test_build_report_empty_day():
    report = rd.build_report([])
    assert report["trade_count"] == 0
    assert report["total_pnl"] == 0.0
    assert report["win_rate"] is None
    assert report["best_trade"] is None


def test_build_report_computes_pnl_and_win_rate():
    trades = [
        _trade(pnl=100.0, outcome="WIN"),
        _trade(pnl=-50.0, outcome="LOSS"),
        _trade(pnl=30.0, outcome="WIN"),
    ]
    report = rd.build_report(trades)
    assert report["trade_count"] == 3
    assert report["total_pnl"] == pytest.approx(80.0)
    assert report["wins"] == 2
    assert report["losses"] == 1
    assert report["win_rate"] == pytest.approx(200 / 3)


def test_build_report_counts_unknown_outcomes_as_other():
    trades = [_trade(pnl=10.0, outcome="WIN"), _trade(pnl=0.0, outcome="TIMEOUT")]
    report = rd.build_report(trades)
    assert report["wins"] == 1
    assert report["losses"] == 0
    assert report["other"] == 1


def test_build_report_identifies_best_and_worst_trade():
    trades = [
        _trade(ticker="AAPL", pnl=-200.0, outcome="LOSS"),
        _trade(ticker="MSFT", pnl=500.0, outcome="WIN"),
        _trade(ticker="NVDA", pnl=50.0, outcome="WIN"),
    ]
    report = rd.build_report(trades)
    assert report["best_trade"]["ticker"] == "MSFT"
    assert report["worst_trade"]["ticker"] == "AAPL"


def test_build_report_avg_r_ignores_trades_without_valid_risk():
    trades = [
        _trade(entry=100.0, stop=99.0, qty=10, pnl=20.0),   # R = 2.0
        _trade(entry=100.0, stop=100.0, qty=10, pnl=5.0),   # no valid risk -> excluded
    ]
    report = rd.build_report(trades)
    assert report["avg_r"] == pytest.approx(2.0)
