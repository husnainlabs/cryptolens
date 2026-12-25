"""Fundamental / market-context inputs for the Trade Setup engine.

Three real, free sources - nothing is invented:
  * news sentiment    (core.news, public RSS feeds)
  * Fear & Greed index (alternative.me public API, cached 1 h)
  * market breadth     (how many of the tracked coins are up in the last 24 h, from Binance tickers)
Each returns a score in [-1, +1] (positive = supportive for BUY) or None when the data is unavailable.
"""
import threading
import time

import requests

FNG_URL = "https://api.alternative.me/fng/?limit=2"
_cache = {"t": 0.0, "val": None, "ttl": 0}
_lock = threading.Lock()


def fear_greed(ttl: float = 3600):
    """{'value': 0-100, 'label': str, 'yesterday': int|None} or None if unreachable."""
    with _lock:
        if time.time() - _cache["t"] < _cache["ttl"]:
            return _cache["val"]
    val = None
    try:
        r = requests.get(FNG_URL, timeout=6, headers={"User-Agent": "CryptoLens"})
        r.raise_for_status()
        data = r.json()["data"]
        val = {"value": int(data[0]["value"]), "label": data[0]["value_classification"],
               "yesterday": int(data[1]["value"]) if len(data) > 1 else None}
    except Exception:
        val = None
    with _lock:
        _cache.update(t=time.time(), val=val, ttl=ttl if val else 120)
    return val


def fng_score(fng):
    """Contrarian reading: extreme fear is historically a better time to buy, extreme greed a worse one."""
    if not fng:
        return None
    v = fng["value"]
    if v <= 25:
        return 0.5
    if v <= 40:
        return 0.2
    if v >= 75:
        return -0.5
    if v >= 60:
        return -0.2
    return 0.0


def breadth(tickers: dict):
    """(share of coins up in 24h, average 24h change %) or None."""
    if not tickers:
        return None
    ch = [t["change_pct"] for t in tickers.values()]
    return sum(c > 0 for c in ch) / len(ch), sum(ch) / len(ch)


def breadth_score(tickers: dict):
    b = breadth(tickers)
    if b is None:
        return None
    return max(-1.0, min(1.0, (b[0] - 0.5) * 2))


def fundamental(tickers: dict, sentiment, fng) -> dict:
    """Combine the three inputs. Returns {'score': float|None, 'items': [...]}."""
    parts, items = [], []        # parts: (score, weight)
    if sentiment:
        s = max(-1.0, min(1.0, sentiment["score"] * 1.5))
        parts.append((s, 0.4))
        items.append({"name": "News sentiment", "value": f"{sentiment['score']:+.2f}",
                      "reading": f"{sentiment['label']} ({sentiment['n']} {sentiment['scope']} headlines)",
                      "bias": "bullish" if s > 0.15 else "bearish" if s < -0.15 else "neutral"})
    else:
        items.append({"name": "News sentiment", "value": "-", "reading": "not available", "bias": "neutral"})
    fs = fng_score(fng)
    if fs is not None:
        parts.append((fs, 0.3))
        items.append({"name": "Fear & Greed index", "value": str(fng["value"]),
                      "reading": f"{fng['label']} (contrarian view)",
                      "bias": "bullish" if fs > 0.1 else "bearish" if fs < -0.1 else "neutral"})
    else:
        items.append({"name": "Fear & Greed index", "value": "-", "reading": "not available", "bias": "neutral"})
    bs, b = breadth_score(tickers), breadth(tickers)
    if bs is not None:
        parts.append((bs, 0.3))
        items.append({"name": "Market breadth (24h)", "value": f"{b[0]:.0%} of coins up",
                      "reading": f"average move {b[1]:+.2f}%",
                      "bias": "bullish" if bs > 0.2 else "bearish" if bs < -0.2 else "neutral"})
    if not parts:
        return {"score": None, "items": items}
    w = sum(x[1] for x in parts)
    return {"score": sum(s * wt for s, wt in parts) / w, "items": items}
