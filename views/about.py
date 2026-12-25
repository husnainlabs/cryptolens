"""About page."""
import streamlit as st

from core.config import AUTHOR_NAME, AUTHOR_TITLE
from core.ui import avatar_html, logo_svg


def render(user, S):
    st.markdown("## About CryptoLens")
    st.markdown(f'<div class="cl-panel"><div style="display:flex;gap:16px;align-items:center">{logo_svg(64)}<div>'
                '<b style="font-size:1.2rem">CryptoLens - Analyze. Predict. Trade (on paper).</b><br>'
                '<span class="cl-muted">An explainable Data-Driven machine-learning decision support system for cryptocurrency trading.</span></div></div></div>',
                unsafe_allow_html=True)
    c1, c2 = st.columns(2)
    with c1:
        st.markdown('<div class="cl-panel"><div class="ph"><div class="pt">What it does</div></div><ul class="cl-list">'
                    '<li>Watches 7 coins (BTC, ETH, BNB, SOL, XRP, ADA, LTC) on 5 timeframes (15m, 30m, 1h, 4h, 1d) using live Binance public data.</li>'
                    '<li>Builds technical features (RSI, MACD, SMA, EMA, Bollinger Bands, ATR, volume, volatility).</li>'
                    '<li>Trains Logistic Regression and Random Forest on a chronological split, compares them with baselines and backtests on unseen data.</li>'
                    '<li>Combines model probability, trend, RSI and news sentiment into BUY / SELL / WAIT with reasons and risk levels.</li>'
                    '<li>Trade Setup: entry, 3 take-profits, stop-loss and an estimated success probability, executable on virtual funds (spot only).</li>'
                    '<li>Lets you practise every signal with virtual funds in paper trading.</li></ul></div>', unsafe_allow_html=True)
    with c2:
        st.markdown('<div class="cl-panel"><div class="ph"><div class="pt">Data, honesty and limits</div></div><ul class="cl-list">'
                    '<li>All prices and candles come from the Binance public API at run time. Nothing is simulated or hard-coded.</li>'
                    '<li>News: public RSS feeds (CoinDesk, Cointelegraph, Decrypt) with a simple keyword sentiment score.</li>'
                    '<li>Model scores are probabilities, not promises. Next-candle direction is very noisy and accuracy near 50-55% is normal.</li>'
                    '<li>No real money, deposits, withdrawals, exchange orders or private API keys - ever.</li>'
                    '<li>Educational project. Not financial advice.</li></ul></div>', unsafe_allow_html=True)
    st.markdown(f'<div class="cl-panel"><div style="display:flex;gap:16px;align-items:center">{avatar_html(AUTHOR_NAME, 58)}<div>'
                f'<div class="cl-muted" style="font-size:.7rem;text-transform:uppercase;letter-spacing:.12em">Architected &amp; built by</div>'
                f'<b style="font-size:1.25rem">{AUTHOR_NAME}</b><br><span style="color:var(--accent2);font-weight:600">{AUTHOR_TITLE}</span><br>'
                '<span class="cl-muted" style="font-size:.82rem">Built with Python, pandas, NumPy, scikit-learn, Plotly, Streamlit and SQLite.</span></div></div></div>',
                unsafe_allow_html=True)
