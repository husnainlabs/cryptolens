"""Shared Streamlit UI helpers: theme CSS, HTML tables, chips, formatting."""
import html
import inspect
from pathlib import Path

import streamlit as st

from .config import AUTHOR_NAME, AUTHOR_TITLE

_LOGO = (Path(__file__).resolve().parent.parent / "assets" / "logo.svg")


def logo_svg(size: int = 40) -> str:
    try:
        svg = _LOGO.read_text()
    except OSError:
        return ""
    return svg.replace("<svg ", f'<svg width="{size}" height="{size}" ', 1).replace("\n", "")


def brand_html(size: int = 40, tagline: str = "Trading Intelligence") -> str:
    return (f'<div class="cl-brand">{logo_svg(size)}<div><div class="nm">Crypto<span>Lens</span></div>'
            f'<div class="tg">{tagline}</div></div></div>')


def credit_html() -> str:
    """Sidebar card crediting the architect of the project."""
    return (f'<div class="cl-credit">{avatar_html(AUTHOR_NAME, 36)}<div><div class="k">Architected &amp; built by</div>'
            f'<div class="n">{AUTHOR_NAME}</div><div class="r">{AUTHOR_TITLE}</div></div></div>')


def footer_html() -> str:
    return (f'<div class="cl-foot"><b>CryptoLens</b> &middot; Architected &amp; built by <b>{AUTHOR_NAME}</b> ({AUTHOR_TITLE})<br>'
            'Paper trading only - virtual funds. Educational tool, not financial advice. Signals are model probabilities and can be wrong.</div>')


PALETTE = {
    "dark": dict(bg="#08080a", panel="#121012", panel2="#1a1512", border="#2b221c", text="#f6f1ed", muted="#a0948b",
                 accent="#ff6a1a", accent2="#ff9a3d", up="#2dd47a", down="#ff4d5e", warn="#ffb020"),
    "light": dict(bg="#fbf8f5", panel="#ffffff", panel2="#f6efe9", border="#eadfd5", text="#1d1511", muted="#7b6b60",
                  accent="#ea580c", accent2="#f97316", up="#12a366", down="#e0364a", warn="#b7791f"),
}


_RAW = "\x1fRAW\x1f"


class Raw(str):
    """Marks a table cell as trusted HTML (everything else is escaped).

    The marker is stored inside the string so it survives pandas converting object columns to plain strings.
    """

    def __new__(cls, value=""):
        return super().__new__(cls, _RAW + str(value))


def _css(theme: str) -> str:
    light = theme == "light"
    p = PALETTE["light" if light else "dark"]
    glass = ("linear-gradient(180deg, rgba(255,255,255,.95), rgba(255,255,255,.80))" if light
             else "linear-gradient(180deg, rgba(255,255,255,.055), rgba(255,255,255,.018))")
    shadow = "0 4px 20px rgba(120,70,30,.08)" if light else "0 6px 28px rgba(0,0,0,.35)"
    grid = "rgba(0,0,0,.035)" if light else "rgba(255,255,255,.028)"
    glow = "rgba(234,88,12,.16)" if light else "rgba(255,106,26,.30)"
    return f"""
<style>
@import url('https://fonts.googleapis.com/css2?family=Inter:wght@400;500;600;700;800&display=swap');
:root {{ --bg:{p['bg']}; --panel:{p['panel']}; --panel2:{p['panel2']}; --border:{p['border']}; --text:{p['text']}; --muted:{p['muted']};
  --accent:{p['accent']}; --accent2:{p['accent2']}; --up:{p['up']}; --down:{p['down']}; --warn:{p['warn']};
  --glass:{glass}; --shadow:{shadow}; --glow:{glow}; }}
html, body, .stApp, [data-testid="stSidebar"] {{ font-family: 'Inter','Segoe UI',system-ui,-apple-system,sans-serif; }}
.stApp {{ color: var(--text);
  background: radial-gradient(900px 480px at 50% -160px, var(--glow), transparent 72%),
              radial-gradient(520px 360px at 105% 8%, color-mix(in srgb, var(--accent) 10%, transparent), transparent),
              linear-gradient({grid} 1px, transparent 1px) 0 0 / 48px 48px,
              linear-gradient(90deg, {grid} 1px, transparent 1px) 0 0 / 48px 48px, var(--bg); }}
[data-testid="stHeader"] {{ background: transparent; }}
.block-container {{ padding-top: 2.2rem; max-width: 1500px; }}
[data-testid="stSidebar"] {{ background: linear-gradient(180deg, color-mix(in srgb, var(--accent) 7%, var(--panel)), var(--panel) 38%); border-right: 1px solid var(--border); }}
[data-testid="stSidebar"] * {{ color: var(--text); }}
.stApp h1,.stApp h2,.stApp h3,.stApp h4,.stApp h5,.stApp p,.stApp li,.stApp label,.stApp span,.stApp .stMarkdown,
.stApp [data-testid="stWidgetLabel"] p {{ color: var(--text); }}
.stApp [data-testid="stCaptionContainer"], .cl-muted {{ color: var(--muted) !important; }}
.stApp h2 {{ font-weight: 800; letter-spacing: -.02em; }}
.stApp h2::before {{ content:""; display:inline-block; width:6px; height:1.05em; margin-right:12px; border-radius:3px; vertical-align:-.14em;
  background: linear-gradient(var(--accent2), var(--accent)); box-shadow: 0 0 14px var(--glow); }}
.stApp h5 {{ font-weight: 700; color: var(--accent2); text-transform: uppercase; letter-spacing: .06em; font-size: .82rem; }}

div[data-testid="stMetric"], .cl-card, .cl-tick, .cl-feats div, .cl-table-wrap, div[data-testid="stExpander"], [data-testid="stForm"] {{
  background: var(--glass); border: 1px solid var(--border); border-radius: 14px; box-shadow: var(--shadow); backdrop-filter: blur(10px); }}
div[data-testid="stMetric"] {{ padding: 12px 16px; transition: border-color .15s, transform .15s; }}
div[data-testid="stMetric"]:hover {{ border-color: color-mix(in srgb, var(--accent) 55%, var(--border)); transform: translateY(-1px); }}
div[data-testid="stMetricLabel"] p {{ color: var(--muted) !important; font-size: .72rem; text-transform: uppercase; letter-spacing: .08em; }}
div[data-testid="stMetricValue"] {{ font-weight: 800; letter-spacing: -.02em; }}
.cl-card {{ padding: 14px 18px; margin-bottom: 12px; transition: box-shadow .15s, border-color .15s; }}
.cl-card:hover {{ border-color: color-mix(in srgb, var(--accent) 40%, var(--border)); }}
.cl-card h4 {{ margin: 0 0 8px 0; font-size: .74rem; color: var(--accent2); text-transform: uppercase; letter-spacing: .1em; font-weight: 700; }}
.cl-card.sig-buy {{ border-color: var(--up); box-shadow: 0 0 0 1px var(--up) inset, 0 10px 40px color-mix(in srgb, var(--up) 20%, transparent); }}
.cl-card.sig-sell {{ border-color: var(--down); box-shadow: 0 0 0 1px var(--down) inset, 0 10px 40px color-mix(in srgb, var(--down) 20%, transparent); }}
div[data-testid="stExpander"] summary p {{ font-weight: 600; }}
hr {{ border-color: var(--border); }}
div[data-testid="stAlert"] {{ border-radius: 12px; background: color-mix(in srgb, var(--accent) 8%, var(--panel)) !important; border: 1px solid var(--border); border-left: 4px solid var(--accent); }}
div[data-testid="stAlert"]:has([data-testid="stAlertContentWarning"]) {{ background: color-mix(in srgb, var(--warn) 12%, var(--panel)) !important; border-left-color: var(--warn); }}
div[data-testid="stAlert"]:has([data-testid="stAlertContentError"]) {{ background: color-mix(in srgb, var(--down) 12%, var(--panel)) !important; border-left-color: var(--down); }}
div[data-testid="stAlert"]:has([data-testid="stAlertContentSuccess"]) {{ background: color-mix(in srgb, var(--up) 12%, var(--panel)) !important; border-left-color: var(--up); }}
div[data-testid="stAlert"] > div, [data-testid="stAlertContainer"] {{ background: transparent !important; }}
div[data-testid="stAlert"] *, [data-testid="stAlert"] p {{ color: var(--text) !important; }}

.stTextInput input, .stNumberInput input, .stTextArea textarea {{ background: var(--panel2) !important; color: var(--text) !important; border-color: var(--border) !important; border-radius: 10px !important; }}
.stTextInput input:focus, .stNumberInput input:focus {{ border-color: var(--accent) !important; box-shadow: 0 0 0 3px var(--glow) !important; }}
div[data-baseweb="select"] > div, div[data-baseweb="input"] > div {{ background: var(--panel2) !important; color: var(--text) !important; border-color: var(--border) !important; border-radius: 10px !important; }}
div[data-baseweb="select"] span, div[data-baseweb="select"] div {{ color: var(--text) !important; }}
div[data-baseweb="popover"] ul, div[data-baseweb="popover"] li, div[data-baseweb="menu"] {{ background: var(--panel2) !important; color: var(--text) !important; }}
[data-testid="stSelectbox"] div[role="group"], [data-testid="stMultiSelect"] div[role="group"], [data-testid="stNumberInputContainer"], [data-testid="stTextInputRootElement"], [data-testid="stNumberInput"] div[data-baseweb="input"] {{
  background: var(--panel2) !important; border: 1px solid var(--border) !important; border-radius: 10px !important; }}
[data-testid="stSelectbox"] div[role="group"]:focus-within, [data-testid="stMultiSelect"] div[role="group"]:focus-within, [data-testid="stTextInputRootElement"]:focus-within {{ border-color: var(--accent) !important; box-shadow: 0 0 0 3px var(--glow) !important; }}
[data-testid="stSelectbox"] input, [data-testid="stMultiSelect"] input, [data-testid="stNumberInput"] input, [data-testid="stTextInput"] input {{ color: var(--text) !important; -webkit-text-fill-color: var(--text) !important; background: transparent !important; }}
[data-testid="stSelectbox"] svg, [data-testid="stMultiSelect"] svg {{ color: var(--muted) !important; fill: var(--muted) !important; }}
div[role="listbox"], [data-testid="stSelectboxVirtualDropdown"], div[data-testid="stPopover"] {{ background: var(--panel2) !important; border: 1px solid var(--border) !important; border-radius: 12px !important; box-shadow: var(--shadow) !important; }}
div[role="listbox"] [role="option"], div[role="option"] {{ background: transparent !important; color: var(--text) !important; }}
div[role="option"][data-focused="true"], div[role="option"]:hover, div[role="option"][aria-selected="true"] {{ background: color-mix(in srgb, var(--accent) 20%, transparent) !important; }}
div[data-testid="stMetricDelta"] {{ background: color-mix(in srgb, var(--up) 14%, transparent) !important; border-radius: 8px; padding: 1px 8px; width: fit-content; color: var(--up) !important; }}
div[data-testid="stMetricDelta"]:has([data-testid="stMetricDeltaIcon-Down"]) {{ background: color-mix(in srgb, var(--down) 14%, transparent) !important; color: var(--down) !important; }}
div[data-testid="stMetricDelta"] * {{ color: inherit !important; }}
span[data-baseweb="tag"] {{ background: color-mix(in srgb, var(--accent) 22%, var(--panel2)) !important; border-radius: 8px !important; }}
span[data-baseweb="tag"] span {{ color: var(--text) !important; }}

.stButton > button, .stFormSubmitButton > button, .stDownloadButton > button {{ background: var(--glass); color: var(--text); border: 1px solid var(--border); border-radius: 10px; font-weight: 600; transition: all .15s ease; }}
.stButton > button:hover, .stFormSubmitButton > button:hover, .stDownloadButton > button:hover {{ border-color: var(--accent); color: var(--accent2); transform: translateY(-1px); }}
.stButton > button[kind="primary"], .stFormSubmitButton > button[kind="primary"], button[data-testid="stBaseButton-primary"], button[data-testid="stBaseButton-primaryFormSubmit"] {{
  background: linear-gradient(135deg, var(--accent2), var(--accent)) !important; color: #fff !important; border: none !important; box-shadow: 0 6px 22px var(--glow); }}
button[data-testid="stBaseButton-primary"] *, button[data-testid="stBaseButton-primaryFormSubmit"] *, .stButton > button[kind="primary"] * {{ color: #fff !important; }}
.stButton > button[kind="primary"]:hover, button[data-testid="stBaseButton-primary"]:hover {{ filter: brightness(1.08); color:#fff !important; box-shadow: 0 8px 30px var(--glow); }}

button[data-baseweb="tab"] {{ color: var(--muted); font-weight: 600; }}
button[data-baseweb="tab"][aria-selected="true"] {{ color: var(--accent2); }}
.stTabs [data-baseweb="tab-highlight"] {{ background: linear-gradient(90deg, var(--accent2), var(--accent)) !important; height: 3px; border-radius: 3px; }}
.stTabs [data-baseweb="tab-border"] {{ background: var(--border); }}

div[role="radiogroup"], [data-testid="stRadioGroup"] {{ gap: 6px; }}
div[role="radiogroup"] > label, label[data-testid="stRadioOption"] {{ background: var(--glass); border: 1px solid var(--border); border-radius: 10px; padding: 6px 12px; margin: 0; transition: all .15s; cursor: pointer; }}
div[role="radiogroup"] > label:hover, label[data-testid="stRadioOption"]:hover {{ border-color: color-mix(in srgb, var(--accent) 60%, var(--border)); }}
div[role="radiogroup"] > label > div:first-child, label[data-testid="stRadioOption"] > div > div:first-child {{ display: none; }}
div[role="radiogroup"] > label:has(input:checked), label[data-testid="stRadioOption"][data-selected="true"] {{ background: linear-gradient(135deg, color-mix(in srgb, var(--accent2) 30%, transparent), color-mix(in srgb, var(--accent) 14%, transparent)); border-color: var(--accent); box-shadow: 0 0 18px var(--glow); }}
div[role="radiogroup"] > label:has(input:checked) p, label[data-testid="stRadioOption"][data-selected="true"] p {{ color: var(--accent2); font-weight: 700; }}
[data-testid="stSidebar"] div[role="radiogroup"], [data-testid="stSidebar"] [data-testid="stRadioGroup"] {{ flex-direction: column; gap: 5px; }}
[data-testid="stSidebar"] [data-testid="stRadioGroup"] > div {{ width: 100%; }}
[data-testid="stSidebar"] div[role="radiogroup"] > label, [data-testid="stSidebar"] label[data-testid="stRadioOption"] {{ width: 100%; padding: 10px 14px; box-sizing: border-box; }}
div[data-testid="stMetricValue"] p {{ font-size: 1.32rem; }}
div[data-testid="stMetricValue"] .stMarkdownEllipsis, div[data-testid="stMetricValue"] div {{ overflow: visible !important; text-overflow: clip !important; white-space: normal !important; }}
div[data-testid="stMetricDelta"] {{ font-size: .78rem; }}

.cl-brand {{ display:flex; align-items:center; gap:11px; margin: 2px 0 10px 0; }}
.cl-brand svg {{ filter: drop-shadow(0 4px 14px var(--glow)); }}
.cl-brand .nm {{ font-weight:800; font-size:1.3rem; letter-spacing:-.02em; line-height:1.05; }}
.cl-brand .nm span {{ background: linear-gradient(90deg, var(--accent2), var(--accent)); -webkit-background-clip:text; background-clip:text; color:transparent; }}
.cl-brand .tg {{ font-size:.64rem; color: var(--muted); text-transform:uppercase; letter-spacing:.16em; }}
.cl-live {{ display:inline-flex; align-items:center; gap:7px; font-size:.7rem; font-weight:800; letter-spacing:.12em; color: var(--up); padding: 3px 10px; border-radius: 999px; background: color-mix(in srgb, var(--up) 12%, transparent); border: 1px solid color-mix(in srgb, var(--up) 40%, transparent); }}
.cl-live i {{ width:7px; height:7px; border-radius:50%; background: var(--up); animation: clpulse 1.6s infinite; display:inline-block; }}
@keyframes clpulse {{ 0% {{ box-shadow: 0 0 0 0 color-mix(in srgb, var(--up) 70%, transparent); }} 70% {{ box-shadow: 0 0 0 9px transparent; }} 100% {{ box-shadow: 0 0 0 0 transparent; }} }}
@keyframes flashup {{ 0% {{ background: color-mix(in srgb, var(--up) 35%, transparent); }} 100% {{ background: transparent; }} }}
@keyframes flashdown {{ 0% {{ background: color-mix(in srgb, var(--down) 35%, transparent); }} 100% {{ background: transparent; }} }}
.flash-up .px {{ animation: flashup 1.1s ease-out; border-radius:6px; }}
.flash-down .px {{ animation: flashdown 1.1s ease-out; border-radius:6px; }}
.cl-ticker {{ display: grid; grid-template-columns: repeat(auto-fit, minmax(124px, 1fr)); gap: 12px; margin-bottom: 16px; }}
.cl-tick {{ padding: 11px 14px; transition: transform .15s ease, border-color .15s ease, box-shadow .15s ease; position:relative; overflow:hidden; }}
.cl-tick:hover {{ transform: translateY(-2px); border-color: color-mix(in srgb, var(--accent) 55%, var(--border)); }}
.cl-tick.sel {{ border-color: var(--accent); box-shadow: 0 0 0 1px var(--accent) inset, 0 8px 30px var(--glow); }}
.cl-tick .sym {{ font-size: .74rem; color: var(--muted); font-weight: 700; letter-spacing: .06em; }}
.cl-tick .px {{ font-size: 1.18rem; font-weight: 800; font-variant-numeric: tabular-nums; letter-spacing: -.01em; }}
.cl-tick .ch {{ font-size: .8rem; font-weight: 700; }}
.cl-tick {{ container-type: inline-size; }}
.cl-tick svg.spark {{ position:absolute; right:10px; bottom:10px; opacity:.95; }}
@container (max-width: 150px) {{ .cl-tick svg.spark {{ display:none; }} }}
.cl-up {{ color: var(--up) !important; }} .cl-down {{ color: var(--down) !important; }} .cl-warn {{ color: var(--warn) !important; }}
.cl-livebar {{ display:flex; flex-wrap:wrap; align-items:center; gap:18px; margin: 6px 0 10px 0; }}
.cl-pricewrap {{ display:inline-block; }}
.cl-livebar .big {{ font-size:2.3rem; font-weight:800; font-variant-numeric: tabular-nums; padding: 0 8px; border-radius:8px; letter-spacing:-.02em; }}
.cl-livebar .meta {{ color: var(--muted); font-size:.85rem; }}
.cl-chip {{ display: inline-block; padding: 4px 14px; border-radius: 999px; font-weight: 800; font-size: .82rem; letter-spacing: .08em; }}
.cl-chip.buy {{ background: color-mix(in srgb, var(--up) 18%, transparent); color: var(--up); border: 1px solid var(--up); box-shadow: 0 0 16px color-mix(in srgb, var(--up) 30%, transparent); }}
.cl-chip.sell {{ background: color-mix(in srgb, var(--down) 18%, transparent); color: var(--down); border: 1px solid var(--down); box-shadow: 0 0 16px color-mix(in srgb, var(--down) 30%, transparent); }}
.cl-chip.wait {{ background: color-mix(in srgb, var(--warn) 15%, transparent); color: var(--warn); border: 1px solid var(--warn); }}
.cl-chip.err {{ background: var(--panel2); color: var(--muted); border: 1px solid var(--border); }}
.cl-big {{ font-size: 2rem; font-weight: 800; line-height: 1.1; }}
.cl-bar {{ height: 9px; border-radius: 6px; background: var(--panel2); position: relative; overflow: hidden; border: 1px solid var(--border); }}
.cl-bar > div {{ position: absolute; top: 0; bottom: 0; left: 0; background: linear-gradient(90deg, var(--down), var(--warn), var(--up)); width: 100%; opacity: .9; }}
.cl-bar > i {{ position: absolute; top: -3px; bottom: -3px; width: 4px; background: var(--text); border-radius: 2px; box-shadow: 0 0 8px var(--text); }}
.cl-table-wrap {{ overflow-x: auto; }}
table.cl-table {{ width: 100%; border-collapse: collapse; font-size: .86rem; font-variant-numeric: tabular-nums; }}
table.cl-table th {{ text-align: left; color: var(--accent2); font-weight: 700; padding: 10px 12px; border-bottom: 1px solid var(--border); white-space: nowrap; font-size: .72rem; text-transform: uppercase; letter-spacing: .08em; background: color-mix(in srgb, var(--accent) 5%, transparent); }}
table.cl-table td {{ padding: 8px 12px; border-bottom: 1px solid color-mix(in srgb, var(--border) 70%, transparent); white-space: nowrap; color: var(--text); }}
table.cl-table tr:hover td {{ background: color-mix(in srgb, var(--accent) 6%, transparent); }}
table.cl-table tr:last-child td {{ border-bottom: none; }}
ul.cl-list {{ margin: 4px 0 0 0; padding-left: 18px; }} ul.cl-list li {{ margin-bottom: 5px; }}

.cl-hero {{ text-align: center; padding: 6px 0 0 0; position: relative; }}
.cl-beam {{ position: absolute; left: 50%; top: -60px; width: 5px; height: 300px; transform: translateX(-50%); pointer-events: none;
  background: linear-gradient(180deg, transparent, #ffd6b3 35%, var(--accent) 70%, transparent); filter: blur(5px); opacity: .9;
  box-shadow: 0 0 90px 36px var(--glow); border-radius: 50%; }}
.cl-hero .logo {{ display:flex; justify-content:center; margin: 18px 0 8px 0; position: relative; }}
.cl-hero .logo svg {{ filter: drop-shadow(0 8px 28px var(--glow)); }}
.cl-hero .kicker {{ display:inline-block; font-size:.72rem; letter-spacing:.18em; text-transform:uppercase; color: var(--accent2); border:1px solid color-mix(in srgb, var(--accent) 45%, transparent); padding:5px 14px; border-radius:999px; background: color-mix(in srgb, var(--accent) 10%, transparent); position: relative; }}
.cl-hero .t {{ font-size: 3.1rem; font-weight: 800; letter-spacing:-.03em; line-height: 1.08; margin: 12px 0 4px 0; position: relative; }}
.cl-hero .t span {{ background: linear-gradient(90deg, var(--accent2), var(--accent)); -webkit-background-clip:text; background-clip:text; color:transparent; }}
.cl-hero .s {{ color: var(--muted); max-width: 640px; margin: 0 auto; position: relative; }}
.cl-hero.left {{ text-align: left; }}
.cl-hero.left .logo {{ justify-content: flex-start; margin-top: 8px; }}
.cl-hero.left .s {{ margin: 0; }}
.cl-hero.left .beam2 {{ position:absolute; left: 40px; top: -70px; width:5px; height: 170px; pointer-events:none; background: linear-gradient(180deg, transparent, #ffd6b3 40%, var(--accent) 75%, transparent); filter: blur(5px); box-shadow: 0 0 80px 30px var(--glow); border-radius:50%; opacity:.9; }}
.cl-deco {{ margin: 18px 0 0 0; max-width: 720px; position: relative; }}
.cl-feats {{ display:grid; grid-template-columns: repeat(auto-fit,minmax(170px,1fr)); gap:12px; margin: 18px 0 6px 0; }}
.cl-feats div {{ padding:12px 14px; font-size:.82rem; color: var(--muted); }}
.cl-feats b {{ display:block; color: var(--text); font-size:.92rem; margin-bottom:3px; }}
.cl-foot {{ color: var(--muted); font-size: .78rem; margin-top: 28px; text-align: center; }}

/* ===== dashboard v2 ===== */
.stApp::after {{ content:""; position: fixed; right: -120px; top: -80px; width: 520px; height: 360px; pointer-events: none; z-index: 0;
  background: radial-gradient(closest-side, color-mix(in srgb, var(--accent) 22%, transparent), transparent); filter: blur(28px); opacity: {'.55' if light else '.9'}; }}
[data-testid="stSidebar"] > div:first-child {{ background: radial-gradient(300px 220px at 0% 100%, color-mix(in srgb, var(--accent) 34%, transparent), transparent 70%); }}
.cl-coin {{ display:inline-flex; align-items:center; justify-content:center; border-radius:50%; color:#fff; font-weight:800; flex:0 0 auto; box-shadow: 0 4px 14px rgba(0,0,0,.25); }}
.cl-avatar {{ display:inline-flex; align-items:center; justify-content:center; border-radius:50%; font-weight:800; color:#fff; background: linear-gradient(135deg, var(--accent2), var(--accent)); box-shadow: 0 0 0 2px color-mix(in srgb, var(--accent) 40%, transparent); }}
.cl-user {{ display:flex; align-items:center; gap:10px; justify-content:flex-end; padding-top:2px; }}
.cl-user .n {{ font-weight:700; font-size:.9rem; line-height:1.1; }} .cl-user .r {{ font-size:.72rem; color: var(--muted); }}
.cl-stats {{ display:grid; grid-template-columns: repeat(4, minmax(0,1fr)); gap:14px; margin: 4px 0 16px 0; }}
.cl-stat {{ display:flex; align-items:center; gap:14px; padding:14px 16px; border-radius:16px; border:1px solid var(--border); background: var(--glass); box-shadow: var(--shadow); position:relative; overflow:hidden; min-width:0; }}
.cl-stat .ico {{ width:46px; height:46px; border-radius:50%; display:flex; align-items:center; justify-content:center; font-size:1.3rem; color:#fff; flex:0 0 auto; }}
.cl-stat .lb {{ font-size:.78rem; color: var(--muted); font-weight:600; }} .cl-stat .vl {{ font-size:1.32rem; font-weight:800; letter-spacing:-.02em; font-variant-numeric: tabular-nums; white-space:nowrap; }}
.cl-stat .sb {{ font-size:.76rem; font-weight:700; }}
.cl-stat.up {{ background: linear-gradient(135deg, color-mix(in srgb, var(--up) 16%, transparent), transparent 70%), var(--glass); border-color: color-mix(in srgb, var(--up) 35%, var(--border)); }}
.cl-stat.down {{ background: linear-gradient(135deg, color-mix(in srgb, var(--down) 16%, transparent), transparent 70%), var(--glass); border-color: color-mix(in srgb, var(--down) 35%, var(--border)); }}
.cl-stat.vol {{ background: linear-gradient(135deg, rgba(139,92,246,.18), transparent 70%), var(--glass); border-color: rgba(139,92,246,.35); }}
.cl-stat svg.spark2 {{ position:absolute; right:12px; bottom:10px; opacity:.95; }}
.cl-panel {{ border-radius:16px; border:1px solid var(--border); background: var(--glass); box-shadow: var(--shadow); padding: 14px 16px; margin-bottom: 14px; position:relative; overflow:hidden; }}
.cl-panel .ph {{ display:flex; align-items:center; justify-content:space-between; gap:10px; margin-bottom:10px; }}
.cl-panel .pt {{ font-weight:800; font-size:1.02rem; letter-spacing:-.01em; display:flex; align-items:center; gap:8px; }}
.cl-panel .pt small {{ color: var(--muted); font-weight:600; font-size:.8rem; }}
.cl-chips {{ display:flex; flex-wrap:wrap; gap:8px; margin: 4px 0 4px 0; }}
.cl-chips span {{ display:inline-flex; align-items:center; gap:7px; padding:4px 12px; border-radius:999px; font-size:.78rem; font-weight:600; background: var(--panel2); border:1px solid var(--border); }}
.cl-chips i {{ width:9px; height:9px; border-radius:50%; display:inline-block; }}
.cl-sig {{ text-align:left; }}
.cl-sig.buy {{ background: linear-gradient(135deg, color-mix(in srgb, var(--up) 20%, transparent), transparent 62%), var(--glass); border-color: color-mix(in srgb, var(--up) 55%, var(--border)); box-shadow: 0 10px 40px color-mix(in srgb, var(--up) 16%, transparent); }}
.cl-sig.sell {{ background: linear-gradient(135deg, color-mix(in srgb, var(--down) 20%, transparent), transparent 62%), var(--glass); border-color: color-mix(in srgb, var(--down) 55%, var(--border)); box-shadow: 0 10px 40px color-mix(in srgb, var(--down) 16%, transparent); }}
.cl-sig.wait {{ background: linear-gradient(135deg, color-mix(in srgb, var(--warn) 18%, transparent), transparent 62%), var(--glass); border-color: color-mix(in srgb, var(--warn) 50%, var(--border)); }}
.cl-sig .row {{ display:flex; align-items:center; gap:14px; margin: 6px 0 10px 0; }}
.cl-sig .arrow {{ width:62px; height:62px; border-radius:50%; display:flex; align-items:center; justify-content:center; font-size:2rem; color:#fff; flex:0 0 auto; }}
.cl-sig.buy .arrow {{ background: linear-gradient(135deg,#3be08a,#12a366); box-shadow: 0 0 26px color-mix(in srgb, var(--up) 55%, transparent); }}
.cl-sig.sell .arrow {{ background: linear-gradient(135deg,#ff7a86,#e0364a); box-shadow: 0 0 26px color-mix(in srgb, var(--down) 55%, transparent); }}
.cl-sig.wait .arrow {{ background: linear-gradient(135deg,#ffd166,#e6a000); box-shadow: 0 0 26px color-mix(in srgb, var(--warn) 55%, transparent); }}
.cl-sig .word {{ font-size:2.1rem; font-weight:800; line-height:1; letter-spacing:-.02em; }}
.cl-sig.buy .word {{ color: var(--up); }} .cl-sig.sell .word {{ color: var(--down); }} .cl-sig.wait .word {{ color: var(--warn); }}
.cl-sig .pr {{ font-size:.86rem; font-weight:600; margin-top:3px; }}
.cl-sig ul {{ list-style:none; margin:0; padding:0; }} .cl-sig li {{ font-size:.84rem; padding:2px 0; display:flex; gap:8px; align-items:center; }}
.cl-sig li::before {{ content:""; width:8px; height:8px; border-radius:50%; background: var(--up); flex:0 0 auto; }}
.cl-sig.sell li::before {{ background: var(--down); }} .cl-sig.wait li::before {{ background: var(--warn); }}
.cl-sig .meta {{ font-size:.72rem; color: var(--muted); margin-top:6px; }}
.cl-bal .lbl {{ text-align:center; color: var(--muted); font-size:.82rem; font-weight:600; }}
.cl-bal .amt {{ text-align:center; font-size:1.7rem; font-weight:800; letter-spacing:-.02em; font-variant-numeric: tabular-nums; }}
.cl-bal .chg {{ font-size:.8rem; font-weight:700; margin-left:6px; }}
.cl-wl {{ display:flex; flex-direction:column; }}
.cl-wl .r {{ display:grid; grid-template-columns: 34px 1fr auto 74px; gap:10px; align-items:center; padding:8px 0; border-bottom:1px solid color-mix(in srgb, var(--border) 60%, transparent); }}
.cl-wl .r:last-child {{ border-bottom:none; }} .cl-wl .r.sel {{ background: color-mix(in srgb, var(--accent) 8%, transparent); border-radius:10px; }}
.cl-wl .s {{ font-weight:700; }} .cl-wl .p {{ font-weight:700; font-variant-numeric: tabular-nums; text-align:right; }}
.cl-pill {{ display:inline-block; text-align:center; padding:3px 8px; border-radius:8px; font-size:.78rem; font-weight:700; min-width:64px; }}
.cl-pill.up {{ background: color-mix(in srgb, var(--up) 16%, transparent); color: var(--up); }} .cl-pill.down {{ background: color-mix(in srgb, var(--down) 16%, transparent); color: var(--down); }}
.cl-strip {{ display:grid; grid-template-columns: repeat(3, minmax(0,1fr)); gap:12px; }}
.cl-tile {{ display:flex; align-items:center; gap:12px; padding:12px 14px; border-radius:14px; border:1px solid var(--border); background: var(--glass); min-width:0; }}
.cl-tile .i {{ width:42px; height:42px; border-radius:12px; display:flex; align-items:center; justify-content:center; font-size:1.3rem; background: color-mix(in srgb, var(--accent) 18%, transparent); flex:0 0 auto; }}
.cl-tile b {{ display:block; font-size:.9rem; }} .cl-tile span {{ font-size:.76rem; color: var(--muted); }}
.cl-news .n {{ display:flex; gap:12px; padding:9px 0; border-bottom:1px solid color-mix(in srgb, var(--border) 60%, transparent); }} .cl-news .n:last-child {{ border-bottom:none; }}
.cl-news a {{ color: var(--text) !important; text-decoration:none; font-weight:600; font-size:.88rem; line-height:1.3; }} .cl-news a:hover {{ color: var(--accent2) !important; }}
.cl-news .m {{ font-size:.72rem; color: var(--muted); margin-top:3px; }}
.cl-news .dot {{ width:9px; height:9px; border-radius:50%; margin-top:5px; flex:0 0 auto; }}
.cl-legend {{ display:flex; flex-direction:column; gap:10px; justify-content:center; height:100%; }}
.cl-legend div {{ display:flex; align-items:center; gap:8px; font-weight:600; font-size:.9rem; }} .cl-legend i {{ width:10px; height:10px; border-radius:50%; display:inline-block; }}
.cl-promo {{ border-radius:16px; padding:14px 14px; margin: 10px 0; border:1px solid color-mix(in srgb, var(--accent) 45%, var(--border)); background: radial-gradient(160px 120px at 100% 0%, color-mix(in srgb, var(--accent) 38%, transparent), transparent), linear-gradient(135deg, color-mix(in srgb, var(--accent) 16%, var(--panel)), var(--panel)); }}
.cl-promo b {{ display:block; font-size:1.02rem; line-height:1.15; letter-spacing:-.01em; }} .cl-promo span {{ font-size:.76rem; color: var(--muted); }}
.cl-side-user {{ display:flex; align-items:center; gap:10px; padding:10px; border-radius:14px; border:1px solid var(--border); background: var(--glass); margin: 8px 0; }}
.cl-side-user .n {{ font-weight:700; font-size:.88rem; line-height:1.1; }} .cl-side-user .r {{ font-size:.72rem; color: var(--muted); }}
.cl-brand .tg {{ text-transform:none; letter-spacing:.02em; font-size:.72rem; }}
[data-testid="stTextInput"].cl-search input {{ border-radius: 999px !important; }}

[data-testid="stSidebar"] [aria-label="Theme"] {{ flex-direction: row !important; gap: 6px; }}
[data-testid="stSidebar"] [aria-label="Theme"] > div {{ flex: 1 1 0; width: auto !important; }}
[data-testid="stSidebar"] [aria-label="Theme"] label {{ justify-content: center; padding: 8px 6px !important; width: 100% !important; box-sizing: border-box; }}
.cl-wl .r {{ grid-template-columns: 32px minmax(0,1fr) auto auto !important; }}
.cl-wl .p {{ font-size: .88rem; }}
.cl-wl .cl-pill {{ min-width: 0; padding: 3px 7px; font-size: .74rem; }}
[data-testid="stPopover"] > button, [data-testid="stPopoverButton"] {{ background: var(--glass) !important; color: var(--text) !important; border: 1px solid var(--border) !important; border-radius: 10px !important; }}
[data-testid="stPopover"] > button *, [data-testid="stPopoverButton"] * {{ color: var(--text) !important; }}
div[data-testid="stPopoverBody"], [data-baseweb="popover"] > div {{ background: var(--panel) !important; border: 1px solid var(--border) !important; border-radius: 14px !important; }}
.cl-wl .r {{ grid-template-columns: 34px minmax(0,1fr) auto !important; }}
.cl-wl .m {{ display:flex; flex-direction:column; line-height:1.15; min-width:0; }}
.cl-wl .m .p {{ text-align:left; font-size:.8rem; font-weight:600; color: var(--muted); }}
.cl-wl .m .s {{ font-size:.95rem; }}
.cl-table td.c, .cl-table th.c {{ text-align:right; }}
/* ===== responsive ===== */
@media (max-width: 1100px) {{
  [data-testid="stHorizontalBlock"]:not([data-testid="stColumn"] [data-testid="stHorizontalBlock"]) {{ flex-wrap: wrap !important; }}
  [data-testid="stHorizontalBlock"]:not([data-testid="stColumn"] [data-testid="stHorizontalBlock"]) > [data-testid="stColumn"] {{ min-width: calc(50% - 1rem) !important; flex: 1 1 calc(50% - 1rem) !important; }}
  [data-testid="stHorizontalBlock"]:has(.cl-m-chart) > [data-testid="stColumn"]:first-child, [data-testid="stHorizontalBlock"]:has(.cl-m-over) > [data-testid="stColumn"]:first-child {{ min-width: 100% !important; flex: 1 1 100% !important; }}
  .cl-stats {{ grid-template-columns: repeat(2, minmax(0,1fr)); }}
  .cl-strip {{ grid-template-columns: 1fr; }}
  .cl-hero .t, .cl-hero.left .t {{ font-size: 2.4rem; }}
}}
@media (max-width: 700px) {{
  .block-container {{ padding: 1.2rem .8rem 3rem .8rem !important; }}
  [data-testid="stHorizontalBlock"]:not([data-testid="stColumn"] [data-testid="stHorizontalBlock"]) > [data-testid="stColumn"] {{ min-width: 100% !important; flex: 1 1 100% !important; }}
  [data-testid="stHorizontalBlock"]:has(.cl-m-btns) > [data-testid="stColumn"] {{ min-width: calc(50% - .5rem) !important; flex: 1 1 calc(50% - .5rem) !important; }}
  .cl-stats {{ grid-template-columns: 1fr; gap: 10px; }}
  .cl-stat .vl {{ font-size: 1.2rem; }}
  .cl-hero .t, .cl-hero.left .t {{ font-size: 2rem; }}
  .cl-livebar .big {{ font-size: 1.7rem; }}
  .stApp h2 {{ font-size: 1.5rem; }}
  div[data-testid="stMetricValue"] p {{ font-size: 1.15rem; }}
  .cl-wl .r {{ grid-template-columns: 30px 1fr auto 62px; gap:8px; }}
  .cl-pill {{ min-width: 56px; }}
}}
/* ===== v3: sections, compact tables, probability bar, credit, calmer refresh ===== */
.cl-sect {{ font-weight:800; font-size:1.02rem; letter-spacing:-.01em; margin:2px 0 8px 2px; display:flex; align-items:center; gap:9px; }}
.cl-sect::before {{ content:""; width:4px; height:1.05em; border-radius:2px; background: linear-gradient(var(--accent2), var(--accent)); }}
table.cl-compact th {{ padding:8px 7px; font-size:.64rem; letter-spacing:.05em; }}
table.cl-compact td {{ padding:7px 7px; font-size:.8rem; line-height:1.25; }}
table.cl-compact td:first-child, table.cl-compact th:first-child {{ padding-left:10px; width:1%; }}
.cl-prob {{ height:10px; border-radius:6px; background: color-mix(in srgb, var(--border) 80%, transparent); overflow:hidden; margin-top:6px; }}
.cl-prob > div {{ height:100%; border-radius:6px; background: linear-gradient(90deg, var(--accent), var(--accent2)); }}
.cl-credit {{ display:flex; align-items:center; gap:10px; padding:10px; border-radius:14px; border:1px solid color-mix(in srgb, var(--accent) 40%, var(--border)); background: linear-gradient(135deg, color-mix(in srgb, var(--accent) 12%, transparent), transparent), var(--glass); margin: 8px 0; }}
.cl-credit .k {{ font-size:.62rem; color: var(--muted); text-transform:uppercase; letter-spacing:.1em; }}
.cl-credit .n {{ font-weight:800; font-size:.92rem; line-height:1.15; }} .cl-credit .r {{ font-size:.7rem; color: var(--accent2); font-weight:600; }}
.cl-topbar .cl-brand {{ margin:0; }} .cl-topbar .cl-brand .tg {{ margin-top:2px; }}
.stButton > button, .stFormSubmitButton > button {{ min-height: 42px; }}
/* Streamlit fades elements while they re-run, which makes live-updating parts look like the whole page is reloading */
[data-stale="true"], [data-testid="stElementContainer"][data-stale="true"] {{ opacity: 1 !important; transition: none !important; }}
.cl-foot b {{ color: var(--text); }}
@media (max-width: 1100px) {{ table.cl-compact td, table.cl-compact th {{ padding:6px 5px; }} }}

/* ===== v4: header / sidebar behaviour, theme toggle, mobile ===== */
.cl-sidebrand {{ padding: 4px 2px 14px; margin-bottom: 6px; border-bottom: 1px solid var(--border); }}
[data-testid="stColumn"]:has(.cl-themecol) button {{ width: 44px; height: 44px; min-height: 44px; padding: 0; border-radius: 50%; border: 0;
  background: linear-gradient(135deg, var(--accent), var(--accent2)); color: #fff;
  box-shadow: 0 6px 18px color-mix(in srgb, var(--accent) 45%, transparent); transition: transform .35s ease, box-shadow .2s; }}
[data-testid="stColumn"]:has(.cl-themecol) button:hover {{ transform: rotate(180deg) scale(1.06); }}
[data-testid="stColumn"]:has(.cl-themecol) button span, [data-testid="stColumn"]:has(.cl-themecol) button p {{ font-size: 1.45rem; line-height: 1; color: #fff; }}
.cl-side-user {{ display: none; }}
@media (max-width: 768px) {{
  .cl-side-user {{ display: flex; }}
  .cl-topbar .cl-brand .tg {{ display: none; }}
}}

/* ===== v5: header as a grid (one row, any width), brand hidden while the sidebar is open ===== */
[data-testid="stHorizontalBlock"]:has(.cl-topbar) {{ display:grid !important; grid-template-columns: auto minmax(0,1fr) auto auto; column-gap:0 !important; align-items:center; }}
[data-testid="stHorizontalBlock"]:has(.cl-topbar) > [data-testid="stColumn"] {{ width:auto !important; min-width:0 !important; flex:none !important; }}
[data-testid="stHorizontalBlock"]:has(.cl-topbar) > [data-testid="stColumn"]:nth-child(1) {{ grid-column:1; margin-right:.9rem; }}
[data-testid="stHorizontalBlock"]:has(.cl-topbar) > [data-testid="stColumn"]:nth-child(2) {{ grid-column:2; }}
[data-testid="stHorizontalBlock"]:has(.cl-topbar) > [data-testid="stColumn"]:nth-child(3) {{ grid-column:3; margin:0 .75rem; }}
[data-testid="stHorizontalBlock"]:has(.cl-topbar) > [data-testid="stColumn"]:nth-child(4) {{ grid-column:4; }}
[data-testid="stHorizontalBlock"]:has(.cl-topbar) > [data-testid="stColumn"]:nth-child(3) {{ width:44px !important; flex:none !important; }}
[data-testid="stColumn"]:has(.cl-themecol) button {{ min-width:44px; aspect-ratio:1/1; flex:none; }}
/* sidebar open (aria-expanded, or no 'expand sidebar' control in the page) -> the logo lives in the sidebar, the search bar takes its place */
.stApp:has(section[data-testid="stSidebar"][aria-expanded="true"]) [data-testid="stColumn"]:has(.cl-topbar),
.stApp:has([data-testid="stSidebar"]):not(:has([data-testid="stExpandSidebarButton"], [data-testid="stSidebarCollapsedControl"], [data-testid="collapsedControl"])) [data-testid="stColumn"]:has(.cl-topbar) {{ display:none !important; }}
.cl-sig .arrow {{ width:54px; height:54px; font-size:1.7rem; }} .cl-sig .word {{ font-size:1.9rem; }}
.cl-sig .row {{ flex-wrap: wrap; gap:12px; }}
.cl-wl .p, .cl-wl .s {{ white-space: nowrap; }}
@media (max-width: 768px) {{
  [data-testid="stHorizontalBlock"]:has(.cl-topbar) {{ grid-template-columns: minmax(0,1fr) 48px !important; row-gap:.6rem !important; margin-top:1.6rem; }}
  [data-testid="stHorizontalBlock"]:has(.cl-topbar) > [data-testid="stColumn"]:nth-child(1) {{ grid-column:1; grid-row:1; margin:0; }}
  [data-testid="stHorizontalBlock"]:has(.cl-topbar) > [data-testid="stColumn"]:nth-child(3) {{ grid-column:2; grid-row:1; margin:0; justify-self:end; }}
  [data-testid="stHorizontalBlock"]:has(.cl-topbar) > [data-testid="stColumn"]:nth-child(2) {{ grid-column:1 / -1; grid-row:2; }}
  [data-testid="stHorizontalBlock"]:has(.cl-topbar) > [data-testid="stColumn"]:nth-child(4) {{ display:none !important; }}
}}

</style>"""


def deco_svg() -> str:
    """Abstract glass-dashboard illustration for the login page. Decorative only - contains no prices or data."""
    cs = ""
    for i in range(15):
        x = 232 + i * 30
        yl = 250 - (x - 205) * 0.2536
        h = 16 + (i * 7) % 18
        up = i % 4 != 1
        top = yl - h / 2 + (5 if not up else -5) - 6
        col = "var(--up)" if up else "var(--down)"
        cs += (f'<line x1="{x + 6:.0f}" y1="{top - 9:.0f}" x2="{x + 6:.0f}" y2="{top + h + 9:.0f}" style="stroke:{col}" stroke-width="1.5"/>'
               f'<rect x="{x}" y="{top:.0f}" width="12" height="{h}" rx="2" style="fill:{col}" opacity=".9"/>')
    return (
        '<svg viewBox="0 0 720 300" width="100%" xmlns="http://www.w3.org/2000/svg" role="img" aria-label="decorative dashboard illustration">'
        '<defs><linearGradient id="dgA" x1="0" y1="0" x2="0" y2="1"><stop offset="0" style="stop-color:var(--accent);stop-opacity:.35"/>'
        '<stop offset="1" style="stop-color:var(--accent);stop-opacity:0"/></linearGradient>'
        '<filter id="dgB"><feGaussianBlur stdDeviation="4"/></filter></defs>'
        '<rect x="8" y="8" width="704" height="284" rx="20" style="fill:var(--panel);stroke:var(--border)" stroke-width="1.5" opacity=".92"/>'
        '<rect x="8" y="8" width="704" height="40" rx="20" style="fill:var(--panel2)"/>'
        '<circle cx="34" cy="28" r="5" style="fill:var(--down)"/><circle cx="52" cy="28" r="5" style="fill:var(--warn)"/><circle cx="70" cy="28" r="5" style="fill:var(--up)"/>'
        '<rect x="24" y="64" width="150" height="212" rx="14" style="fill:var(--panel2);stroke:var(--border)"/>'
        '<rect x="38" y="82" width="86" height="10" rx="5" style="fill:var(--accent)"/>'
        '<rect x="38" y="108" width="110" height="8" rx="4" style="fill:var(--border)"/><rect x="38" y="128" width="96" height="8" rx="4" style="fill:var(--border)"/>'
        '<rect x="38" y="148" width="118" height="8" rx="4" style="fill:var(--border)"/><rect x="38" y="168" width="80" height="8" rx="4" style="fill:var(--border)"/>'
        '<rect x="190" y="64" width="150" height="46" rx="12" style="fill:var(--panel2);stroke:var(--border)"/>'
        '<rect x="202" y="76" width="50" height="8" rx="4" style="fill:var(--muted)" opacity=".5"/><rect x="202" y="92" width="86" height="10" rx="5" style="fill:var(--accent2)"/>'
        '<rect x="352" y="64" width="150" height="46" rx="12" style="fill:var(--panel2);stroke:var(--border)"/>'
        '<rect x="364" y="76" width="50" height="8" rx="4" style="fill:var(--muted)" opacity=".5"/><rect x="364" y="92" width="86" height="10" rx="5" style="fill:var(--up)"/>'
        '<rect x="514" y="64" width="182" height="46" rx="12" style="fill:var(--panel2);stroke:var(--border)"/>'
        '<rect x="526" y="76" width="50" height="8" rx="4" style="fill:var(--muted)" opacity=".5"/><rect x="526" y="92" width="110" height="10" rx="5" style="fill:var(--accent)"/>'
        '<rect x="190" y="124" width="506" height="152" rx="14" style="fill:var(--panel2);stroke:var(--border)"/>'
        '<path d="M205 250 C 260 240, 290 235, 330 222 S 400 205, 440 190 S 520 170, 560 150 S 640 140, 686 128 L 686 270 L 205 270 Z" fill="url(#dgA)"/>'
        '<path d="M205 250 C 260 240, 290 235, 330 222 S 400 205, 440 190 S 520 170, 560 150 S 640 140, 686 128" fill="none" '
        'style="stroke:var(--accent2)" stroke-width="5" opacity=".55" filter="url(#dgB)"/>'
        '<path d="M205 250 C 260 240, 290 235, 330 222 S 400 205, 440 190 S 520 170, 560 150 S 640 140, 686 128" fill="none" '
        'style="stroke:var(--accent2)" stroke-width="2.4" stroke-linecap="round"/>'
        '<g>' + cs + '</g>'
        '</svg>')


COIN_STYLE = {"BTC": ("linear-gradient(135deg,#ffb347,#f7931a)", "\u20bf"), "ETH": ("linear-gradient(135deg,#8ea2ff,#5a6ee8)", "\u039e"),
              "BNB": ("linear-gradient(135deg,#ffd75a,#e6a900)", "\u25c6"), "SOL": ("linear-gradient(135deg,#9945ff,#14f195)", "S"),
              "XRP": ("linear-gradient(135deg,#4a525c,#23292f)", "\u2715"), "ADA": ("linear-gradient(135deg,#2a6df4,#0033ad)", "\u20b3"),
              "LTC": ("linear-gradient(135deg,#d8d8d8,#9aa0a6)", "\u0141")}


def coin_icon(symbol: str, size: int = 34) -> str:
    base = symbol[:-4] if symbol.endswith("USDT") else symbol
    bg, glyph = COIN_STYLE.get(base, ("linear-gradient(135deg,#ff9a3d,#ff6a1a)", base[:1]))
    return (f'<span class="cl-coin" style="width:{size}px;height:{size}px;background:{bg};font-size:{int(size * 0.5)}px">{html.escape(glyph)}</span>')


def time_ago(dt) -> str:
    from datetime import datetime, timezone
    secs = max(0, int((datetime.now(timezone.utc) - dt).total_seconds()))
    if secs < 3600:
        return f"{max(1, secs // 60)}m ago"
    if secs < 86400:
        return f"{secs // 3600}h ago"
    return f"{secs // 86400}d ago"


def avatar_html(name: str, size: int = 38) -> str:
    return f'<span class="cl-avatar" style="width:{size}px;height:{size}px;font-size:{int(size * 0.42)}px">{html.escape((name or "?")[:1].upper())}</span>'


def inject_css(theme: str) -> None:
    st.markdown(_css(theme), unsafe_allow_html=True)


def is_dark(theme: str) -> bool:
    return theme != "light"


def esc(x) -> str:
    return html.escape(str(x))


def _supports(fn, name: str) -> bool:
    try:
        return name in inspect.signature(fn).parameters
    except (TypeError, ValueError):
        return False


def plot(fig, key=None):
    """Plotly chart that stretches to the container on old and new Streamlit versions."""
    kw = {"width": "stretch"} if _supports(st.plotly_chart, "width") else {"use_container_width": True}
    st.plotly_chart(fig, key=key, config={"displaylogo": False, "scrollZoom": True}, **kw)


def chip(signal) -> str:
    cls = {"BUY": "buy", "SELL": "sell", "WAIT": "wait"}.get(signal, "err")
    return f'<span class="cl-chip {cls}">{esc(signal or "N/A")}</span>'


def fmt_price(p) -> str:
    if p is None:
        return "-"
    p = float(p)
    if p >= 1000:
        return f"{p:,.2f}"
    if p >= 10:
        return f"{p:,.3f}"
    if p >= 1:
        return f"{p:,.4f}"
    return f"{p:.5f}"


def fmt_big(x) -> str:
    x = float(x)
    for unit, div in (("B", 1e9), ("M", 1e6), ("K", 1e3)):
        if abs(x) >= div:
            return f"{x / div:,.2f}{unit}"
    return f"{x:,.2f}"


def pct_html(x, digits=2) -> Raw:
    cls = "cl-up" if x >= 0 else "cl-down"
    return Raw(f'<span class="{cls}">{x:+.{digits}f}%</span>')


def money_html(x, digits=2) -> Raw:
    cls = "cl-up" if x >= 0 else "cl-down"
    return Raw(f'<span class="{cls}">{x:+,.{digits}f}</span>')


def html_table(df, max_rows: int = 300) -> str:
    if df is None or len(df) == 0:
        return '<div class="cl-card cl-muted">Nothing to show yet.</div>'
    head = "".join(f"<th>{esc(c)}</th>" for c in df.columns)
    rows = []
    for _, r in df.head(max_rows).iterrows():
        cells = "".join("<td>" + (str(v)[len(_RAW):] if isinstance(v, str) and v.startswith(_RAW) else esc(v)) + "</td>" for v in r.tolist())
        rows.append(f"<tr>{cells}</tr>")
    return f'<div class="cl-table-wrap"><table class="cl-table"><thead><tr>{head}</tr></thead><tbody>{"".join(rows)}</tbody></table></div>'


def show_table(df, max_rows: int = 300) -> None:
    st.markdown(html_table(df, max_rows), unsafe_allow_html=True)


def card(title: str, body: str) -> None:
    st.markdown(f'<div class="cl-card"><h4>{esc(title)}</h4>{body}</div>', unsafe_allow_html=True)


def api_error(msg: str) -> None:
    st.error("Live market data is unavailable right now.")
    st.markdown(f'<div class="cl-card cl-muted">{esc(msg)}<br><br>No prices are shown because nothing was received from Binance. '
                'Check your internet connection, VPN/firewall, or whether Binance is accessible from this location '
                '(some cloud hosts are blocked - running locally avoids this).</div>', unsafe_allow_html=True)
