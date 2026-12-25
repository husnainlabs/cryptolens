"""Opportunity engine: ONE model, ONE probability.

For every (coin, timeframe) the model answers a single question - the same one the trade plan is built on:

    "If I BUY at the close of this candle with SL = 1.5 ATR and TP1/TP2/TP3 = 1 / 2 / 3.5 ATR,
     which target is reached before the stop-loss within the next N candles?"

Data-science recipe (all standard):
  * triple-barrier labels (TP1, TP2, TP3 hit before SL within N candles; stop checked first when both fall in one candle)
  * Logistic Regression + Random Forest ensemble per target, trained on the oldest 65% of the history
  * Platt calibration on the next 15%  -> a "70%" really means about 70%
  * untouched final 20% as out-of-sample test (purged by N candles so labels cannot leak) -> AUC, Brier skill, reliability table
  * decision = calibrated P(TP1) >= threshold AND expected value (after fees) > 0 AND the model shows an out-of-sample edge
News / Fear & Greed have no history to train on, so they only nudge the probability by at most +-5 points (shown separately).
"""
import threading
import time
from concurrent.futures import ThreadPoolExecutor

import joblib
import numpy as np
import pandas as pd
from sklearn.ensemble import RandomForestClassifier
from sklearn.linear_model import LogisticRegression
from sklearn.metrics import roc_auc_score
from sklearn.pipeline import Pipeline
from sklearn.preprocessing import StandardScaler

from . import binance
from .config import MODEL_DIR, SETUP_HORIZON, SETUP_SL_ATR, SETUP_TP_ATR
from .features import FEATURE_COLS, add_features

MIN_ROWS = 600
FUND_MAX_ADJ = 0.05           # news / fear&greed can move a probability by at most 5 points
DEFAULT_ALLOC = (0.5, 0.3, 0.2)
EXIT_PROB = 0.40              # held coin: P(TP1) below this -> exit alert
FEE_TP1_MULT = 3.0            # TP1 distance must be >= 3x the round-trip fee
_locks: dict = {}


class NotEnoughData(Exception):
    pass


# ------------------------------------------------------------------ labels
def make_labels(feat: pd.DataFrame, horizon: int = SETUP_HORIZON):
    """Y[i, k] = 1 if TP(k+1) is reached before the stop within `horizon` candles after candle i.
    slf[i] = 1 if the stop was hit before TP1. The last `horizon` rows have no label (future unknown)."""
    c, h, l, a = (feat[x].to_numpy(float) for x in ("close", "high", "low", "atr_14"))
    n = len(c)
    Y = np.full((n, len(SETUP_TP_ATR)), np.nan)
    slf = np.full(n, np.nan)
    for i in range(n - horizon):
        if not np.isfinite(a[i]) or a[i] <= 0:
            continue
        sl, best, stopped = c[i] - SETUP_SL_ATR * a[i], -np.inf, False
        for j in range(i + 1, i + 1 + horizon):
            if l[j] <= sl:
                stopped = True
                break
            if h[j] > best:
                best = h[j]
        for k, m in enumerate(SETUP_TP_ATR):
            Y[i, k] = float(best >= c[i] + m * a[i])
        slf[i] = float(stopped and Y[i, 0] == 0)
    return Y, slf


# ------------------------------------------------------------------ training
def _models(seed=42):
    return [Pipeline([("s", StandardScaler()), ("c", LogisticRegression(max_iter=1000, C=0.5))]),
            Pipeline([("c", RandomForestClassifier(n_estimators=100, max_depth=5, min_samples_leaf=15,
                                                   max_features="sqrt", n_jobs=1, random_state=seed))])]


def _logit(p):
    p = np.clip(p, 0.02, 0.98)
    return np.log(p / (1 - p)).reshape(-1, 1)


def _raw(models, X):
    return np.mean([m.predict_proba(X)[:, 1] for m in models], axis=0)


def _apply(t, X):
    if "const" in t:
        return np.full(len(X), t["const"])
    z = _logit(_raw(t["models"], X))
    return 1 / (1 + np.exp(-(t["a"] * z[:, 0] + t["b"])))


def _fit_target(Xtr, ytr, Xca, yca, Xte, yte, seed):
    base = float(ytr.mean())
    if ytr.min() == ytr.max():
        t = {"const": base}
    else:
        models = _models(seed)
        for m in models:
            m.fit(Xtr, ytr)
        a, b = 1.0, 0.0
        if len(yca) >= 50 and yca.min() != yca.max():
            cal = LogisticRegression(C=100.0).fit(_logit(_raw(models, Xca)), yca)
            a, b = float(cal.coef_[0, 0]), float(cal.intercept_[0])
        t = {"models": models, "a": a, "b": b}
    p = _apply(t, Xte)
    both = len(yte) >= 30 and yte.min() != yte.max()
    brier = float(np.mean((p - yte) ** 2))
    brier_base = float(np.mean((base - yte) ** 2))
    edges = [0, 0.45, 0.55, 0.65, 1.01]
    bins = []
    for lo, hi in zip(edges[:-1], edges[1:]):
        m = (p >= lo) & (p < hi)
        bins.append({"range": f"{lo:.0%}-{min(hi, 1):.0%}", "n": int(m.sum()),
                     "predicted": float(p[m].mean()) if m.any() else None, "actual": float(yte[m].mean()) if m.any() else None})
    t["metrics"] = {"auc": float(roc_auc_score(yte, p)) if both else None, "brier": brier, "brier_base": brier_base,
                    "brier_skill": 1 - brier / brier_base if brier_base > 0 else 0.0, "test_n": int(len(yte)),
                    "test_rate": float(yte.mean()), "bins": bins}
    return t


def train_bundle(symbol: str, interval: str, closed_df: pd.DataFrame, horizon: int = SETUP_HORIZON, seed: int = 42) -> dict:
    feat = add_features(closed_df)
    Y, slf = make_labels(feat, horizon)
    X = feat[FEATURE_COLS].to_numpy(float)
    idx = np.where(np.isfinite(X).all(1) & np.isfinite(Y).all(1))[0]
    if len(idx) < MIN_ROWS:
        raise NotEnoughData(f"Only {len(idx)} usable candles (need {MIN_ROWS}).")
    X, Y, slf = X[idx], Y[idx], slf[idx]
    n = len(idx)
    a, b = int(n * 0.65), int(n * 0.80)
    tr, ca, te = slice(0, a), slice(a + horizon, b), slice(b + horizon, n)     # purged: labels look `horizon` candles ahead
    targets = [_fit_target(X[tr], Y[tr, k], X[ca], Y[ca, k], X[te], Y[te, k], seed) for k in range(Y.shape[1])]
    non_tp1 = Y[:, 0] == 0
    w_sl = float(slf[non_tp1].mean()) if non_tp1.any() else 0.5
    m0 = targets[0]["metrics"]
    has_edge = bool(m0["auc"] is not None and m0["auc"] >= 0.52 and m0["brier_skill"] > 0)
    return {"symbol": symbol, "interval": interval, "trained_at": time.time(), "n_rows": int(n), "horizon": horizon,
            "targets": targets, "base": [float(Y[:, k].mean()) for k in range(Y.shape[1])], "w_sl": w_sl, "has_edge": has_edge}


def _path(symbol, interval):
    return MODEL_DIR / f"opp_{symbol}_{interval}.joblib"


def get_bundle(symbol, interval, closed_df, retrain_hours=12, force=False, allow_train=True):
    lock = _locks.setdefault((symbol, interval), threading.Lock())
    with lock:
        p = _path(symbol, interval)
        if p.exists() and not force:
            try:
                b = joblib.load(p)
                if (time.time() - b["trained_at"]) / 3600 < retrain_hours or not allow_train:
                    return b
            except Exception:
                pass
        if not allow_train:
            return None
        b = train_bundle(symbol, interval, closed_df)
        MODEL_DIR.mkdir(parents=True, exist_ok=True)
        joblib.dump(b, p, compress=3)
        return b


def predict(bundle: dict, x: np.ndarray) -> list:
    X = np.asarray(x, float).reshape(1, -1)
    p = [float(_apply(t, X)[0]) for t in bundle["targets"]]
    for k in range(1, len(p)):
        p[k] = min(p[k], p[k - 1])          # reaching TP2 implies reaching TP1
    return p


# ------------------------------------------------------------------ levels + expected value
def build_levels(entry: float, atr: float) -> dict:
    risk = SETUP_SL_ATR * atr
    return {"entry": entry, "sl": entry - risk, "tps": [entry + m * atr for m in SETUP_TP_ATR],
            "rr": [m / SETUP_SL_ATR for m in SETUP_TP_ATR], "sl_pct": risk / entry}


def expected_value(p, w_sl, rr, alloc, be, fee_rate, sl_pct) -> dict:
    """Expected profit of the whole position in R (1R = the amount lost if the stop-loss is hit), after fees.
    alloc = share of the position closed at TP1/TP2/TP3 (sums to 1). be = stop moves to entry after TP1."""
    p = list(p) + [0.0]
    p_sl = (1 - p[0]) * w_sl                          # stopped out before TP1
    ev, cum = -p_sl * 1.0, 0.0
    for k in range(len(rr)):
        cum += alloc[k] * rr[k]
        rem = max(0.0, 1 - sum(alloc[:k + 1]))
        tail = 0.0 if be else -w_sl * rem             # leftover size: break-even exit, or exposed to the stop-loss
        ev += (p[k] - p[k + 1]) * (cum + tail)
    fee_r = 2 * fee_rate / sl_pct
    return {"ev_r": ev - fee_r, "p_sl": p_sl, "fee_r": fee_r}


# ------------------------------------------------------------------ analysis of one combination
def analyze(bundle: dict, feat: pd.DataFrame, live_price: float, fund_score, S: dict) -> dict:
    last = feat.iloc[-1]
    x = last[FEATURE_COLS].to_numpy(float)
    if not np.isfinite(x).all() or not np.isfinite(last["atr_14"]) or last["atr_14"] <= 0:
        return {"status": "NO_DATA", "message": "Latest candle has incomplete indicators."}
    p_raw = predict(bundle, x)
    adj = FUND_MAX_ADJ * float(fund_score) if fund_score is not None else 0.0
    p = [float(min(0.95, max(0.02, v + adj))) for v in p_raw]
    for k in range(1, len(p)):
        p[k] = min(p[k], p[k - 1])
    lv = build_levels(float(live_price), float(last["atr_14"]))
    fee = float(S["fee_pct"]) / 100
    ev = expected_value(p, bundle["w_sl"], lv["rr"], DEFAULT_ALLOC, True, fee, lv["sl_pct"])
    min_prob = float(S.get("min_prob", 0.55))
    m0 = bundle["targets"][0]["metrics"]
    reasons, blockers = [], []
    if not bundle["has_edge"]:
        blockers.append(f"the model shows no proven out-of-sample edge here (AUC {m0['auc']:.2f})" if m0["auc"] is not None
                        else "the model has no usable out-of-sample test here")
    if p[0] < min_prob:
        blockers.append(f"P(TP1) {p[0]:.0%} is below your minimum {min_prob:.0%}")
    if ev["ev_r"] <= 0:
        blockers.append(f"expected value is not positive ({ev['ev_r']:+.2f} R after fees)")
    if lv["tps"][0] / lv["entry"] - 1 < FEE_TP1_MULT * 2 * fee:
        blockers.append("TP1 is too close to the entry compared with trading fees")
    verdict = "WAIT" if blockers else "BUY"
    if verdict == "BUY":
        reasons.append(f"Calibrated P(TP1 before SL) {p[0]:.0%} with positive expected value ({ev['ev_r']:+.2f} R).")
        reasons.append(f"Out-of-sample test: AUC {m0['auc']:.2f}, Brier skill {m0['brier_skill']:+.1%} on {m0['test_n']} unseen candles.")
    else:
        reasons = [b[0].upper() + b[1:] + "." for b in blockers]
    return {"status": "OK", "symbol": bundle["symbol"], "interval": bundle["interval"], "verdict": verdict, "p_raw": p_raw, "p": p,
            "fund_adj": adj, "levels": lv, "atr": float(last["atr_14"]), "ev_r": ev["ev_r"], "p_sl": ev["p_sl"], "fee_r": ev["fee_r"],
            "w_sl": bundle["w_sl"], "has_edge": bundle["has_edge"], "metrics": bundle["targets"][0]["metrics"], "base": bundle["base"],
            "reasons": reasons, "blockers": blockers, "candle": str(last.get("close_time", ""))[:16], "trained_at": bundle["trained_at"]}


# ------------------------------------------------------------------ scanning
def _closed(symbol, tf, n):
    df, _ = binance.get_klines(symbol, tf, n, ttl=30)
    return binance.closed_only(df)


def scan(symbols, tfs, S, tickers, fund_by_symbol, progress=None, retrain=False) -> dict:
    """Analyse every (symbol, timeframe). Returns {(symbol, tf): result dict}."""
    combos = [(s, t) for s in symbols for t in tfs]
    n_hist = max(int(S.get("history_candles", 3000)), 1500)
    data = {}
    with ThreadPoolExecutor(max_workers=6) as ex:
        futs = {c: ex.submit(_closed, c[0], c[1], n_hist) for c in combos}
        for c, f in futs.items():
            try:
                data[c] = f.result()
            except Exception as e:                       # network problem for one combo must not stop the scan
                data[c] = e
    out = {}
    for i, (s, t) in enumerate(combos):
        if progress:
            progress(i, len(combos), f"{s[:-4]}/USDT {t}")
        d = data[(s, t)]
        if isinstance(d, Exception):
            out[(s, t)] = {"status": "ERROR", "symbol": s, "interval": t, "message": str(d)}
            continue
        try:
            b = get_bundle(s, t, d, retrain_hours=float(S.get("retrain_hours", 12)), force=retrain)
            res = analyze(b, add_features(d), float(tickers[s]["last"]), fund_by_symbol.get(s), S)
            res.update(symbol=s, interval=t)
        except NotEnoughData as e:
            res = {"status": "NO_DATA", "symbol": s, "interval": t, "message": str(e)}
        except Exception as e:
            res = {"status": "ERROR", "symbol": s, "interval": t, "message": f"{type(e).__name__}: {e}"}
        out[(s, t)] = res
    if progress:
        progress(len(combos), len(combos), "done")
    return out


def rank(results: dict) -> list:
    """BUY opportunities, best first (highest expected value)."""
    ok = [r for r in results.values() if r.get("status") == "OK" and r["verdict"] == "BUY"]
    return sorted(ok, key=lambda r: (r["ev_r"], r["p"][0]), reverse=True)


def exit_alerts(results: dict, open_df: pd.DataFrame) -> list:
    """Spot 'SELL': only for coins you hold. Alert when the same model now gives the trade's coin/timeframe a low P(TP1)."""
    out = []
    if open_df is None or open_df.empty:
        return out
    for _, t in open_df[open_df["side"] == "LONG"].iterrows():
        r = results.get((t["symbol"], t["timeframe"]))
        if r and r.get("status") == "OK" and r["p"][0] < EXIT_PROB:
            out.append({"symbol": t["symbol"], "interval": t["timeframe"], "p1": r["p"][0], "trade_id": int(t["id"])})
    return out


def quick(symbol, tf, S, allow_train=True) -> dict:
    """Single-combination analysis (used by the Dashboard signal card)."""
    from . import fundamental, news
    try:
        tickers = binance.get_tickers([symbol], ttl=5)
        d = _closed(symbol, tf, max(int(S.get("history_candles", 3000)), 1500))
        b = get_bundle(symbol, tf, d, retrain_hours=float(S.get("retrain_hours", 12)), allow_train=allow_train)
        if b is None:
            return {"status": "NO_MODEL", "message": "No model trained yet for this pair/timeframe."}
        try:
            sent = news.sentiment_for(symbol)
        except Exception:
            sent = None
        fs = fundamental.fundamental(tickers, sent, fundamental.fear_greed())["score"]
        return analyze(b, add_features(d), float(tickers[symbol]["last"]), fs, S)
    except NotEnoughData as e:
        return {"status": "NO_DATA", "message": str(e)}
    except binance.BinanceError as e:
        return {"status": "ERROR", "message": str(e)}
