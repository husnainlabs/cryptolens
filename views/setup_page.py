"""Trade Setup: scan 7 coins x 5 timeframes, pick the best spot opportunity, trade it on virtual funds with partial exits.

One model, one probability: P(TP1/TP2/TP3 reached before the stop-loss) comes from the same calibrated model that decides BUY / WAIT.
"""
import time

import pandas as pd
import streamlit as st

from core import binance, fundamental, news, paper
from core import opportunity as op
from core.binance import BinanceError
from core.config import MIN_ORDER_USDT, PAIR_LABEL, PAIRS, TIMEFRAMES
from core.ui import api_error, card, esc, fmt_price, show_table
from views.common import goto

PRESETS = {"50 / 30 / 20": (50, 30, 20), "100 / 0 / 0": (100, 0, 0), "40 / 30 / 30": (40, 30, 30), "34 / 33 / 33": (34, 33, 33)}


def _pr(x):
    return "n/a" if x is None else f"{x:.0%}"


def _run_scan(S, symbols, tfs, retrain):
    bar = st.progress(0.0, text="Preparing scan...")
    try:
        tickers = binance.get_tickers(PAIRS, ttl=3)
    except BinanceError as e:
        bar.empty()
        api_error(str(e))
        return
    fng = fundamental.fear_greed()
    fund = {}
    for s in symbols:
        try:
            sent = news.sentiment_for(s)
        except Exception:
            sent = None
        fund[s] = fundamental.fundamental(tickers, sent, fng)
    res = op.scan(symbols, tfs, S, tickers, {s: v["score"] for s, v in fund.items()},
                  progress=lambda i, n, lab: bar.progress(min(i / n, 1.0), text=f"Analysing {lab} ({i}/{n})"), retrain=retrain)
    bar.empty()
    st.session_state["opp_scan"] = {"time": time.time(), "results": res, "fund": fund, "symbols": symbols, "tfs": tfs}
    st.session_state.pop("setup_exec", None)


def _matrix(scan, S):
    res, tfs, minp = scan["results"], scan["tfs"], float(S.get("min_prob", 0.55))
    head = "".join(f'<th class="c">{t}</th>' for t in tfs)
    rows = ""
    for s in scan["symbols"]:
        cells = ""
        for t in tfs:
            r = res.get((s, t), {})
            if r.get("status") != "OK":
                cells += '<td class="c cl-muted">-</td>'
            elif r["verdict"] == "BUY":
                cells += (f'<td class="c" style="background:rgba(34,197,94,.20)"><b class="cl-up">BUY {r["p"][0]:.0%}</b>'
                          f'<br><span style="font-size:.7rem">EV {r["ev_r"]:+.2f}R</span></td>')
            else:
                cells += (f'<td class="c" style="opacity:.75">WAIT<br><span class="cl-muted" style="font-size:.7rem">{r["p"][0]:.0%}'
                          f'{"" if r["has_edge"] else " &middot; no edge"}</span></td>')
        rows += f'<tr><td><b>{s[:-4]}</b></td>{cells}</tr>'
    st.markdown('<div class="cl-table-wrap"><table class="cl-table cl-compact"><thead><tr><th>Coin</th>' + head + f'</tr></thead><tbody>{rows}</tbody></table></div>'
                f'<div class="cl-muted" style="font-size:.74rem;margin-top:4px">Each cell = that timeframe judged on its own: verdict and calibrated P(TP1 before SL). '
                f'BUY needs P &ge; {minp:.0%}, positive expected value (EV, after fees) and a proven out-of-sample edge.</div>', unsafe_allow_html=True)


def _hero(r, S):
    kind = r["verdict"].lower()
    p1 = r["p"][0]
    arrow = "&#8593;" if kind == "buy" else "&#8987;"
    m = r["metrics"]
    adj = f' &middot; model {r["p_raw"][0]:.0%} {r["fund_adj"] * 100:+.0f} pts news/market' if abs(r["fund_adj"]) >= 0.005 else ""
    st.markdown(
        f'<div class="cl-panel cl-sig {kind}"><div class="row"><span class="arrow">{arrow}</span><div>'
        f'<div class="pr" style="margin:0">{esc(PAIR_LABEL[r["symbol"]])} &middot; {esc(r["interval"])} &middot; spot</div>'
        f'<div class="word">{r["verdict"]}</div></div>'
        f'<div style="margin-left:auto;text-align:right"><div class="cl-muted" style="font-size:.76rem">Success probability (TP1)</div>'
        f'<div style="font-size:2rem;font-weight:800;line-height:1">{p1:.0%}</div></div></div>'
        f'<div class="cl-prob"><div style="width:{p1 * 100:.0f}%"></div></div>'
        f'<div class="meta" style="margin-top:8px">Expected value <b>{r["ev_r"]:+.2f} R</b> after fees (1R = loss if SL hits){adj}.<br>'
        f'Unseen-data test: AUC {_f(m["auc"])}, Brier skill {m["brier_skill"]:+.1%}, {m["test_n"]} candles. '
        f'{"Edge confirmed." if r["has_edge"] else "No proven edge."}</div></div>', unsafe_allow_html=True)


def _f(x):
    return "n/a" if x is None else f"{x:.2f}"


def _levels(r):
    lv, e = r["levels"], r["levels"]["entry"]
    rows = f'<tr><td><b>Buy (entry)</b></td><td class="c"><b>{fmt_price(e)}</b></td><td class="c">-</td><td class="c">-</td><td class="c">-</td></tr>'
    for i, t in enumerate(lv["tps"]):
        rows += (f'<tr><td>Take-profit {i + 1}</td><td class="c cl-up">{fmt_price(t)}</td><td class="c">{(t / e - 1) * 100:+.2f}%</td>'
                 f'<td class="c">{lv["rr"][i]:.2f}</td><td class="c">{_pr(r["p"][i])}</td></tr>')
    rows += (f'<tr><td>Stop-loss</td><td class="c cl-down">{fmt_price(lv["sl"])}</td><td class="c">{(lv["sl"] / e - 1) * 100:+.2f}%</td>'
             f'<td class="c">-1.00</td><td class="c">{_pr(r["p_sl"])}*</td></tr>')
    card("Trade plan", '<div class="cl-table-wrap"><table class="cl-table"><thead><tr><th>Level</th><th class="c">Price (USDT)</th><th class="c">From entry</th>'
         f'<th class="c">Reward : risk</th><th class="c">Chance</th></tr></thead><tbody>{rows}</tbody></table></div>'
         '<div class="cl-muted" style="font-size:.74rem;margin-top:6px">Chance = calibrated probability the level is reached before the stop-loss, from the same model that '
         'decides BUY/WAIT. *Stop-loss row = chance of being stopped out before TP1.</div>')


def _signal_text(r):
    lv = r["levels"]
    lines = [f"{PAIR_LABEL[r['symbol']]} {r['interval']} - {r['verdict']} (success {r['p'][0]:.0%})", f"Buy: {fmt_price(lv['entry'])}$"]
    lines += [f"TP{i}: {fmt_price(t)}$   ({r['p'][i - 1]:.0%})" for i, t in enumerate(lv["tps"], 1)]
    lines.append(f"SL: {fmt_price(lv['sl'])}$   (stop-out before TP1: {r['p_sl']:.0%})")
    return "\n".join(lines)


def _details(r, scan, S):
    left, right = st.columns([3, 2])
    with left:
        _levels(r)
    with right:
        st.markdown("##### Signal card (copy)")
        st.code(_signal_text(r), language=None)
        why = "".join(f"<li>{esc(x)}</li>" for x in r["reasons"])
        card("Why " + r["verdict"], f'<ul class="cl-list">{why}</ul>')
    tfs = TIMEFRAMES
    if r["interval"] in tfs and tfs.index(r["interval"]) + 1 < len(tfs):
        hi = scan["results"].get((r["symbol"], tfs[tfs.index(r["interval"]) + 1]))
        if hi and hi.get("status") == "OK":
            st.caption(f"Bigger picture (information only, never blocks this signal): {hi['interval']} says {hi['verdict']} (P(TP1) {hi['p'][0]:.0%}).")
    with st.expander("How reliable is this probability? (test on unseen data)"):
        m = r["metrics"]
        rows = [{"Predicted range": b["range"], "Cases": b["n"], "Avg predicted": _pr(b["predicted"]), "Actually hit TP1": _pr(b["actual"])} for b in m["bins"]]
        show_table(pd.DataFrame(rows))
        st.markdown(f"Base rate (how often TP1 is hit with no model): **{r['base'][0]:.0%}**. AUC **{_f(m['auc'])}** (0.50 = coin flip), "
                    f"Brier skill **{m['brier_skill']:+.1%}** (needs to be above 0). If 'Avg predicted' and 'Actually hit' are close, the probabilities are trustworthy. "
                    "The model was trained on older candles and tested on the newest 20% it never saw.")
    items = scan["fund"].get(r["symbol"], {}).get("items", [])
    if items:
        with st.expander("News / market context (moves probability by at most 5 points)"):
            show_table(pd.DataFrame([{"Input": x["name"], "Value": x["value"], "Reading": x["reading"], "Bias": x["bias"]} for x in items]))


def _holding(uid, symbol):
    df = paper.trades_df(uid, "OPEN")
    return (not df.empty) and bool(((df["symbol"] == symbol) & (df["side"] == "LONG")).any())


def _execute(user, S, r):
    uid, symbol, tf, lv = user["id"], r["symbol"], r["interval"], r["levels"]
    fee = float(S["fee_pct"]) / 100.0
    st.markdown("##### Enter this trade (virtual funds, spot)")
    buy = r["verdict"] == "BUY"
    if not buy:
        st.warning("The model does not recommend this trade. " + " ".join(r["reasons"]))
        if not st.checkbox("I understand and still want to BUY at my own risk (suggested size is halved)", key=f"ovr_{symbol}_{tf}"):
            return
    key = (symbol, tf)
    if st.button("Trade this signal", type="primary" if buy else "secondary", key="setup_open"):
        st.session_state["setup_exec"] = key
    if st.session_state.get("setup_exec") != key:
        return
    try:
        prices = binance.get_prices(PAIRS)
    except BinanceError as e:
        api_error(str(e))
        return
    eq = paper.equity(uid, prices)
    cap = eq["cash"] / (1 + fee)
    if cap < MIN_ORDER_USDT:
        st.error("Not enough virtual cash for a minimum order.")
        return
    want = (eq["cash"] + eq["locked"]) * float(S["risk_pct"]) / 100 / lv["sl_pct"] * (1 if buy else 0.5)
    size = float(max(MIN_ORDER_USDT, round(min(want, cap * 0.95), 2)))
    st.markdown(f"**1. How much USDT do you want to invest?** Available: **{eq['cash']:,.2f} USDT**")
    amount = st.number_input("Amount (USDT)", min_value=MIN_ORDER_USDT, max_value=float(max(cap, MIN_ORDER_USDT)), value=min(size, float(cap)),
                             step=10.0, key=f"amt_{symbol}_{tf}", help=f"Suggested size risks {S['risk_pct']}% of your capital if the stop-loss hits.")
    st.markdown("**2. What share of it should be sold at each take-profit?**")
    preset = st.radio("Exit plan", list(PRESETS) + ["Custom"], horizontal=True, key=f"pre_{symbol}_{tf}", label_visibility="collapsed")
    if preset == "Custom":
        a, b = st.columns(2)
        t1 = a.number_input("TP1 %", 0, 100, 50, 5, key=f"c1_{symbol}_{tf}")
        t2 = b.number_input("TP2 %", 0, 100 - int(t1), min(30, 100 - int(t1)), 5, key=f"c2_{symbol}_{tf}")
        pcts = (int(t1), int(t2), 100 - int(t1) - int(t2))
        st.caption(f"TP3 gets the remaining {pcts[2]}%.")
    else:
        pcts = PRESETS[preset]
    be = st.toggle("After a take-profit is hit, move the stop-loss of the rest to the entry price (break-even)", value=True, key=f"be_{symbol}_{tf}")
    alloc = [x / 100 for x in pcts]
    price = float(prices[symbol])
    rows, total_fee = [], 0.0
    for k in range(3):
        if alloc[k] <= 0:
            continue
        part = amount * alloc[k]
        gain = part * (lv["tps"][k] / price - 1) - part * fee * 2
        total_fee += part * fee * 2
        rows.append({"Target": f"TP{k + 1}", "Sell share": f"{pcts[k]}%", "Part (USDT)": f"{part:,.2f}", "Price": fmt_price(lv["tps"][k]),
                     "Profit if hit": f"{gain:+,.2f}", "Chance": _pr(r["p"][k])})
    show_table(pd.DataFrame(rows))
    loss = amount * (price - lv["sl"]) / price + amount * fee * 2
    ev = op.expected_value(r["p"], r["w_sl"], lv["rr"], alloc, be, fee, lv["sl_pct"])
    ev_usdt = ev["ev_r"] * amount * lv["sl_pct"]
    st.markdown(f'<div class="cl-panel" style="padding:10px 14px">Stop-loss <b>{fmt_price(lv["sl"])}</b>: loss up to <b class="cl-down">-{loss:,.2f} USDT</b> '
                f'(less if a take-profit was hit first and break-even is on).<br>Probability-weighted result of this exact plan: '
                f'<b class="{"cl-up" if ev_usdt > 0 else "cl-down"}">{ev_usdt:+,.2f} USDT</b> ({ev["ev_r"]:+.2f} R) after fees.</div>', unsafe_allow_html=True)
    if ev["ev_r"] <= 0:
        st.warning("With this exit plan the expected result is not positive. Try selling more at TP1, or skip the trade.")
    b1, b2 = st.columns(2)
    if b1.button("Confirm virtual BUY", type="primary", key="setup_confirm"):
        try:
            live = binance.get_price(symbol)
            first_tp = lv["tps"][next(k for k in range(3) if alloc[k] > 0)]
            if live <= lv["sl"]:
                st.error("Price is already at or below this signal's stop-loss. Scan again.")
                return
            if live >= first_tp:
                st.error("Price has already reached the first take-profit. Scan again.")
                return
            info = {"verdict": r["verdict"], "p": r["p"], "ev_r": r["ev_r"], "interval": tf}
            paper.place_ladder(uid, symbol, amount, live, fee, lv["sl"], lv["tps"], alloc, be, timeframe=tf, info=info)
        except (BinanceError, paper.TradeError) as e:
            st.error(str(e))
            return
        st.session_state.pop("setup_exec", None)
        st.session_state["setup_done"] = (f"Virtual BUY done: {amount:,.2f} USDT of {symbol[:-4]} at {fmt_price(live)}, exits {pcts[0]}/{pcts[1]}/{pcts[2]}% at TP1/TP2/TP3, "
                                          f"SL {fmt_price(lv['sl'])}{', break-even after first TP' if be else ''}.")
        st.rerun()
    if b2.button("Cancel", key="setup_cancel"):
        st.session_state.pop("setup_exec", None)
        st.rerun()


def _alerts(user, S, scan):
    open_df = paper.trades_df(user["id"], "OPEN")
    for a in op.exit_alerts(scan["results"], open_df):
        st.warning(f"Exit alert: the model now gives {PAIR_LABEL[a['symbol']]} {a['interval']} only {a['p1']:.0%} for TP1. You hold an open position on it.")
        if st.button(f"Sell my {a['symbol'][:-4]} position now (virtual)", key=f"exit_{a['trade_id']}"):
            try:
                px = binance.get_price(a["symbol"])
                res = paper.place_order(user["id"], a["symbol"], "SELL", 0, px, float(S["fee_pct"]) / 100, source="setup", timeframe=a["interval"], note="exit alert")
                st.session_state["setup_done"] = f"Closed {res['count']} position part(s) at {fmt_price(px)}. Net P/L {res['pnl']:+,.2f} USDT."
                st.rerun()
            except (BinanceError, paper.TradeError) as e:
                st.error(str(e))


def render(user, S):
    st.markdown("## Trade Setup")
    st.caption("CryptoLens scans every coin on every timeframe (each judged on its own), then shows the best spot opportunity with entry, TP1-TP3, stop-loss "
               "and one calibrated success probability.")
    try:                                    # let stop-loss / take-profit / break-even of open ladders act while you are here
        paper.check_stops(user["id"], binance.get_prices(PAIRS), float(S["fee_pct"]) / 100)
    except BinanceError:
        pass
    done = st.session_state.pop("setup_done", None)
    if done:
        st.success(done)
        st.button("Open Paper Trading", on_click=goto, args=("Paper Trading",), key="setup_goto_paper")

    with st.expander("Scan scope", expanded=False):
        c1, c2 = st.columns(2)
        symbols = c1.multiselect("Coins", PAIRS, default=PAIRS, format_func=PAIR_LABEL.get, key="scan_syms")
        tfs = c2.multiselect("Timeframes", TIMEFRAMES, default=TIMEFRAMES, key="scan_tfs")
        retrain = st.checkbox("Retrain all models now (slower)", value=False, key="scan_retrain")
    n = len(symbols) * len(tfs)
    go = st.button(f"Scan market ({len(symbols)} coins x {len(tfs)} timeframes = {n})", type="primary", key="scan_go", disabled=n == 0)
    if go:
        _run_scan(S, [s for s in PAIRS if s in symbols], [t for t in TIMEFRAMES if t in tfs], retrain)
    scan = st.session_state.get("opp_scan")
    if not scan:
        st.info("Press **Scan market**. The first scan trains a model for each coin/timeframe (can take 1-2 minutes); later scans are fast.")
        return
    res = scan["results"]
    ok = [r for r in res.values() if r.get("status") == "OK"]
    best = op.rank(res)
    bad = [r for r in res.values() if r.get("status") != "OK"]
    st.caption(f"Scanned {len(res)} combinations at {time.strftime('%H:%M:%S', time.localtime(scan['time']))}: "
               f"{len(best)} BUY, {len(ok) - len(best)} WAIT" + (f", {len(bad)} unavailable" if bad else "") + ". Press Scan market again for fresh prices.")
    if bad:
        with st.expander(f"{len(bad)} combinations could not be analysed"):
            for r in bad:
                st.write(f"{PAIR_LABEL[r['symbol']]} {r['interval']}: {r.get('message', '')}")
    _alerts(user, S, scan)
    _matrix(scan, S)
    if not ok:
        return

    if best:
        st.markdown("#### Best opportunities")
    else:
        st.info("**No trade now (WAIT).** No coin/timeframe passed all checks: proven edge, enough probability and positive expected value after fees. "
                "You can still inspect any combination below.")
    others = sorted([r for r in ok if r["verdict"] != "BUY"], key=lambda r: -r["p"][0])
    order = best + others
    labels = {(r["symbol"], r["interval"]): (f"#{i + 1} {PAIR_LABEL[r['symbol']]} {r['interval']} - BUY, P(TP1) {r['p'][0]:.0%}, EV {r['ev_r']:+.2f}R" if r["verdict"] == "BUY"
                                             else f"{PAIR_LABEL[r['symbol']]} {r['interval']} - WAIT, P(TP1) {r['p'][0]:.0%}") for i, r in enumerate(order)}
    keys = [(r["symbol"], r["interval"]) for r in order]
    pick = st.selectbox("Opportunity", keys, format_func=labels.get, key="setup_pick", index=0)
    r = res[pick]
    _hero(r, S)
    _details(r, scan, S)
    st.divider()
    _execute(user, S, r)
    st.caption("Educational tool, not financial advice. Virtual funds only. Probabilities are calibrated estimates from past data and can be wrong; crypto often has no tradable edge.")
