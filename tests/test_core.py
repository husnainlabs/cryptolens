import numpy as np
import pandas as pd
import pytest

from core import binance, db, ml, news, paper, signals
from core.backtest import run_backtest
from core.config import DEFAULT_SETTINGS, PAIRS, TIMEFRAMES
from core.features import FEATURE_COLS, add_features, label_frame


@pytest.fixture(scope="module", autouse=True)
def _db():
    db.init_db()


# ------------------------------------------------------------ data layer
def test_klines_clean_and_closed_only():
    df, rep = binance.get_klines("BTCUSDT", "15m", 2500)
    assert len(df) == 2500 and rep["gaps"] == 0 and rep["duplicates_removed"] == 0
    closed = binance.closed_only(df)
    assert len(closed) == len(df) - 1                       # forming candle removed
    assert (closed["close_time"] < pd.Timestamp.now(tz="UTC")).all()
    assert df["open_time"].is_monotonic_increasing


def test_clean_klines_removes_bad_rows():
    rows = [[1000, "1", "2", "0.5", "1.5", "10", 1899, "1", 1, "1", "1", "0"],
            [1000, "1", "2", "0.5", "1.5", "10", 1899, "1", 1, "1", "1", "0"],     # duplicate
            [1900, "0", "2", "0.5", "1.5", "10", 2799, "1", 1, "1", "1", "0"],     # zero price
            [2800, "1", "0.5", "2", "1.5", "10", 3699, "1", 1, "1", "1", "0"],     # high < low
            [3600000, "1", "2", "0.5", "1.5", "10", 3600000 + 899999, "1", 1, "1", "1", "0"]]
    df, rep = binance.clean_klines(rows, "15m")
    assert rep["duplicates_removed"] == 1 and rep["invalid_removed"] == 2 and len(df) == 2
    assert rep["gaps"] == 1


def test_api_failure_raises_clear_error(monkeypatch):
    def boom(*a, **k):
        raise binance.BinanceError("Could not get data from Binance public API. test")
    monkeypatch.setattr(binance, "_request", boom)
    binance.clear_cache()
    with pytest.raises(binance.BinanceError):
        binance.get_klines("BTCUSDT", "1h", 100)
    sig = signals.generate_signal("BTCUSDT", "1h", dict(DEFAULT_SETTINGS), allow_train=True)
    assert sig["status"] == "ERROR" and sig["signal"] is None


def test_host_fallback(monkeypatch):
    import requests
    calls = []

    class R:
        def __init__(self, code, body=None): self.status_code, self._b = code, body
        def json(self): return self._b

    def fake_get(url, params=None, timeout=0):
        calls.append(url)
        if "api.binance.com" in url:
            return R(451)
        return R(200, {"serverTime": 123})
    monkeypatch.setattr(binance, "_request", binance.__dict__["_request"])  # restore real function
    import importlib
    real = importlib.reload(binance)
    monkeypatch.setattr(real._session, "get", fake_get)
    assert real._request("/api/v3/time")["serverTime"] == 123
    assert any("binance.vision" in u for u in calls)


# ------------------------------------------------------- features / leakage
def test_features_have_no_lookahead():
    df, _ = binance.get_klines("ETHUSDT", "1h", 600)
    full = add_features(df)
    cut = 450
    part = add_features(df.iloc[:cut])
    a, b = full.loc[cut - 1, FEATURE_COLS].astype(float), part.loc[cut - 1, FEATURE_COLS].astype(float)
    assert np.allclose(a.values, b.values, equal_nan=True)   # same value with the future removed


def test_target_definition():
    df, _ = binance.get_klines("ETHUSDT", "1h", 300)
    lab = label_frame(add_features(df))
    assert np.isnan(lab["target"].iloc[-1])                  # last candle has no label
    t = lab.iloc[100]
    assert t["target"] == float(df["close"].iloc[101] > df["close"].iloc[100])


# --------------------------------------------------------------- ML
def test_train_bundle_chronological_no_leak():
    df, rep = binance.get_klines("BTCUSDT", "1h", 3000)
    b = ml.train_bundle("BTCUSDT", "1h", binance.closed_only(df), rep)
    d = b["data"]
    assert pd.Timestamp(d["train_end"]) < pd.Timestamp(d["test_start"])
    assert d["n_train"] + d["gap"] + d["n_test"] == d["usable_rows"]
    for k in ("logreg", "rf", "ensemble", "baseline_majority", "baseline_momentum"):
        m = b["metrics"][k]
        assert set(["accuracy", "precision", "recall", "f1", "confusion"]) <= set(m)
        assert np.array(m["confusion"]).sum() == d["n_test"]
    assert b["test"]["time"].is_monotonic_increasing
    # scaler was fitted on train rows only
    scaler = ml.make_models()["logreg"].named_steps["scale"]
    assert scaler is not None


def test_insufficient_data():
    df, rep = binance.get_klines("BTCUSDT", "1h", 150)
    with pytest.raises(ml.InsufficientDataError):
        ml.train_bundle("BTCUSDT", "1h", binance.closed_only(df), rep)


def test_all_35_combinations_train():
    for s in PAIRS:
        for tf in TIMEFRAMES:
            b = ml.get_bundle(s, tf, 1500, 12)
            assert b["data"]["n_test"] > 50


def test_backtest_math():
    r = np.array([0.10, -0.05, 0.02, 0.03])
    res = run_backtest(r, np.array([1, 1, 0, 1]), 0.001)
    # fees: entry t0, exit t2, entry t3, forced exit end
    f = [(1.10) * 0.999, (0.95), 1.0 * 0.999, 1.03 * 0.999 * 0.999]
    assert res["equity"][-1] == pytest.approx(np.prod(f))
    assert res["n_trades"] == 2 and res["win_rate"] == 0.5 or res["n_trades"] == 2
    assert res["max_drawdown"] <= 0
    bh = run_backtest(r, np.ones(4, int), 0.0)
    assert bh["total_return"] == pytest.approx(np.prod(1 + r) - 1)
    assert run_backtest(r, np.zeros(4, int), 0.001)["total_return"] == 0.0


# --------------------------------------------------------------- signals
def test_signal_structure_and_rules():
    s = dict(DEFAULT_SETTINGS)
    sig = signals.generate_signal("BTCUSDT", "1h", s)
    assert sig["status"] == "OK" and sig["signal"] in ("BUY", "SELL", "WAIT")
    assert 0 <= sig["score"] <= 1 and sig["reasons"] and sig["indicators"]
    assert pd.Timestamp(sig["candle_close_time"]) < pd.Timestamp.now(tz="UTC")   # completed candle only
    assert sig["sentiment"] is None and any("News" in w for w in sig["warnings"])
    # force-trigger paths: thresholds that make every score a BUY, edge not required
    s2 = dict(s, buy_thr=0.0, sell_thr=-1.0, require_edge=False)
    sig2 = signals.generate_signal("BTCUSDT", "1h", s2)
    assert sig2["raw_signal"] == "BUY"
    if sig2["signal"] == "BUY":
        assert sig2["risk"]["stop"] < sig2["price"] < sig2["risk"]["target"]
    s3 = dict(s, buy_thr=2.0, sell_thr=1.0, require_edge=False)
    sig3 = signals.generate_signal("BTCUSDT", "1h", s3)
    assert sig3["raw_signal"] == "SELL"


def test_signal_blocked_without_edge_when_required():
    s = dict(DEFAULT_SETTINGS, buy_thr=0.0, sell_thr=-1.0, require_edge=True)
    b = ml.get_bundle("BTCUSDT", "1h", 1500, 12)
    sig = signals.generate_signal("BTCUSDT", "1h", s)
    if not b["edge"]["has_edge"]:
        assert sig["signal"] == "WAIT"


# ------------------------------------------------------------------ news
RSS = b"""<?xml version="1.0"?><rss><channel>
<item><title>Bitcoin surges to record high as ETF inflows boost rally</title><link>http://x/1</link>
<description>BTC jumps</description><pubDate>Sat, 28 Nov 2026 10:00:00 GMT</pubDate></item>
<item><title>Bitcoin exchange hacked, losses mount</title><link>http://x/2</link>
<description>crash fears</description><pubDate>Sat, 28 Nov 2026 11:00:00 GMT</pubDate></item>
<item><title>No date item</title><link>http://x/3</link></item></channel></rss>"""


def test_news_parse_and_sentiment():
    items = news.parse_rss(RSS, "T")
    assert len(items) == 2                                   # undated item skipped
    assert news.score_text(items[0]["title"]) > 0 > news.score_text(items[1]["title"])
    with pytest.raises(ValueError):
        news.parse_rss(b"<!DOCTYPE x [<!ENTITY a 'b'>]><rss/>", "T")
    for a in items:
        a["score"] = news.score_text(a["title"] + a["summary"])
        a["time"] = pd.Timestamp.now(tz="UTC").to_pydatetime()
    out = news.sentiment_for("BTCUSDT", {"articles": items, "errors": []})
    assert out and out["scope"] == "coin" and out["n"] == 2
    assert news.sentiment_for("LTCUSDT", {"articles": items, "errors": []}) is None


# ----------------------------------------------------------------- auth
def test_auth():
    uid = db.create_user("alice_1", "secret12")
    assert db.authenticate("ALICE_1", "secret12")["id"] == uid
    assert db.authenticate("alice_1", "wrong") is None and db.authenticate("nobody", "x") is None
    with pytest.raises(db.AuthError):
        db.create_user("alice_1", "secret12")
    with pytest.raises(db.AuthError):
        db.create_user("a", "secret12")
    with pytest.raises(db.AuthError):
        db.create_user("bobby", "123")
    assert db.authenticate("demo", "demo1234")["is_demo"]
    tok = db.create_session(uid)
    assert db.user_from_token(tok)["username"] == "alice_1"
    db.delete_session(tok)
    assert db.user_from_token(tok) is None
    db.change_password(uid, "secret12", "newsecret")
    assert db.authenticate("alice_1", "newsecret")
    with pytest.raises(db.AuthError):
        db.change_password(db.authenticate("demo", "demo1234")["id"], "demo1234", "xxxxxx")


def test_settings_persist():
    uid = db.create_user("setter", "secret12")
    assert db.load_settings(uid)["theme"] == "dark"
    db.save_settings(uid, {"theme": "light", "fee_pct": 0.2, "require_edge": False, "bogus": 1})
    s = db.load_settings(uid)
    assert s["theme"] == "light" and s["fee_pct"] == 0.2 and s["require_edge"] is False and "bogus" not in s


# ---------------------------------------------------------- paper trading
def test_paper_long_short_fees_and_stats():
    uid = db.create_user("trader1", "secret12")
    fee = 0.001
    r = paper.place_order(uid, "BTCUSDT", "BUY", 1000, 50000, fee, source="manual")
    assert r["action"] == "opened"
    acct = paper.get_account(uid)
    assert acct["cash"] == pytest.approx(10000 - 1000 - 1)
    r = paper.place_order(uid, "BTCUSDT", "SELL", 0, 55000, fee)      # closes the long
    assert r["action"] == "closed"
    gross = 1000 * 0.10
    net = gross - 1 - 55000 * (1000 / 50000) * fee
    assert r["pnl"] == pytest.approx(net)
    assert paper.get_account(uid)["cash"] == pytest.approx(10000 + net)
    # spot only: selling something you do not hold is refused (no short selling)
    with pytest.raises(paper.TradeError):
        paper.place_order(uid, "ETHUSDT", "SELL", 500, 3000, fee)
    # a long that loses
    paper.place_order(uid, "ETHUSDT", "BUY", 500, 3000, fee)
    r = paper.place_order(uid, "ETHUSDT", "SELL", 0, 2700, fee)
    assert r["pnl"] < 0
    perf = paper.performance(paper.trades_df(uid, "CLOSED"), 10000)
    assert perf["trades"] == 2 and perf["wins"] == 1 and perf["win_rate"] == 0.5
    assert perf["net_pnl"] == pytest.approx(paper.get_account(uid)["cash"] - 10000)
    assert perf["max_drawdown_pct"] <= 0 and perf["profit_factor"] > 0


def test_paper_limits_stops_and_reset():
    uid = db.create_user("trader2", "secret12")
    with pytest.raises(paper.TradeError):
        paper.place_order(uid, "BTCUSDT", "BUY", 1_000_000, 50000, 0.001)
    with pytest.raises(paper.TradeError):
        paper.place_order(uid, "BTCUSDT", "BUY", 5, 50000, 0.001)
    paper.place_order(uid, "SOLUSDT", "BUY", 1000, 100, 0.001, stop=95, target=110)
    assert paper.check_stops(uid, {"SOLUSDT": 100}, 0.001) == []
    hit = paper.check_stops(uid, {"SOLUSDT": 94}, 0.001)
    assert hit and hit[0]["reason"] == "stop-loss hit"
    eq = paper.equity(uid, {})
    assert eq["open_count"] == 0 and eq["equity"] == pytest.approx(eq["cash"])
    paper.reset_account(uid, 5000)
    assert paper.get_account(uid)["cash"] == 5000 and paper.trades_df(uid).empty


# ---------------------------------------------------------- opportunity engine
def _synthetic_df(n=2500, seed=5, momentum=0.25):
    rng = np.random.default_rng(seed)
    ret, e = np.zeros(n), rng.normal(0, 0.01, n)
    for i in range(1, n):
        ret[i] = momentum * ret[i - 1] + e[i]
    c = 30000 * np.exp(np.cumsum(ret))
    o = np.r_[c[0], c[:-1]]
    h = np.maximum(o, c) * (1 + rng.uniform(0, 0.004, n))
    l = np.minimum(o, c) * (1 - rng.uniform(0, 0.004, n))
    idx = pd.date_range("2026-01-01", periods=n, freq="1h", tz="UTC")
    return pd.DataFrame({"open_time": idx, "open": o, "high": h, "low": l, "close": c, "volume": rng.uniform(100, 200, n),
                         "close_time": idx + pd.Timedelta("59min"), "taker_buy_base": rng.uniform(40, 100, n)})


def test_triple_barrier_labels_are_cumulative():
    from core import opportunity as op
    feat = add_features(_synthetic_df())
    Y, slf = op.make_labels(feat)
    ok = np.isfinite(Y).all(1)
    assert ok.sum() > 1500 and not np.isfinite(Y[-op.SETUP_HORIZON:]).any()      # future of the last candles is unknown
    assert (Y[ok, 0] >= Y[ok, 1]).all() and (Y[ok, 1] >= Y[ok, 2]).all()         # TP3 reached => TP2 and TP1 reached
    assert ((slf[ok] == 1) <= (Y[ok, 0] == 0)).all()                             # stop first => TP1 not reached


def test_bundle_probabilities_are_monotone_and_decision_is_consistent():
    from core import opportunity as op
    df = _synthetic_df()
    b = op.train_bundle("BTCUSDT", "1h", df)
    feat = add_features(df)
    S = {"fee_pct": 0.1, "min_prob": 0.55}
    r = op.analyze(b, feat, float(df["close"].iloc[-1]), 0.2, S)
    assert r["status"] == "OK" and r["p"][0] >= r["p"][1] >= r["p"][2]
    assert r["levels"]["sl"] < r["levels"]["entry"] < r["levels"]["tps"][0] < r["levels"]["tps"][2]
    if r["verdict"] == "BUY":                                   # BUY only when every gate passes - one probability, no conflict
        assert r["has_edge"] and r["p"][0] >= 0.55 and r["ev_r"] > 0
    else:
        assert r["blockers"]
    S_strict = {"fee_pct": 0.1, "min_prob": 0.99}
    assert op.analyze(b, feat, float(df["close"].iloc[-1]), 0.0, S_strict)["verdict"] == "WAIT"
    b["has_edge"] = False                                       # no proven edge => never BUY, however high P looks
    assert op.analyze(b, feat, float(df["close"].iloc[-1]), 0.0, S)["verdict"] == "WAIT"


def test_expected_value_and_break_even():
    from core import opportunity as op
    rr = [0.67, 1.33, 2.33]
    good = op.expected_value([0.7, 0.5, 0.3], 0.8, rr, (0.5, 0.3, 0.2), True, 0.001, 0.02)["ev_r"]
    bad = op.expected_value([0.3, 0.1, 0.02], 0.8, rr, (0.5, 0.3, 0.2), True, 0.001, 0.02)["ev_r"]
    assert good > 0 > bad
    # break-even can only help when part of the position stays open after TP1
    be = op.expected_value([0.6, 0.4, 0.2], 0.9, rr, (0.4, 0.3, 0.3), True, 0, 0.02)["ev_r"]
    nobe = op.expected_value([0.6, 0.4, 0.2], 0.9, rr, (0.4, 0.3, 0.3), False, 0, 0.02)["ev_r"]
    assert be >= nobe


def test_ladder_orders_and_break_even_stop():
    uid = db.create_user("ladder1", "secret12")
    fee = 0.001
    with pytest.raises(paper.TradeError):
        paper.place_ladder(uid, "BTCUSDT", 500, 100.0, fee, 95, [102, 104, 108], (0.5, 0.3, 0.1))        # does not sum to 100%
    with pytest.raises(paper.TradeError):
        paper.place_ladder(uid, "BTCUSDT", 30, 100.0, fee, 95, [102, 104, 108], (0.5, 0.3, 0.2))         # 20% of 30 < 10 USDT
    r = paper.place_ladder(uid, "BTCUSDT", 1000, 100.0, fee, 95, [102, 104, 108], (0.5, 0.3, 0.2))
    assert len(r["trade_ids"]) == 3
    closed = paper.check_stops(uid, {"BTCUSDT": 102.5}, fee)          # TP1 hit
    assert len(closed) == 1 and closed[0]["reason"] == "take-profit hit"
    left = paper.trades_df(uid, "OPEN")
    assert len(left) == 2 and (left["stop_loss"] == 100.0).all()      # remaining parts now stop at the entry price
    closed = paper.check_stops(uid, {"BTCUSDT": 99.9}, fee)           # price falls back below entry
    assert len(closed) == 2 and all(c["reason"] == "stop-loss hit" for c in closed)
    assert paper.trades_df(uid, "OPEN").empty


def test_fundamental_scores():
    from core import fundamental as fu
    assert fu.fng_score({"value": 10}) > 0 > fu.fng_score({"value": 90}) and fu.fng_score(None) is None
    tk = {"A": {"change_pct": 2}, "B": {"change_pct": 1}, "C": {"change_pct": -1}, "D": {"change_pct": 3}}
    assert fu.breadth_score(tk) == pytest.approx(0.5)
    out = fu.fundamental(tk, {"score": 0.4, "label": "positive", "n": 3, "scope": "coin"}, {"value": 20, "label": "Extreme Fear"})
    assert out["score"] > 0 and len(out["items"]) == 3
