"""CryptoLens - crypto data science and trading intelligence (Streamlit entry point)."""
from pathlib import Path

import streamlit as st

st.set_page_config(page_title="CryptoLens - Analyze. Predict. Trade.", page_icon=str(Path(__file__).parent / "assets" / "favicon.png"),
                   layout="wide", initial_sidebar_state="auto")

from core import binance, db
from core.config import PAIR_LABEL, PAIRS
from core.ui import avatar_html, brand_html, credit_html, footer_html, inject_css
from views import about, analytics, auth_page, dashboard, home, paper_page, settings_page, setup_page, signals_page
from views.common import goto

PAGES = ["Dashboard", "Live Market", "Trading Signals", "Trade Setup", "Paper Trading", "Analytics", "Settings", "About"]
ICONS = {"Dashboard": "🏠", "Live Market": "📈", "Trading Signals": "🎯", "Trade Setup": "🧭", "Paper Trading": "🧪", "Analytics": "📊", "Settings": "⚙️", "About": "ℹ️"}


@st.cache_resource
def _init():
    db.init_db()
    return True


def _logout():
    db.delete_session(st.session_state.get("token") or st.query_params.get("t"))
    for k in list(st.session_state.keys()):
        del st.session_state[k]
    st.query_params.clear()


def _search():
    q = (st.session_state.get("coin_search") or "").strip().upper().replace("/", "")
    st.session_state["coin_search"] = ""
    for s in PAIRS:
        if q and (s.startswith(q) or q in s[:-4]):
            st.session_state["home_pair"] = s
            st.session_state["dash_pair"] = s
            return


def _toggle_theme(uid, current):
    db.save_settings(uid, {"theme": "light" if current == "dark" else "dark"})


def main():
    _init()
    user = st.session_state.get("user")
    if user is None:
        tok = st.query_params.get("t")
        user = db.user_from_token(tok) if tok else None
        if user:
            st.session_state["user"] = user
            st.session_state["token"] = tok
    if user is None:
        inject_css("dark")
        auth_page.render()
        return

    req = st.session_state.pop("_nav_req", None)          # page switch requested from a button (applied before widgets exist)
    if req:
        goto(req["page"], **req["state"])
    if st.session_state.get("page") not in PAGES:
        st.session_state["page"] = "Dashboard"

    S = db.load_settings(user["id"])
    inject_css(S["theme"])
    role = "Demo account" if user["is_demo"] else "Paper trader"

    with st.sidebar:
        st.markdown('<div class="cl-sidebrand">' + brand_html(42, "Analyze &middot; Predict &middot; Trade") + '</div>', unsafe_allow_html=True)
        page = st.radio("Navigate", PAGES, key="page", label_visibility="collapsed", format_func=lambda p: f"{ICONS[p]}  {p}")
        st.markdown('<div class="cl-promo"><b>Trade smart,<br>grow bigger</b><span>Practise every signal on virtual funds first.</span></div>',
                    unsafe_allow_html=True)
        st.button("Open Paper Trading", key="promo_btn", on_click=goto, args=("Paper Trading",), use_container_width=True)
        st.markdown(credit_html(), unsafe_allow_html=True)
        st.markdown(f'<div class="cl-side-user">{avatar_html(user["username"], 40)}<div><div class="n">{user["username"]}</div>'
                    f'<div class="r">{role}</div></div></div>', unsafe_allow_html=True)
        stt = binance.STATUS
        if stt["last_ok"]:
            st.caption(f"Binance data: connected via {stt['host']}")
        elif stt["last_error"]:
            st.caption("Binance data: unreachable")
        st.button("Logout", on_click=_logout, key="logout", type="primary", use_container_width=True)

    nxt = "light" if S["theme"] == "dark" else "dark"
    brand, top, tgl, right = st.columns([1.9, 3.1, 0.5, 1.6], vertical_alignment="center")
    brand.markdown('<div class="cl-topbar">' + brand_html(38, "Analyze &middot; Predict &middot; Trade") + '</div>', unsafe_allow_html=True)
    top.text_input("Search coin", placeholder="Search coin... (BTC, ETH, SOL, etc.)", key="coin_search", on_change=_search, label_visibility="collapsed")
    tgl.markdown('<span class="cl-themecol"></span>', unsafe_allow_html=True)
    tgl.button(":material/brightness_6:", key="theme_toggle", on_click=_toggle_theme, args=(user["id"], S["theme"]),
               help=f"Switch to {nxt} theme")
    right.markdown(f'<div class="cl-user">{avatar_html(user["username"], 38)}<div><div class="n">{user["username"]}</div><div class="r">{role}</div></div></div>',
                   unsafe_allow_html=True)

    {"Dashboard": home.render, "Live Market": dashboard.render, "Trading Signals": signals_page.render, "Trade Setup": setup_page.render, "Paper Trading": paper_page.render,
     "Analytics": analytics.render, "Settings": settings_page.render, "About": about.render}[page](user, S)
    st.markdown(footer_html(), unsafe_allow_html=True)


main()
