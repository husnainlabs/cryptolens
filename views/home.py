"""Dashboard home: stats, live chart, trading signal, paper balance, watchlist, market overview, insights, news."""
import time

import plotly.graph_objects as go
import streamlit as st

from core import binance, news, opportunity, paper
from core.binance import BinanceError
from core.charts import candle_chart
from core.config import PAIR_LABEL, PAIRS, TF_SECONDS, TIMEFRAMES
from core.features import add_features
from core.ui import (api_error, avatar_html, coin_icon, esc, fmt_big, fmt_price, is_dark, plot, time_ago)
from views.common import request_nav


def _spark(closes, up, w=110, h=34):
    if closes is None or len(closes) < 3:
        return ""
    lo, hi = min(closes), max(closes)
    rng = (hi - lo) or 1.0
    pts = [(i * w / (len(closes) - 1), h - 3 - (c - lo) / rng * (h - 6)) for i, c in enumerate(closes)]
    line = " ".join("%.1f,%.1f" % p for p in pts)
    area = "0,%d %s %d,%d" % (h, line, w, h)
    col = "var(--up)" if up else "var(--down)"
    return ('<svg class="spark2" width="%d" height="%d" viewBox="0 0 %d %d"><polygon points="%s" fill="%s" opacity=".13"/>'
            '<polyline fill="none" stroke="%s" stroke-width="2" stroke-linejoin="round" points="%s"/></svg>' % (w, h, w, h, area, col, col, line))


def _stat_cards(symbol, t, closes):
    up = t["change_pct"] >= 0
    cls = "cl-up" if up else "cl-down"
    base = symbol[:-4]
    cards = (
        f'<div class="cl-stat"><span style="flex:0 0 auto">{coin_icon(symbol, 46)}</span><div><div class="lb">{PAIR_LABEL[symbol]}</div>'
        f'<div class="vl">{fmt_price(t["last"])}</div><div class="sb {cls}">{"&#9650;" if up else "&#9660;"} {t["change_pct"]:+.2f}% 24h</div></div>{_spark(closes, up)}</div>'
        f'<div class="cl-stat up"><span class="ico" style="background:linear-gradient(135deg,#3be08a,#12a366)">&#8593;</span><div><div class="lb">24h High</div>'
        f'<div class="vl">{fmt_price(t["high"])}</div><div class="sb cl-muted">{base}/USDT</div></div></div>'
        f'<div class="cl-stat down"><span class="ico" style="background:linear-gradient(135deg,#ff7a86,#e0364a)">&#8595;</span><div><div class="lb">24h Low</div>'
        f'<div class="vl">{fmt_price(t["low"])}</div><div class="sb cl-muted">{base}/USDT</div></div></div>'
        f'<div class="cl-stat vol"><span class="ico" style="background:linear-gradient(135deg,#a78bfa,#6d4bd8)">&#9641;</span><div><div class="lb">24h Volume</div>'
        f'<div class="vl">{fmt_big(t["quote_volume"])}</div><div class="sb cl-muted">USDT traded</div></div></div>')
    st.markdown(f'<div class="cl-stats">{cards}</div>', unsafe_allow_html=True)


def _bullets(sig):
    if sig["signal"] in ("BUY", "SELL"):
        want = "bullish" if sig["signal"] == "BUY" else "bearish"
        items = [v["reading"].capitalize() for v in sig["indicators"] if v["bias"] == want][:3]
    else:
        items = [f"Score {sig['score']:.1%}: no clear edge", f"Trend: {sig['trend'].lower()}",
                 "Models agree" if sig["models_agree"] else "Models disagree"]
        if not sig["quality"]["has_edge"]:
            items[0] = "No out-of-sample edge for this pair"
    return items or [f"Trend: {sig['trend'].lower()}"]


def _signal_card(symbol, tf, S, sent=None):
    """Same engine and same probability as the Trade Setup page: one number, no conflicting scores."""
    ck = st.session_state.get("_home_sig")
    if ck and ck["k"] == (symbol, tf) and time.time() - ck["t"] < 45:
        r = ck["r"]
    else:
        with st.spinner(f"Preparing model for {PAIR_LABEL[symbol]} {tf} (first time only)..."):
            r = opportunity.quick(symbol, tf, S, allow_train=True)
        st.session_state["_home_sig"] = {"k": (symbol, tf), "t": time.time(), "r": r}
    if r.get("status") != "OK":
        st.markdown(f'<div class="cl-panel cl-sig wait"><div class="ph"><div class="pt">Trading Signal</div></div>'
                    f'<div class="pr">{esc(r.get("message", "Not available"))}</div></div>', unsafe_allow_html=True)
        return
    kind, lv = r["verdict"].lower(), r["levels"]
    arrow = "&#8593;" if kind == "buy" else "&#8987;"
    why = "".join(f"<li>{esc(x)}</li>" for x in r["reasons"][:2])
    levels = (f'<div class="meta">Buy {fmt_price(lv["entry"])} &middot; SL {fmt_price(lv["sl"])}<br>'
              + " &middot; ".join(f"TP{i + 1} {fmt_price(t)}" for i, t in enumerate(lv["tps"])) + "</div>") if kind == "buy" else ""
    st.markdown(
        f'<div class="cl-panel cl-sig {kind}"><div class="ph" style="flex-direction:column;align-items:flex-start;gap:2px"><div class="pt">Trading Signal</div>'
        f'<div class="cl-muted" style="font-size:.78rem">{PAIR_LABEL[symbol]} &middot; {tf}</div></div>'
        f'<div class="row"><span class="arrow">{arrow}</span><div><div class="word">{r["verdict"]}</div>'
        f'<div class="pr">Success probability (TP1): {r["p"][0]:.0%}<br>Expected value {r["ev_r"]:+.2f} R</div></div></div>{levels}<ul>{why}</ul>'
        f'<div class="meta">Candle {esc(r["candle"].replace("T", " "))} UTC. Calibrated estimate, not a guarantee.</div></div>', unsafe_allow_html=True)
    if st.button("Scan all coins and timeframes", key="home_setup", use_container_width=True):
        request_nav("Trade Setup")


def _paper_card(user, tickers, symbol):
    eq = paper.equity(user["id"], {s: tickers[s]["last"] for s in PAIRS})
    chg = (eq["equity"] / eq["initial"] - 1) * 100 if eq["initial"] else 0.0
    cls = "cl-up" if chg >= 0 else "cl-down"
    st.markdown(f'<div class="cl-panel cl-bal"><div class="ph"><div class="pt">Paper Trading</div></div><div class="lbl">Virtual Balance (USDT)</div>'
                f'<div class="amt">{eq["equity"]:,.2f}<span class="chg {cls}">{chg:+.2f}%</span></div></div>', unsafe_allow_html=True)
    b1, b2 = st.columns(2)
    if b1.button("Buy", key="home_buy", type="primary", use_container_width=True):
        request_nav("Paper Trading", man_symbol=symbol, man_side="BUY")
    if b2.button("Sell", key="home_sell", use_container_width=True):
        request_nav("Paper Trading", man_symbol=symbol, man_side="SELL")


def _watchlist(tickers, selected):
    rows = []
    for s in PAIRS:
        t = tickers[s]
        up = t["change_pct"] >= 0
        rows.append(f'<div class="r{" sel" if s == selected else ""}">{coin_icon(s, 32)}<div class="m"><span class="s">{s[:-4]}</span>'
                    f'<span class="p">{fmt_price(t["last"])}</span></div><span class="cl-pill {"up" if up else "down"}">{"&#9650;" if up else "&#9660;"} {t["change_pct"]:+.2f}%</span></div>')
    st.markdown(f'<div class="cl-panel"><div class="ph"><div class="pt">Watchlist <small>({len(PAIRS)} Coins)</small></div></div>'
                f'<div class="cl-wl">{"".join(rows)}</div></div>', unsafe_allow_html=True)


def _overview(_unused=None):
    st.markdown('<span class="cl-m-over"></span><div class="cl-sect">Market Overview</div>', unsafe_allow_html=True)
    st.radio("Sort", ["Top Coins", "Gainers", "Losers"], horizontal=True, key="mo_mode", label_visibility="collapsed")
    st.fragment(run_every=_live_every())(_overview_table)()
    a, b = st.columns([2, 1])
    a.markdown('<span class="cl-m-btns"></span>', unsafe_allow_html=True)
    pick = a.selectbox("Trade a coin", PAIRS, format_func=PAIR_LABEL.get, key="mo_pick", label_visibility="collapsed")
    if b.button("Trade in paper account", key="mo_trade", type="primary", use_container_width=True):
        request_nav("Paper Trading", man_symbol=pick, man_side="BUY")


def _overview_table():
    try:
        tickers = binance.get_tickers(PAIRS, ttl=3)
    except BinanceError:
        return
    mode = st.session_state.get("mo_mode", "Top Coins")
    order = sorted(PAIRS, key=lambda s: (-tickers[s]["quote_volume"] if mode == "Top Coins" else
                                         -tickers[s]["change_pct"] if mode == "Gainers" else tickers[s]["change_pct"]))
    rows = ""
    for i, s in enumerate(order, 1):
        t = tickers[s]
        up = t["change_pct"] >= 0
        rows += (f'<tr><td class="cl-muted">{i}</td><td><span style="display:inline-flex;align-items:center;gap:7px">{coin_icon(s, 24)}<b>{s[:-4]}</b></span></td>'
                 f'<td class="c"><b>{fmt_price(t["last"])}</b></td><td class="c"><span class="{"cl-up" if up else "cl-down"}"><b>{"&#9650;" if up else "&#9660;"} {t["change_pct"]:+.2f}%</b></span></td>'
                 f'<td class="c">{fmt_big(t["quote_volume"])}</td>'
                 f'<td class="c"><span class="cl-up">{fmt_price(t["high"])}</span><br><span class="cl-down">{fmt_price(t["low"])}</span></td></tr>')
    st.markdown('<div class="cl-table-wrap"><table class="cl-table cl-compact"><thead><tr><th>#</th><th>Coin</th><th class="c">Price</th><th class="c">24h</th>'
                f'<th class="c">Volume (USDT)</th><th class="c">24h High / Low</th></tr></thead><tbody>{rows}</tbody></table></div>', unsafe_allow_html=True)


def _insights(dark):
    scan = st.session_state.get("opp_scan")
    st.markdown('<div class="cl-sect">Market Insights</div>', unsafe_allow_html=True)
    if not scan:
        st.markdown('<div class="cl-panel cl-muted">No scan yet. Trade Setup checks all 35 coin/timeframe combinations and shows how many are BUY or WAIT.</div>', unsafe_allow_html=True)
        if st.button("Open Trade Setup scanner", key="home_scan", type="primary"):
            request_nav("Trade Setup")
        return
    rows = [r for r in scan["results"].values() if r.get("status") == "OK"]
    n = len(rows)
    cnt = {k: sum(1 for r in rows if r["verdict"] == k) for k in ("BUY", "WAIT")}
    cols = {"BUY": "#2dd47a" if dark else "#12a366", "SELL": "#ff4d5e" if dark else "#e0364a", "WAIT": "#ffb020"}
    fig = go.Figure(go.Pie(labels=list(cnt), values=list(cnt.values()), hole=0.72, sort=False, marker=dict(colors=[cols[k] for k in cnt]),
                           textinfo="none", hovertemplate="%{label}: %{value}<extra></extra>"))
    pct = cnt["BUY"] / n * 100 if n else 0
    fig.update_layout(height=190, margin=dict(l=0, r=0, t=0, b=0), paper_bgcolor="rgba(0,0,0,0)", plot_bgcolor="rgba(0,0,0,0)", showlegend=False,
                      annotations=[dict(text=f"<b>{pct:.0f}%</b><br><span style='font-size:11px'>Buy signals</span>", showarrow=False, font=dict(size=22))])
    a, b = st.columns([1, 1])
    with a:
        plot(fig, key="home_donut")
    with b:
        leg = "".join(f'<div><i style="background:{cols[k]}"></i>{k} <span class="cl-muted">{cnt[k]} of {n} ({cnt[k] / n:.0%})</span></div>' for k in cnt) if n else ""
        st.markdown(f'<div class="cl-legend">{leg}</div>', unsafe_allow_html=True)
    st.caption("From your latest Trade Setup scan.")


def _news_panel():
    try:
        nw = news.fetch_news()
    except Exception:
        nw = {"articles": [], "errors": ["feeds"]}
    st.markdown('<div class="cl-sect">Latest News</div>', unsafe_allow_html=True)
    if not nw["articles"]:
        st.markdown('<div class="cl-panel cl-muted">News feeds could not be loaded right now, so no headlines or sentiment are shown.</div>', unsafe_allow_html=True)
        return
    rows = ""
    for a in nw["articles"][:4]:
        col = "var(--up)" if a["score"] > 0.15 else "var(--down)" if a["score"] < -0.15 else "var(--muted)"
        rows += (f'<div class="n"><span class="dot" style="background:{col}"></span><div><a href="{esc(a["link"])}" target="_blank" rel="noopener">{esc(a["title"])}</a>'
                 f'<div class="m">{esc(a["source"])} &middot; {time_ago(a["time"])}</div></div></div>')
    st.markdown(f'<div class="cl-panel cl-news">{rows}</div>', unsafe_allow_html=True)


def _live_every():
    """Interval for the price-only fragments (None = off). Set from Settings -> refresh interval."""
    secs = int(st.session_state.get("_live_secs", 0))
    return max(secs, 5) if secs > 0 else None


def _stats_live():
    """Price cards only (HTML, no widgets, no chart): the only part that refreshes every few seconds."""
    symbol, tf = st.session_state["home_pair"], st.session_state["home_tf"]
    try:
        tickers = binance.get_tickers(PAIRS, ttl=3)
        df, _ = binance.get_klines(symbol, tf, 600, ttl=4)
    except BinanceError as e:
        api_error(str(e))
        return
    _stat_cards(symbol, tickers[symbol], df["close"].tail(48).tolist())


def _watch_live():
    try:
        tickers = binance.get_tickers(PAIRS, ttl=3)
    except BinanceError:
        return
    _watchlist(tickers, st.session_state["home_pair"])


def _chart_body(dark):
    """Chart. Redraws only on Refresh / when 'Auto-update chart' is on (zoom + pan are kept either way)."""
    symbol, tf = st.session_state["home_pair"], st.session_state["home_tf"]
    try:
        tickers = binance.get_tickers([symbol], ttl=3)
        df, rep = binance.get_klines(symbol, tf, 600, ttl=4)
    except BinanceError as e:
        api_error(str(e))
        return
    ov, pn = st.session_state["home_overlays"], st.session_state["home_panels"]
    feat = add_features(df)
    fig = candle_chart(feat.tail(120), ov, pn, dark, height=470 if pn else 400, last_price=tickers[symbol]["last"],
                       step_seconds=TF_SECONDS[tf], uirev=f"home-{symbol}-{tf}")
    plot(fig, key=f"home_chart_{symbol}_{tf}")
    st.button("Refresh chart", key="home_chart_refresh")
    st.caption(f"Live from Binance public API ({binance.STATUS['host'] or 'public'}). Drag to pan, scroll to zoom; the shaded last candle is still forming. "
               f"Chart updated {time.strftime('%H:%M:%S')}.")


def render(user, S, query=None):
    st.session_state.setdefault("home_pair", S["default_pair"])
    st.session_state.setdefault("home_tf", S["default_tf"])
    st.session_state.setdefault("home_overlays", ["Bollinger Bands"])
    st.session_state.setdefault("home_panels", ["RSI"])
    st.session_state.setdefault("home_chart_live", False)
    dark = is_dark(S["theme"])
    secs = int(S["refresh_secs"])
    st.session_state["_live_secs"] = secs          # prices refresh on this interval; the chart does not (unless toggled)
    symbol, tf = st.session_state["home_pair"], st.session_state["home_tf"]

    st.fragment(run_every=_live_every())(_stats_live)()

    left, right = st.columns([3, 1.7])
    mid = right                     # signal, paper account and watchlist stack in one wide column (no cramped text)
    with left:
        st.markdown('<span class="cl-m-chart"></span><div class="cl-panel" style="margin-bottom:6px;padding-bottom:6px"><div class="ph" style="margin:0"><div class="pt">'
                    f'{coin_icon(symbol, 28)} Live Chart <small>{PAIR_LABEL[symbol]} &middot; {tf}</small></div>'
                    '<span class="cl-live"><i></i>LIVE</span></div></div>', unsafe_allow_html=True)
        c1, c2, c3 = st.columns([1.25, 2.6, 1])
        c1.selectbox("Pair", PAIRS, format_func=PAIR_LABEL.get, key="home_pair", label_visibility="collapsed")
        c2.radio("Timeframe", TIMEFRAMES, horizontal=True, key="home_tf", label_visibility="collapsed")
        with c3.popover("Indicators"):
            st.multiselect("Overlays", ["Bollinger Bands", "SMA 20", "SMA 50", "EMA 12", "EMA 26"], key="home_overlays")
            st.multiselect("Panels", ["RSI", "MACD"], key="home_panels")
            st.toggle("Auto-update chart", key="home_chart_live", help="Off by default so the chart stays calm while you study it.")
        ov, pn = st.session_state["home_overlays"], st.session_state["home_panels"]
        chips = ""
        if "Bollinger Bands" in ov:
            chips += '<span><i style="background:#ff9a3d"></i>Bollinger Bands (20, 2)</span>'
        for nme, col in (("SMA 20", "#ffd166"), ("SMA 50", "#a78bfa"), ("EMA 12", "#38bdf8"), ("EMA 26", "#f472b6")):
            if nme in ov:
                chips += f'<span><i style="background:{col}"></i>{nme}</span>'
        for nme in pn:
            chips += f'<span><i style="background:#ff6a1a"></i>{nme}{" (14)" if nme == "RSI" else ""}</span>'
        st.markdown(f'<div class="cl-chips">{chips}</div>', unsafe_allow_html=True)
        chart_every = max(secs, 20) if (secs > 0 and st.session_state["home_chart_live"]) else (20 if st.session_state["home_chart_live"] else None)
        st.fragment(run_every=chart_every)(_chart_body)(dark)
    with mid:
        sent = None
        try:
            sent = news.sentiment_for(symbol)
        except Exception:
            pass
        _signal_card(symbol, tf, S, sent)
        try:
            tickers = binance.get_tickers(PAIRS, ttl=3)
            _paper_card(user, tickers, symbol)
        except BinanceError:
            pass
    with right:
        st.fragment(run_every=_live_every())(_watch_live)()

    st.markdown('<div class="cl-strip">'
                '<div class="cl-tile"><span class="i">&#128200;</span><div><b>Advanced Analytics</b><span>Model comparison, backtests</span></div></div>'
                '<div class="cl-tile"><span class="i">&#9889;</span><div><b>Real-Time Data</b><span>Live Binance market feed</span></div></div>'
                '<div class="cl-tile"><span class="i">&#129513;</span><div><b>Multiple Indicators</b><span>Bollinger Bands, RSI, MACD &amp; more</span></div></div></div>',
                unsafe_allow_html=True)
    st.markdown('<div style="height:14px"></div>', unsafe_allow_html=True)
    a, b, c = st.columns([2.9, 1.35, 1.45])
    with a:
        _overview(None)
    with b:
        _insights(dark)
    with c:
        _news_panel()
