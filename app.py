"""ColdRevoke — read-only wallet approval audit dashboard.

Design direction: a "vault terminal" for self-custody users (hardware-wallet
holders, DeFi power users, security researchers).  Dark, precise, monospace
data, calm emerald trust accent and a single red reserved for real risk.
Everything on screen is read-only by construction: no wallet connection, no
signing, no broadcasting.
"""

from __future__ import annotations

import base64
import html
import io

import qrcode.constants
import streamlit as st
from PIL import Image
from qrcode import QRCode
from web3 import Web3

from coldrevoke_core import (
    ASSETS,
    CHAINS,
    NFT_COLLECTIONS,
    SPENDERS,
    build_revoke_uri,
    compute_risk_score,
    scan_chain,
)

st.set_page_config(
    page_title="ColdRevoke · Read-only approval auditor",
    page_icon="◼",
    layout="wide",
    initial_sidebar_state="collapsed",
)

# --------------------------------------------------------------------------- #
# Small helpers
# --------------------------------------------------------------------------- #


def esc(value: object) -> str:
    return html.escape(str(value), quote=True)


def short_addr(addr: str) -> str:
    if not addr:
        return ""
    return f"{addr[:6]}…{addr[-4:]}"


def qr_image(data: str) -> Image.Image:
    qr = QRCode(
        version=None,
        error_correction=qrcode.constants.ERROR_CORRECT_H,
        box_size=14,
        border=2,
    )
    qr.add_data(data)
    qr.make(fit=True)
    return qr.make_image(fill_color="#000000", back_color="#ffffff").convert("RGB")


def png_bytes(image: Image.Image) -> bytes:
    buffer = io.BytesIO()
    image.save(buffer, format="PNG")
    return buffer.getvalue()


def risk_score(report: dict) -> int:
    """Use the core score; tolerate a mocked report without risks."""
    try:
        return int(compute_risk_score(report))
    except (KeyError, TypeError, ValueError):
        return 100


def registry_counts(chain_key: str) -> tuple[int, int, int]:
    tokens = len(ASSETS.get(chain_key, {}))
    spenders = len(SPENDERS.get(chain_key, {}))
    nfts = len(NFT_COLLECTIONS.get(chain_key, {}))
    return tokens, spenders, nfts


def explorer_link(report: dict, address: str) -> str:
    return f"{report['explorer']}/address/{address}"


# --------------------------------------------------------------------------- #
# Design system
# --------------------------------------------------------------------------- #

CSS = """
@import url('https://fonts.googleapis.com/css2?family=Space+Grotesk:wght@400;500;600;700&family=Inter:wght@400;500;600;700&family=JetBrains+Mono:wght@400;500;600&display=swap');

:root {
  --bg: #000000;
  --bg-2: #0a0a0a;
  --surface: #0d0d0d;
  --surface-2: #141414;
  --surface-3: #1c1c1c;
  --line: #1f1f1f;
  --line-2: #333333;
  --text: #fafafa;
  --muted: #a3a3a3;
  --faint: #6e6e6e;
  --accent: #ffffff;
  --accent-strong: #ffffff;
  --accent-dim: rgba(255, 255, 255, .08);
  --accent-line: rgba(255, 255, 255, .34);
  --warn: #d4d4d4;
  --warn-dim: rgba(255, 255, 255, .06);
  --warn-line: rgba(255, 255, 255, .24);
  --risk: #ffffff;
  --risk-strong: #ffffff;
  --risk-dim: rgba(255, 255, 255, .10);
  --risk-line: rgba(255, 255, 255, .55);
  --display: 'Space Grotesk', 'Inter', system-ui, sans-serif;
  --mono: 'JetBrains Mono', ui-monospace, 'SF Mono', Menlo, monospace;
  --sans: 'Inter', system-ui, -apple-system, 'Segoe UI', sans-serif;
  --radius: 14px;
}

*, *::before, *::after { box-sizing: border-box; }

html, body, .stApp, [data-testid="stAppViewContainer"] {
  background: var(--bg) !important;
  color: var(--text);
  font-family: var(--sans);
  -webkit-font-smoothing: antialiased;
}
[data-testid="stAppViewContainer"] {
  background-image:
    radial-gradient(900px 420px at 85% -10%, rgba(255, 255, 255, .055), transparent 62%) !important;
  background-attachment: fixed !important;
}
[data-testid="stHeader"], [data-testid="stToolbar"] {
  background: transparent !important;
}
[data-testid="stToolbar"] { visibility: hidden; }
[data-testid="stDecoration"], [data-testid="stStatusWidget"] { display: none !important; }
.block-container {
  max-width: 1180px !important;
  padding: 28px 32px 56px !important;
}
[data-testid="stVerticalBlock"] { gap: 14px !important; }
[data-testid="stElementContainer"] { margin: 0 !important; }
hr { display: none; }
::selection { background: rgba(255, 255, 255, .25); color: #fff; }

/* ---------- Top bar ---------- */
.topbar {
  display: flex; align-items: center; justify-content: space-between;
  gap: 16px; padding: 4px 2px 18px;
  border-bottom: 1px solid var(--line);
  margin-bottom: 8px;
}
.brand, .brand:hover, .brand:visited {
  display: flex; align-items: center; gap: 11px;
  text-decoration: none !important; color: var(--text) !important;
}
.brand-name {
  font-family: var(--display);
  font-weight: 700; font-size: 1.08rem; letter-spacing: .22em;
  color: var(--text); text-decoration: none !important;
  text-transform: uppercase;
}
.top-status {
  display: flex; align-items: center; gap: 24px;
  font-family: var(--mono); font-size: .68rem; letter-spacing: .14em;
  text-transform: uppercase;
}
.nav-link, .nav-link:visited {
  color: var(--muted) !important; text-decoration: none !important; position: relative;
  padding-bottom: 3px; transition: color .15s ease; font-weight: 500;
}
.nav-link:hover { color: var(--text) !important; }
.nav-link:focus-visible { outline: 1px solid var(--text); outline-offset: 3px; border-radius: 2px; }
.nav-link::after {
  content: ''; position: absolute; left: 0; right: 0; bottom: -2px; height: 1px;
  background: var(--text); transform: scaleX(0); transform-origin: left;
  transition: transform .2s ease;
}
.nav-link:hover::after { transform: scaleX(1); }
.pulse {
  width: 6px; height: 6px; border-radius: 50%; background: var(--text);
  box-shadow: 0 0 0 0 rgba(255, 255, 255, .5);
  animation: pulse 2.4s infinite;
}
@keyframes pulse {
  0% { box-shadow: 0 0 0 0 rgba(255, 255, 255, .45); }
  70% { box-shadow: 0 0 0 7px rgba(255, 255, 255, 0); }
  100% { box-shadow: 0 0 0 0 rgba(255, 255, 255, 0); }
}

/* ---------- Hero ---------- */
.hero {
  display: grid; grid-template-columns: 1.25fr .75fr; gap: 44px;
  align-items: center; padding: 46px 0 40px;
}
.hero-kicker {
  display: inline-flex; align-items: center; gap: 8px;
  font-family: var(--mono); font-size: .68rem; letter-spacing: .18em;
  text-transform: uppercase; color: var(--muted);
  margin-bottom: 18px;
}
.hero-kicker::before {
  content: ''; width: 22px; height: 1px; background: var(--text);
}
.hero h1 {
  font-family: var(--display);
  font-size: clamp(2.5rem, 5vw, 4.1rem); font-weight: 700;
  line-height: 1.0; letter-spacing: -.045em; margin: 0 0 22px;
  color: var(--text);
}
.hero h1 .dim { color: var(--muted); font-weight: 400; }
.hero p {
  color: var(--muted); font-size: 1.02rem; line-height: 1.65;
  max-width: 560px; margin: 0 0 26px;
}
.hero-points { display: flex; flex-wrap: wrap; gap: 10px; }
.hero-point {
  display: inline-flex; align-items: center; gap: 8px;
  height: 34px; padding: 0 14px; border-radius: 999px;
  border: 1px solid var(--line-2); background: transparent;
  font-size: .8rem; font-weight: 500; color: var(--text);
}
.hero-point svg { width: 13px; height: 13px; color: var(--accent); flex: none; }

/* ---------- Hero vault card ---------- */
.vault {
  position: relative; border: 1px solid var(--line-2); border-radius: 18px;
  background: var(--bg-2);
  padding: 20px 22px 18px; overflow: hidden;
  box-shadow: 0 30px 60px -30px rgba(0, 0, 0, .9);
}
.vault::before {
  content: ''; position: absolute; inset: 0;
  background: radial-gradient(420px 140px at 70% 0%, rgba(255, 255, 255, .07), transparent 70%);
  pointer-events: none;
}
.vault-head {
  display: flex; align-items: center; justify-content: space-between;
  font-family: var(--mono); font-size: .64rem; letter-spacing: .16em;
  text-transform: uppercase; color: var(--faint);
  padding-bottom: 14px; border-bottom: 1px solid var(--line);
}
.vault-head .live { color: var(--accent-strong); display: inline-flex; align-items: center; gap: 6px; }
.vault-rows { padding: 14px 0 4px; display: grid; gap: 12px; }
.vault-row { display: flex; align-items: center; justify-content: space-between; gap: 12px; }
.vault-row .k { color: var(--muted); font-size: .82rem; }
.vault-row .v {
  font-family: var(--mono); font-size: .8rem; color: var(--text);
  display: inline-flex; align-items: center; gap: 7px;
}
.vault-row .v.ok { color: var(--accent-strong); }
.vault-row .v svg { width: 12px; height: 12px; }
.vault-foot {
  margin-top: 14px; padding-top: 14px; border-top: 1px solid var(--line);
  font-family: var(--mono); font-size: .66rem; letter-spacing: .08em;
  color: var(--faint); line-height: 1.6;
}

/* ---------- Section headings ---------- */
.section-head {
  display: flex; align-items: center; gap: 12px; margin: 34px 2px 14px;
}
.section-head .n {
  font-family: var(--mono); font-size: .68rem; color: var(--text);
  border: 1px solid var(--line-2); background: transparent;
  border-radius: 6px; padding: 3px 7px; letter-spacing: .08em;
  min-width: 30px; text-align: center;
}
.section-head h2 {
  font-family: var(--display);
  font-size: 1.2rem; font-weight: 600; letter-spacing: -.02em; margin: 0;
  color: var(--text);
}
.section-head .hint {
  margin-left: auto; font-family: var(--mono); font-size: .66rem;
  letter-spacing: .12em; text-transform: uppercase; color: var(--faint);
}

/* ---------- Cards ---------- */
.card {
  background: var(--surface);
  border: 1px solid var(--line); border-radius: var(--radius);
  padding: 24px 26px; margin-bottom: 16px;
  box-shadow: 0 18px 40px -30px rgba(0, 0, 0, .9);
}
.card-title {
  font-family: var(--display);
  font-size: 1.08rem; font-weight: 600; letter-spacing: -.02em;
  margin: 0 0 4px; color: var(--text);
}
.card-sub { color: var(--muted); font-size: .86rem; line-height: 1.55; margin: 0 0 20px; }
.card-sub b { color: var(--text); font-weight: 600; }
.mono { font-family: var(--mono); }

/* ---------- Streamlit widget overrides ---------- */
[data-testid="stForm"] {
  border: none !important; padding: 0 !important; margin: 0 !important;
  background: transparent !important;
}
.stTextInput label, .stSelectbox label {
  color: var(--muted) !important; font-family: var(--mono) !important;
  font-size: .64rem !important; font-weight: 500 !important;
  letter-spacing: .12em !important; text-transform: uppercase !important;
  margin-bottom: 6px !important;
}
[data-testid="stWidgetLabel"] { display: none !important; }
.stTextInput [data-baseweb="input"] {
  background: transparent !important; border: none !important;
  box-shadow: none !important;
}
[data-testid="stTextInput"], [data-testid="stTextInput"] .react-aria-TextField {
  background: transparent !important; border: none !important; box-shadow: none !important;
}
[data-testid="stTextInputRootElement"] {
  background-color: transparent !important;
  border: none !important;
  box-shadow: none !important;
  border-radius: 10px !important;
}
[data-testid="stTextInputRootElement"]:focus-within {
  background-color: transparent !important;
  border: none !important;
  box-shadow: none !important;
}
[data-testid="stTextInputRootElement"] input {
  background-color: var(--surface-2) !important;
}
.stTextInput input {
  height: 48px !important; background-color: var(--surface-2) !important;
  color: var(--text) !important; border: 1px solid var(--line-2) !important;
  border-radius: 10px !important; box-shadow: none !important; outline: none !important;
  font-family: var(--mono) !important; font-size: .82rem !important;
  padding: 0 14px !important;
  transition: border-color .12s ease, box-shadow .12s ease !important;
}
.stTextInput input::placeholder { color: var(--faint) !important; }
[data-testid="stTextInput"] > div, [data-testid="stTextInput"] [data-baseweb="input"] {
  border: none !important; box-shadow: none !important; background: transparent !important;
}
.stTextInput input:focus, .stTextInput input:focus-visible {
  border-color: var(--accent-line) !important; outline: none !important;
  box-shadow: 0 0 0 3px rgba(255, 255, 255, .10) !important;
}
.stSelectbox [data-baseweb="select"] > div,
[data-baseweb="select"] > div {
  height: 48px !important; min-height: 48px !important;
  background-color: var(--bg-2) !important; color: var(--text) !important;
  border: 1px solid var(--line-2) !important; border-radius: 10px !important;
  box-shadow: none !important; padding-left: 12px !important;
}
[data-baseweb="select"] [data-testid="stSelectboxLabel"],
.stSelectbox label { color: var(--muted) !important; }
[data-testid="stSelectbox"] svg { color: var(--muted) !important; }
[data-testid="stSelectbox"] [data-baseweb="select"] div[role="combobox"] {
  background-color: var(--bg-2) !important;
}

/* Streamlit 1.69 uses a React Aria combobox for selectboxes */
[data-testid="stSelectbox"] .react-aria-ComboBox {
  display: flex !important; align-items: center !important; height: 48px !important;
}
[data-testid="stSelectbox"] .react-aria-ComboBox > div {
  height: 48px !important; min-height: 48px !important;
  width: 100% !important;
  background-color: var(--surface-2) !important;
  border: 1px solid var(--line-2) !important;
  border-radius: 10px !important;
  box-shadow: none !important;
  display: flex !important; align-items: center !important;
}
[data-testid="stSelectbox"] .react-aria-ComboBox > div:focus-within {
  border-color: var(--accent-line) !important;
  box-shadow: 0 0 0 3px rgba(255, 255, 255, .10) !important;
}
[data-testid="stSelectbox"] .react-aria-ComboBox input[role="combobox"] {
  height: 46px !important; background: transparent !important;
  color: var(--text) !important; font-family: var(--sans) !important;
  font-size: .88rem !important; padding: 0 8px 0 12px !important;
  border: none !important; box-shadow: none !important;
}
[data-testid="stSelectbox"] .react-aria-ComboBox input::placeholder { color: var(--faint) !important; }
[data-testid="stSelectbox"] .react-aria-ComboBox button[aria-label="Open"] {
  background: transparent !important; border: none !important;
  color: var(--muted) !important; padding-right: 8px !important;
}
.react-aria-Popover, [role="listbox"] {
  background-color: var(--surface-2) !important;
  border: 1px solid var(--line-2) !important; border-radius: 10px !important;
  box-shadow: 0 24px 48px -20px rgba(0, 0, 0, .9) !important;
}
.react-aria-Popover [role="option"], [role="listbox"] [role="option"] {
  color: var(--text) !important; background: transparent !important;
  font-size: .88rem !important; padding: 8px 12px !important;
}
.react-aria-Popover [role="option"]:hover, .react-aria-Popover [role="option"][data-focused],
.react-aria-Popover [role="option"][aria-selected="true"] {
  background: var(--surface-3) !important; color: var(--accent-strong) !important;
}
.stSelectbox [data-baseweb="select"] span { color: var(--text) !important; }
.stSelectbox [data-baseweb="select"] svg { color: var(--muted) !important; }
.stSelectbox [data-baseweb="select"] > div:focus-within {
  border-color: var(--accent-line) !important;
  box-shadow: 0 0 0 3px rgba(255, 255, 255, .10) !important;
}
[data-baseweb="popover"] [role="listbox"] {
  background: var(--surface-2) !important; border: 1px solid var(--line-2) !important;
  border-radius: 10px !important;
}
[data-baseweb="popover"] [role="option"] { background: transparent !important; color: var(--text) !important; }
[data-baseweb="popover"] [role="option"]:hover,
[data-baseweb="popover"] [role="option"][aria-selected="true"] { background: var(--surface-3) !important; }
[data-baseweb="popover"] [role="option"] * { color: var(--text) !important; }

[data-testid="stExpander"], details[data-testid="stExpander"], [data-testid="stExpander"] details {
  border: 1px solid var(--line) !important; border-radius: 10px !important;
  background: var(--bg) !important; margin-top: 2px;
  box-shadow: none !important;
}
[data-testid="stExpander"] summary, [data-testid="stExpander"] details > summary {
  color: var(--muted) !important; font-size: .82rem !important;
  background: transparent !important; border: none !important;
}
[data-testid="stExpander"] summary p, [data-testid="stExpander"] summary span { color: var(--muted) !important; font-size: .82rem !important; }
[data-testid="stExpander"] svg { color: var(--muted) !important; fill: var(--muted) !important; }
[data-testid="stExpander"] [data-testid="stExpanderDetails"], [data-testid="stExpander"] details > div {
  border-top: 1px solid var(--line) !important; background: transparent !important;
}
[data-testid="stExpander"] [data-testid="stExpanderDetails"] > div { padding-top: 8px !important; }
[data-testid="stExpander"] [data-testid="stExpanderDetails"] [data-testid="stWidgetLabel"] { display: block !important; color: var(--muted) !important; }
[data-testid="stExpander"] input { height: 48px !important; }
.stCheckbox label, .stCheckbox label p { color: var(--muted) !important; font-size: .82rem !important; }
.stCheckbox [data-baseweb="checkbox"] div { border-color: var(--line-2) !important; }

.stButton > button, [data-testid="stFormSubmitButton"] > button {
  width: 100% !important; height: 48px !important; min-height: 48px !important;
  margin-top: 0 !important; background: #ffffff !important;
  color: #000000 !important; border: 1px solid #ffffff !important;
  border-radius: 10px !important; font-family: var(--mono) !important;
  font-size: .76rem !important; font-weight: 600 !important;
  letter-spacing: .10em !important; text-transform: uppercase !important;
  transition: transform .12s ease, box-shadow .12s ease, background .12s ease !important;
  box-shadow: none !important;
}
.stButton > button:hover, [data-testid="stFormSubmitButton"] > button:hover {
  background: #d4d4d4 !important; border-color: #d4d4d4 !important; color: #000000 !important;
  transform: translateY(-1px);
}
.stButton > button:focus-visible, [data-testid="stFormSubmitButton"] > button:focus-visible {
  outline: 2px solid #ffffff; outline-offset: 2px;
}
[data-testid="stForm"] [data-testid="InputInstructions"] { display: none !important; }
[data-testid="stDownloadButton"] button {
  height: 44px; background: var(--surface-2) !important; color: var(--text) !important;
  border: 1px solid var(--line-2) !important; border-radius: 10px !important;
  font-family: var(--mono); font-size: .72rem; letter-spacing: .08em;
  text-transform: uppercase; padding: 0 18px !important;
}
[data-testid="stDownloadButton"] button:hover {
  border-color: var(--accent-line) !important; color: var(--accent-strong) !important;
}
[data-testid="stAlert"] {
  background: var(--risk-dim) !important; border: 1px solid var(--risk-line) !important;
  color: var(--risk-strong) !important; border-radius: 10px !important;
}
[data-testid="stAlert"] p { color: var(--risk-strong) !important; font-size: .86rem !important; }
[data-testid="stSpinner"] i { border-top-color: var(--accent) !important; }
[data-testid="stSpinner"] p { color: var(--muted) !important; font-family: var(--mono); font-size: .76rem; }

/* ---------- Scan card ---------- */
.scan-card {
  background: var(--bg-2);
  border: 1px solid var(--line-2); border-radius: 16px;
  padding: 24px 26px 22px; margin-bottom: 16px;
  box-shadow: none;
}
/* Collapse the empty wrapper element Streamlit emits for the markdown card div */
[data-testid="stElementContainer"]:has(> [data-testid="stMarkdown"] > div > div > .scan-card:only-child) {
  display: none;
}

/* Style native Streamlit bordered containers as cards.
   In Streamlit 1.69 the form's bordered container and main element containers
   are BOTH stVerticalBlock elements, so key the containers we want styled. */
.st-key-scan_card[data-testid="stVerticalBlock"],
.st-key-audit_report[data-testid="stVerticalBlock"],
.st-key-revoke_picker[data-testid="stVerticalBlock"],
.st-key-qr_card[data-testid="stVerticalBlock"] {
  background: var(--surface) !important;
  border: 1px solid var(--line) !important;
  border-radius: var(--radius) !important;
  padding: 24px 26px !important;
  margin-bottom: 16px !important;
  box-shadow: none !important;
  gap: 12px !important;
}
.st-key-scan_card[data-testid="stVerticalBlock"] {
  background: var(--bg-2) !important;
  border: 1px solid var(--line-2) !important;
  border-radius: 16px !important;
  padding: 22px 24px 20px !important;
  box-shadow: none !important;
}
.st-key-scan_card > div, .st-key-audit_report > div, .st-key-revoke_picker > div, .st-key-qr_card > div {
  padding: 0 !important;
}
[data-testid="stVerticalBlock"][class*="st-key-scan_card"] > div { padding: 0 !important; }
/* Any unkeyed wrapper around a keyed container stays invisible */
[data-testid="stLayoutWrapper"]:has(> [data-testid="stVerticalBlock"][class*="st-key-"]) {
  border: none !important; box-shadow: none !important; padding: 0 !important; background: transparent !important;
}
[data-testid="stLayoutWrapper"] > [data-testid="stVerticalBlock"]:not([class*="st-key-"]):has(> div [class*="st-key-"]) {
  border: none !important; box-shadow: none !important; padding: 0 !important; background: transparent !important;
}
/* The form itself must not add its own border/background around the keyed scan card */
[data-testid="stForm"] {
  border: none !important; box-shadow: none !important; background: transparent !important;
  padding: 0 !important;
}
[data-testid="stForm"] > div {
  border: none !important; box-shadow: none !important; background: transparent !important;
  padding: 0 !important;
}
/* Remove any outer box around the keyed container in the audit form */
[data-testid="stForm"] [data-testid="stLayoutWrapper"] {
  border: none !important; box-shadow: none !important; padding: 0 !important; background: transparent !important;
}
[data-testid="stForm"] [data-testid="stVerticalBlock"]:not([class*="st-key-"]) {
  border: none !important; box-shadow: none !important; padding: 0 !important; background: transparent !important;
}

/* Streamlit 1.69 adds a visible border color to form and input wrappers. */
[data-testid="stForm"] [data-testid="stVerticalBlock"],
[data-testid="stForm"] [data-testid="stTextInput"] {
  border-color: transparent !important;
}
[data-testid="stForm"] [data-testid="stVerticalBlock"][class*="st-key-"] {
  border: 1px solid var(--line-2) !important;
  background: var(--bg-2) !important;
}
/* Lay out the 3 form controls horizontally with matching heights */
[data-testid="stForm"] [data-testid="stHorizontalBlock"] {
  align-items: end !important;
}
/* Remove the default light focus/border tints Streamlit injects on inputs inside cards */
[data-testid="stTextInput"] > div,
[data-testid="stTextInput"] > div:focus-within,
.stTextInput > div,
.stTextInput > div:focus-within {
  border: none !important; box-shadow: none !important; background: transparent !important;
}
[data-testid="stTextInput"] input,
.stTextInput input {
  border: 1px solid var(--line-2) !important; background-color: var(--surface-2) !important;
  box-shadow: none !important;
}
[data-testid="stTextInput"] input:focus,
.stTextInput input:focus {
  border-color: var(--accent-line) !important;
  box-shadow: 0 0 0 3px rgba(255, 255, 255, .10) !important;
}
[data-testid="stBaseButton-secondary"],
[data-testid="stBaseButton-secondaryFormSubmit"] {
  background: #ffffff !important; color: #000000 !important;
}
[data-testid="stBaseButton-primary"] {
  background: #ffffff !important; color: #000000 !important;
}
.scan-card .card-sub { margin-bottom: 18px; }
.reg-strip {
  display: flex; flex-wrap: wrap; align-items: center; gap: 8px;
  margin-top: 14px; padding-top: 14px; border-top: 1px dashed var(--line-2);
  font-family: var(--mono); font-size: .66rem; letter-spacing: .08em;
  text-transform: uppercase; color: var(--faint);
}
.reg-chip {
  border: 1px solid var(--line-2); background: transparent;
  border-radius: 6px; padding: 4px 8px; color: var(--muted);
}
.reg-chip b { color: var(--text); font-weight: 600; }

/* ---------- Results ---------- */
.report-head {
  display: flex; align-items: flex-start; justify-content: space-between;
  gap: 16px; flex-wrap: wrap; margin-bottom: 18px;
}
.report-id {
  font-family: var(--mono); font-size: .82rem; color: var(--text);
  display: inline-flex; align-items: center; gap: 8px; flex-wrap: wrap;
}
.report-id .tag {
  border: 1px solid var(--line-2); background: transparent; border-radius: 6px;
  padding: 3px 8px; font-size: .68rem; color: var(--muted);
  letter-spacing: .06em; text-transform: uppercase;
}
.report-id a { color: var(--accent-strong); text-decoration: none; font-size: .72rem; }
.report-id a:hover { text-decoration: underline; }
.report-meta {
  font-family: var(--mono); font-size: .68rem; color: var(--faint);
  letter-spacing: .06em; margin-top: 8px;
}
.banner {
  display: flex; align-items: flex-start; gap: 14px;
  padding: 16px 18px; border-radius: 12px; margin-bottom: 20px;
  font-size: .86rem; line-height: 1.5;
}
.banner svg { width: 16px; height: 16px; flex: none; margin-top: 1px; }
.banner.risk { background: rgba(255, 255, 255, .08); border: 1px solid rgba(255, 255, 255, .55); color: #ffffff; }
.banner.ok { background: transparent; border: 1px solid var(--line-2); color: var(--muted); }
.banner.warn { background: rgba(255, 255, 255, .06); border: 1px solid rgba(255, 255, 255, .28); color: var(--text); }
.banner-body { flex: 1; min-width: 0; }
.banner-head {
  font-family: var(--display); font-size: .98rem; font-weight: 600;
  letter-spacing: -.015em; line-height: 1.35; color: var(--text);
}
.banner-sub {
  margin-top: 4px; font-size: .84rem; color: var(--muted); line-height: 1.55;
}
.banner-sub b { color: var(--text); font-weight: 600; }
.banner-counts {
  display: flex; flex-wrap: wrap; gap: 8px; margin-top: 12px;
}
.banner-count {
  display: inline-flex; align-items: baseline; gap: 6px;
  padding: 5px 10px; border-radius: 7px;
  background: rgba(255, 255, 255, .08); border: 1px solid rgba(255, 255, 255, .22);
  font-family: var(--mono); font-size: .66rem; letter-spacing: .06em;
  text-transform: uppercase; color: var(--muted); white-space: nowrap;
}
.banner-count b { color: var(--text); font-size: .8rem; font-weight: 600; }
.banner-count.zero { background: transparent; border-color: var(--line-2); color: var(--faint); }
.banner-count.zero b { color: var(--muted); }
.banner-tip {
  margin-top: 12px; padding-top: 12px; border-top: 1px solid rgba(255, 255, 255, .12);
  font-size: .82rem; color: var(--muted);
}

.results-grid { display: grid; grid-template-columns: 1.55fr .8fr; gap: 22px; align-items: start; }

.table-wrap {
  border: 1px solid var(--line); border-radius: 12px; overflow-x: auto;
  max-height: 440px; overflow-y: auto; background: var(--bg);
}
.audit thead th {
  position: sticky; top: 0; z-index: 1;
}
.audit { width: 100%; border-collapse: collapse; font-size: .86rem; min-width: 520px; }
.audit th {
  background: var(--bg-2); color: var(--faint); font-family: var(--mono);
  font-size: .62rem; text-transform: uppercase; letter-spacing: .14em;
  font-weight: 500; padding: 11px 14px; text-align: left;
  border-bottom: 1px solid var(--line);
}
.audit td { padding: 12px 14px; border-bottom: 1px solid var(--line); color: var(--text); vertical-align: middle; }
.audit tr:last-child td { border-bottom: none; }
.audit tbody tr:hover td { background: var(--surface-2); }
.audit th, .audit td { border-left: none; border-right: none; }
.table-meta {
  font-family: var(--mono); font-size: .68rem; letter-spacing: .06em;
  color: var(--faint); margin-bottom: 8px;
}
.table-meta b { color: var(--risk-strong); font-weight: 600; }
.table-col { min-width: 0; }
.table-wrap::-webkit-scrollbar { width: 8px; height: 8px; }
.table-wrap::-webkit-scrollbar-thumb { background: var(--line-2); border-radius: 4px; }
.table-wrap::-webkit-scrollbar-track { background: transparent; }
.audit .col-num { font-family: var(--mono); color: var(--faint); font-size: .72rem; width: 34px; }
.audit .token-cell { font-weight: 600; }
.audit .allow { font-family: var(--mono); font-size: .8rem; color: var(--muted); }
.audit .allow.inf { color: var(--risk-strong); font-weight: 600; }
.spender-name { display: block; font-weight: 600; font-size: .84rem; color: var(--text); }
.spender-addr { display: block; color: var(--faint); font-size: .7rem; font-family: var(--mono); margin-top: 2px; }

.pill {
  display: inline-flex; align-items: center; gap: 6px;
  padding: 4px 9px; border-radius: 6px; font-family: var(--mono);
  font-size: .64rem; font-weight: 600; letter-spacing: .08em;
  text-transform: uppercase; border: 1px solid var(--line-2);
  background: var(--bg-2); color: var(--muted); white-space: nowrap;
}
.pill::before { content: ''; width: 5px; height: 5px; border-radius: 50%; background: currentColor; }
.pill.unlimited { background: var(--risk-dim); border-color: var(--risk-line); color: var(--risk-strong); }
.pill.nft { background: var(--warn-dim); border-color: var(--warn-line); color: var(--warn); }
.pill.limited { background: var(--warn-dim); border-color: var(--warn-line); color: var(--warn); }
.pill.safe { background: transparent; border-color: var(--line); color: var(--faint); }

.side-stack { display: grid; gap: 14px; }
.score-card {
  border: 1px solid var(--line); border-radius: 12px; padding: 20px;
  background: var(--bg); text-align: center;
}
.score-ring {
  width: 128px; height: 128px; border-radius: 50%; margin: 4px auto 12px;
  background: conic-gradient(var(--ring-color) calc(var(--score) * 1%), rgba(255, 255, 255, .10) 0);
  display: flex; align-items: center; justify-content: center;
  position: relative;
}
.score-ring .inner {
  width: 102px; height: 102px; border-radius: 50%; background: var(--surface);
  display: flex; flex-direction: column; align-items: center; justify-content: center;
  border: 1px solid var(--line);
}
.score-ring .num { font-family: var(--display); font-weight: 700; font-size: 1.9rem; letter-spacing: -.04em; line-height: 1; }
.score-ring .den { font-family: var(--mono); font-size: .6rem; color: var(--faint); margin-top: 4px; letter-spacing: .08em; }
.score-label { font-family: var(--mono); font-size: .66rem; letter-spacing: .14em; text-transform: uppercase; color: var(--muted); }
.score-grade { margin-top: 6px; font-size: .82rem; font-weight: 600; }

.stat {
  padding: 14px 16px; background: var(--bg);
  border: 1px solid var(--line); border-radius: 10px;
}
.stat .label {
  font-family: var(--mono); font-size: .62rem; letter-spacing: .14em;
  text-transform: uppercase; color: var(--faint); margin-bottom: 5px;
}
.stat .value { font-family: var(--mono); font-size: 1.05rem; font-weight: 600; color: var(--text); }
.stat .value small { font-family: var(--mono); font-size: .68rem; color: var(--muted); font-weight: 400; margin-left: 4px; }
.stat-row { display: grid; grid-template-columns: 1fr 1fr; gap: 12px; }

/* ---------- Revoke flow ---------- */
.steps {
  display: grid; grid-template-columns: repeat(4, 1fr); gap: 10px; margin-bottom: 18px;
}
.step {
  display: flex; align-items: flex-start; gap: 9px;
  padding: 11px 12px; border: 1px solid var(--line); border-radius: 10px;
  background: var(--bg); font-size: .78rem; color: var(--muted); line-height: 1.45;
}
.step .n {
  font-family: var(--mono); font-size: .62rem; color: var(--text);
  border: 1px solid var(--line-2); background: transparent;
  border-radius: 5px; padding: 2px 5px; flex: none; margin-top: 1px;
}
.step b { color: var(--text); font-weight: 600; display: block; }

.qr-layout { display: flex; gap: 30px; align-items: flex-start; flex-wrap: wrap; }
.qr-box {
  width: 248px; height: 248px; flex: none; border: 1px solid var(--line-2);
  border-radius: 14px; background: #fff; padding: 12px;
  display: flex; align-items: center; justify-content: center;
  box-shadow: 0 20px 40px -24px rgba(0, 0, 0, .9);
}
.qr-box img { width: 100%; height: 100%; object-fit: contain; display: block; image-rendering: pixelated; }
.qr-side { flex: 1; min-width: 280px; }
.qr-title { font-family: var(--display); font-weight: 600; font-size: 1.08rem; letter-spacing: -.015em; margin-bottom: 6px; color: var(--text); }
.qr-title .chain {
  font-family: var(--mono); font-size: .66rem; color: var(--accent-strong);
  border: 1px solid var(--accent-line); background: var(--accent-dim);
  border-radius: 5px; padding: 2px 6px; margin-right: 8px; letter-spacing: .06em;
  text-transform: uppercase; vertical-align: 2px;
}
.qr-side p { color: var(--muted); font-size: .86rem; line-height: 1.55; margin: 0 0 14px; }
.kv { display: grid; grid-template-columns: 112px 1fr; gap: 8px 12px; margin-bottom: 14px; }
.kv .k {
  font-family: var(--mono); font-size: .62rem; letter-spacing: .12em;
  text-transform: uppercase; color: var(--faint); padding-top: 3px;
}
.kv .v { font-family: var(--mono); font-size: .78rem; color: var(--text); word-break: break-all; }
.kv .v .val-zero { color: var(--accent-strong); font-weight: 600; }
.qr-uri {
  background: var(--bg-2); border: 1px solid var(--line-2); border-radius: 10px;
  padding: 12px 14px; font-family: var(--mono); font-size: .7rem; line-height: 1.7;
  word-break: break-all; overflow-wrap: anywhere; color: var(--muted); margin-bottom: 14px;
}
.qr-uri::before {
  content: 'EIP-681 URI'; display: block; font-size: .58rem; letter-spacing: .14em;
  text-transform: uppercase; color: var(--faint); margin-bottom: 6px;
}
.checklist { display: grid; gap: 7px; margin-top: 16px; }
.checklist .ci {
  display: flex; align-items: flex-start; gap: 8px; font-size: .8rem; color: var(--muted);
  line-height: 1.45;
}
.checklist .ci svg { width: 13px; height: 13px; color: var(--accent); flex: none; margin-top: 3px; }

/* ---------- Why it matters ---------- */
.why-lead {
  font-family: var(--display); font-size: 1.28rem;
  font-weight: 600; letter-spacing: -.025em; line-height: 1.25;
  color: var(--text); margin: 0 0 12px;
  display: flex; align-items: center; gap: 10px;
}
.why-lead::before {
  content: ''; width: 22px; height: 1px; background: var(--text); flex: none;
}
.why-intro p {
  color: var(--muted); font-size: .95rem; line-height: 1.7; margin: 0 0 18px; max-width: 860px;
}
.why-intro p b { color: var(--text); font-weight: 600; }
.why-grid { display: grid; grid-template-columns: 1fr 1fr; gap: 14px; }
.why-card {
  border: 1px solid var(--line); border-radius: 12px; padding: 20px 22px;
  background: var(--bg); position: relative;
}
.why-card.danger { border-color: var(--line-2); }
.why-tag {
  display: inline-block; font-family: var(--mono); font-size: .62rem;
  letter-spacing: .14em; text-transform: uppercase; color: var(--muted);
  border: 1px solid var(--line-2); border-radius: 5px; padding: 3px 7px; margin-bottom: 12px;
}
.why-card.danger .why-tag {
  color: #000; background: var(--text); border-color: var(--text);
}
.why-card h3 {
  font-family: var(--display); font-size: 1.06rem; font-weight: 600;
  letter-spacing: -.015em; margin: 0 0 8px; color: var(--text);
}
.why-card p { color: var(--muted); font-size: .86rem; line-height: 1.62; margin: 0; }
.why-card p + p { margin-top: 8px; }
.why-card p b { color: var(--text); font-weight: 600; }
.benefits {
  display: grid; grid-template-columns: repeat(4, 1fr); gap: 12px; margin-top: 14px;
}
.benefit {
  border: 1px solid var(--line); border-radius: 12px; padding: 16px 16px 14px;
  background: var(--bg);
}
.benefit .b-icon {
  width: 28px; height: 28px; border: 1px solid var(--line-2); border-radius: 7px;
  display: flex; align-items: center; justify-content: center; margin-bottom: 12px;
  color: var(--text);
}
.benefit .b-icon svg { width: 14px; height: 14px; }
.benefit h4 {
  font-family: var(--display); font-size: .9rem; font-weight: 600;
  margin: 0 0 5px; color: var(--text); letter-spacing: -.01em;
}
.benefit p { color: var(--muted); font-size: .8rem; line-height: 1.55; margin: 0; }

/* ---------- How it works ---------- */
.how { display: grid; grid-template-columns: repeat(5, 1fr); gap: 10px; }
.how-card {
  border: 1px solid var(--line); border-radius: 12px; padding: 18px 16px 16px;
  background: var(--bg);
}
.how-card .step-n {
  font-family: var(--mono); font-size: .64rem; color: var(--muted);
  letter-spacing: .12em; margin-bottom: 10px; display: flex; align-items: center; gap: 8px;
}
.how-card .step-n b { color: var(--text); font-weight: 600; }
.how-card .step-n::after { content: ''; flex: 1; height: 1px; background: var(--line); }
.how-card h3 { font-family: var(--display); font-size: .98rem; font-weight: 600; letter-spacing: -.015em; margin: 0 0 6px; color: var(--text); }
.how-card p { font-size: .82rem; color: var(--muted); line-height: 1.55; margin: 0; }

/* ---------- Footer ---------- */
.footer {
  border-top: 1px solid var(--line); padding: 26px 2px 0; margin-top: 36px;
}
.footer-main {
  display: flex; align-items: flex-start; justify-content: space-between;
  gap: 16px; flex-wrap: wrap;
}
.footer-brand { font-family: var(--display); font-weight: 700; letter-spacing: .22em; font-size: .82rem; color: var(--text); }
.footer-info { font-size: .78rem; color: var(--faint); line-height: 1.55; max-width: 460px; margin-top: 6px; }
.footer-tag { font-family: var(--mono); font-size: .64rem; letter-spacing: .16em; text-transform: uppercase; color: var(--muted); padding-top: 3px; }
.footer-author {
  display: flex; align-items: center; justify-content: space-between; gap: 14px;
  flex-wrap: wrap; margin-top: 20px; padding-top: 16px;
  border-top: 1px solid var(--line);
}
.author-note { font-size: .78rem; color: var(--faint); line-height: 1.55; }
.author-note b { color: var(--text); font-weight: 600; }
.author-link {
  display: inline-flex; align-items: center; gap: 7px;
  font-family: var(--mono); font-size: .68rem; letter-spacing: .1em;
  text-transform: uppercase; text-decoration: none !important;
  color: var(--text) !important; border: 1px solid var(--line-2);
  border-radius: 8px; padding: 8px 13px; background: var(--bg-2);
  transition: border-color .15s ease, background .15s ease;
}
.author-link:hover { border-color: var(--text); background: var(--surface-2); }
.author-link:focus-visible { outline: 1px solid var(--text); outline-offset: 2px; }
.author-link svg { width: 12px; height: 12px; }

@keyframes fadeUp { from { opacity: 0; transform: translateY(10px); } to { opacity: 1; transform: translateY(0); } }
.fade-in { animation: fadeUp .45s cubic-bezier(.2, .8, .2, 1) both; }

@media (max-width: 1024px) {
  .hero { grid-template-columns: 1fr; gap: 28px; padding: 34px 2px 30px; }
  .vault { max-width: 520px; }
  .results-grid { grid-template-columns: 1fr; }
  .steps { grid-template-columns: repeat(2, 1fr); }
  .how { grid-template-columns: repeat(3, 1fr); }
  .why-grid { grid-template-columns: 1fr; }
  .benefits { grid-template-columns: repeat(2, 1fr); }
}
@media (max-width: 640px) {
  .block-container { padding: 18px 16px 40px !important; }
  .top-status { gap: 14px; font-size: .6rem; }
  .section-head { flex-wrap: wrap; row-gap: 6px; }
  .section-head .hint { margin-left: 0; flex-basis: 100%; }
  .steps { grid-template-columns: 1fr; }
  .how { grid-template-columns: 1fr; }
  .benefits { grid-template-columns: 1fr; }
  .card { padding: 18px 16px; }
  .scan-card { padding: 18px 16px; }
}
@media (prefers-reduced-motion: reduce) {
  .fade-in, .pulse { animation: none; }
}
"""

# Inline SVG icons (stroke currentColor, 24 viewBox).
ICON_CHECK = (
    '<svg viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="2.6" '
    'stroke-linecap="round" stroke-linejoin="round"><path d="M20 6L9 17l-5-5"/></svg>'
)
ICON_LOCK = (
    '<svg viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="2.2" '
    'stroke-linecap="round" stroke-linejoin="round"><rect x="4" y="11" width="16" height="10" rx="2"/>'
    '<path d="M8 11V7a4 4 0 018 0v4"/></svg>'
)
ICON_ALERT = (
    '<svg viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="2.2" '
    'stroke-linecap="round" stroke-linejoin="round"><path d="M12 3l10 18H2L12 3z"/>'
    '<path d="M12 10v5"/><circle cx="12" cy="18" r=".8" fill="currentColor"/></svg>'
)
ICON_BAN = (
    '<svg viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="2.2" '
    'stroke-linecap="round" stroke-linejoin="round"><circle cx="12" cy="12" r="9"/>'
    '<path d="M5.5 5.5l13 13"/></svg>'
)
ICON_POINT = (
    '<svg viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="2.4" '
    'stroke-linecap="round" stroke-linejoin="round"><path d="M20 6L9 17l-5-5"/></svg>'
)
ICON_ARROW = (
    '<svg viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="2.2" '
    'stroke-linecap="round" stroke-linejoin="round"><path d="M7 17L17 7"/>'
    '<path d="M8 7h9v9"/></svg>'
)
ICON_OFFLINE = (
    '<svg viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="2" '
    'stroke-linecap="round" stroke-linejoin="round"><path d="M12 2v6"/><path d="M5 8l7 5 7-5"/>'
    '<path d="M12 13v9"/></svg>'
)
ICON_EYE = (
    '<svg viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="2" '
    'stroke-linecap="round" stroke-linejoin="round"><path d="M2 12s3.5-7 10-7 10 7 10 7-3.5 7-10 7-10-7-10-7z"/>'
    '<circle cx="12" cy="12" r="3"/></svg>'
)
ICON_KEY = (
    '<svg viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="2" '
    'stroke-linecap="round" stroke-linejoin="round"><circle cx="7.5" cy="15.5" r="4"/>'
    '<path d="M10.5 12.5L20 3l1.5 1.5L19 7l2 2-2 2-2-2-2 2"/></svg>'
)
ICON_GLOBE = (
    '<svg viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="2" '
    'stroke-linecap="round" stroke-linejoin="round"><circle cx="12" cy="12" r="9"/>'
    '<path d="M3 12h18"/><path d="M12 3c2.5 2.5 4 5.7 4 9s-1.5 6.5-4 9c-2.5-2.5-4-5.7-4-9s1.5-6.5 4-9z"/></svg>'
)


def inject_css() -> None:
    st.markdown(f"<style>{CSS}</style>", unsafe_allow_html=True)


# --------------------------------------------------------------------------- #
# State
# --------------------------------------------------------------------------- #

inject_css()
st.session_state.setdefault("scan_result", None)
st.session_state.setdefault("wallet", "")
st.session_state.setdefault("qr_uri", None)
st.session_state.setdefault("qr_selected", None)
st.session_state.setdefault("qr_chain", None)

# --------------------------------------------------------------------------- #
# Top bar
# --------------------------------------------------------------------------- #

st.markdown(
    f"""
    <div class="topbar fade-in">
        <a class="brand" href="#coldrevoke" aria-label="ColdRevoke home">
            <span class="brand-name">COLDREVOKE</span>
        </a>
        <nav class="top-status" aria-label="Page sections">
            <a class="nav-link" href="#scan">Scan</a>
            <a class="nav-link" href="#how-it-works">How it works</a>
            <a class="nav-link" href="#why-it-matters">Why it matters</a>
        </nav>
    </div>
    """,
    unsafe_allow_html=True,
)

# --------------------------------------------------------------------------- #
# Hero
# --------------------------------------------------------------------------- #

st.markdown(
    f"""
    <section class="hero fade-in" id="coldrevoke">
        <div>
            <div class="hero-kicker">Air-gapped approval audit</div>
            <h1>Audit wallet approvals.<br><span class="dim">Revoke them off-device.</span></h1>
            <p>ColdRevoke reads public chain data only. No wallet connection, no private
            keys, no transaction broadcast. You scan the QR, verify every field on your
            signing device, and sign offline.</p>
            <div class="hero-points">
                <span class="hero-point">{ICON_POINT}No wallet connect</span>
                <span class="hero-point">{ICON_POINT}No private keys</span>
                <span class="hero-point">{ICON_POINT}No transaction broadcast</span>
            </div>
        </div>
        <aside class="vault" aria-label="Security boundary">
            <div class="vault-head">
                <span>Trust boundary</span>
                <span class="live"><span class="pulse"></span>enforced</span>
            </div>
            <div class="vault-rows">
                <div class="vault-row"><span class="k">Wallet connection</span><span class="v ok">{ICON_BAN}Never requested</span></div>
                <div class="vault-row"><span class="k">Private keys / seed</span><span class="v ok">{ICON_BAN}Never touched</span></div>
                <div class="vault-row"><span class="k">Transaction signing</span><span class="v ok">{ICON_LOCK}Your device only</span></div>
                <div class="vault-row"><span class="k">Broadcast</span><span class="v ok">{ICON_LOCK}Your wallet only</span></div>
            </div>
            <div class="vault-foot">
                Read-only RPC calls: eth_call · eth_getBalance · eth_gasPrice.<br>
                Results are never persisted.
            </div>
        </aside>
    </section>
    """,
    unsafe_allow_html=True,
)

# --------------------------------------------------------------------------- #
# Scan form
# --------------------------------------------------------------------------- #

st.markdown(
    """
    <div class="section-head" id="scan">
        <span class="n">01</span><h2>Scan a public address</h2>
        <span class="hint">curated registry · read-only</span>
    </div>
    """,
    unsafe_allow_html=True,
)

chain_options = list(CHAINS)
default_chain = 0
if st.session_state.scan_result:
    prev_key = st.session_state.scan_result.get("chain_key")
    if prev_key in chain_options:
        default_chain = chain_options.index(prev_key)

with st.form("audit_form", border=False):
    with st.container(border=True, key="scan_card"):
        st.markdown(
            '<div class="scan-head card-title">Check approvals for a wallet</div>'
            '<p class="card-sub">Enter a public EVM address. ColdRevoke performs read-only RPC '
            'calls against a curated token, spender and NFT-operator registry.</p>',
            unsafe_allow_html=True,
        )
        col1, col2, col3 = st.columns([52, 26, 22], gap="small", vertical_alignment="bottom")
        with col1:
            wallet_address = st.text_input(
                "Wallet address",
                placeholder="0x…",
                label_visibility="collapsed",
                value=st.session_state.wallet,
            )
        with col2:
            chain_key = st.selectbox(
                "Network",
                options=chain_options,
                index=default_chain,
                format_func=lambda k: CHAINS[k]["name"],
                label_visibility="collapsed",
            )
        with col3:
            scan = st.form_submit_button("Check approvals", use_container_width=True)
        with st.expander("Advanced · use a custom RPC endpoint", expanded=False):
            custom_rpc = st.text_input(
                "Custom RPC (optional)",
                placeholder="https://your-rpc.example",
                help="Used only for this request and never stored.",
            )
        tokens_n, spenders_n, nfts_n = registry_counts(chain_key)
        st.markdown(
            f"""
            <div class="reg-strip">
                <span class="reg-chip"><b>{tokens_n}</b> token{'s' if tokens_n != 1 else ''}</span>
                <span class="reg-chip"><b>{spenders_n}</b> spender{'s' if spenders_n != 1 else ''}</span>
                <span class="reg-chip"><b>{nfts_n}</b> NFT collection{'s' if nfts_n != 1 else ''}</span>
                <span style="margin-left:auto;">{esc(CHAINS[chain_key]['name'])} · chain id {CHAINS[chain_key]['chain_id']}</span>
            </div>
            """,
            unsafe_allow_html=True,
        )

if scan:
    if not Web3.is_address(wallet_address):
        st.error("Enter a valid public EVM address. No network request was sent.")
    else:
        st.session_state.wallet = wallet_address
        with st.spinner(f"Reading {CHAINS[chain_key]['name']} over read-only RPC…"):
            try:
                report = scan_chain(wallet_address, chain_key, custom_rpc or None)
                st.session_state.scan_result = report
                st.session_state.qr_uri = None
                st.session_state.qr_selected = None
            except Exception as exc:  # noqa: BLE001
                st.error(f"The audit could not complete: {exc}")

# --------------------------------------------------------------------------- #
# Results
# --------------------------------------------------------------------------- #

report = st.session_state.scan_result
if report:
    score = risk_score(report)
    risks = report.get("risks", [])
    rows = report.get("rows", [])
    errors = report.get("errors", [])
    wallet = st.session_state.wallet
    chain_display = report["chain"]
    nft_risks = sum(1 for r in risks if r.get("approval_type") == "erc721_operator")
    erc20_risks = len(risks) - nft_risks

    if score >= 80:
        ring_color, grade, grade_color = "#fafafa", "Well protected", "#fafafa"
    elif score >= 50:
        ring_color, grade, grade_color = "#a3a3a3", "Review recommended", "#d4d4d4"
    else:
        ring_color, grade, grade_color = "#ffffff", "High exposure", "#ffffff"

    if risks:
        banner_cls, banner_icon = "risk", ICON_ALERT
        n_flag = len(risks)
        nft_zero = "zero" if nft_risks == 0 else ""
        banner_html = (
            f'<div class="banner-body">'
            f'<div class="banner-head">{n_flag} flagged approval{"s" if n_flag != 1 else ""} found on {esc(chain_display)}</div>'
            f'<div class="banner-sub">Unlimited token allowances still give a contract permission to move your funds. '
            f'Revoke what you no longer use.</div>'
            f'<div class="banner-counts">'
            f'<span class="banner-count"><b>{erc20_risks}</b> unlimited ERC-20 allowance{"s" if erc20_risks != 1 else ""}</span>'
            f'<span class="banner-count {nft_zero}"><b>{nft_risks}</b> NFT operator approval{"s" if nft_risks != 1 else ""}</span>'
            f'</div>'
            f'<div class="banner-tip">Pick a flagged approval below to build a QR code that sets it back to zero.</div>'
            f'</div>'
        )
    else:
        banner_cls, banner_icon = "ok", ICON_CHECK
        banner_html = (
            f'<div class="banner-body">'
            f'<div class="banner-head">No flagged approvals found on {esc(chain_display)}</div>'
            f'<div class="banner-sub">No unlimited ERC-20 allowance or configured NFT-operator approval was found in this '
            f'registry. This is not a complete wallet inventory.</div>'
            f'</div>'
        )

    meta_bits = [f"chain id {report.get('chain_id', CHAINS[report.get('chain_key', 'ethereum')]['chain_id'])}"]
    if report.get("gas_gwei") is not None:
        meta_bits.append(f"gas {report['gas_gwei']:.2f} gwei")
    if errors:
        meta_bits.append(f"{len(errors)} registry call{'s' if len(errors) != 1 else ''} failed")

    st.markdown(
        """
        <div class="section-head">
            <span class="n">02</span><h2>Audit report</h2>
            <span class="hint">results are ephemeral</span>
        </div>
        """,
        unsafe_allow_html=True,
    )
    st.markdown(
        f"""
        <div class="report-head">
            <div>
                <div class="report-id">
                    <span class="tag">scanned</span>{esc(short_addr(wallet))}
                    <span class="tag">{esc(chain_display)}</span>
                    <a href="{esc(explorer_link(report, wallet))}" target="_blank" rel="noopener noreferrer">open in explorer ↗</a>
                </div>
                <div class="report-meta">{' · '.join(esc(b) for b in meta_bits)}</div>
            </div>
        </div>
        """,
        unsafe_allow_html=True,
    )

    flagged_rows = [r for r in rows if r.get("risk") in {"UNLIMITED", "NFT OPERATOR", "LIMITED"}]
    visible_rows = flagged_rows if flagged_rows else rows
    rows_html = ""
    for r in visible_rows:
        risk = r.get("risk", "SAFE")
        if risk == "UNLIMITED":
            pill_cls = "unlimited"
        elif risk == "NFT OPERATOR":
            pill_cls = "nft"
        elif risk == "LIMITED":
            pill_cls = "limited"
        else:
            pill_cls = "safe"
        allowance = esc(r.get("allowance", "0"))
        allow_cls = "allow inf" if r.get("allowance") == "∞" else "allow"
        rows_html += (
            "<tr>"
            f"<td class='col-num'>{esc(r.get('id', ''))}</td>"
            f"<td class='token-cell'>{esc(r.get('token_name', r.get('token', '')))}</td>"
            f"<td><span class='spender-name'>{esc(r.get('spender_name', r.get('spender', '')))}</span>"
            f"<span class='spender-addr'>{esc(short_addr(r.get('spender_addr', '')))}</span></td>"
            f"<td class='{allow_cls}'>{allowance}</td>"
            f"<td><span class='pill {pill_cls}'>{esc(risk)}</span></td>"
            "</tr>"
        )

    if visible_rows:
        table_caption = (
            f"<div class='table-meta'>Showing {len(visible_rows)} of {len(rows)} checks · "
            f"<b>{len(flagged_rows)} flagged</b> · the rest are safe</div>"
            if flagged_rows
            else f"<div class='table-meta'>Showing all {len(rows)} checks</div>"
        )
        table_html = (
            "<div class='table-col'>"
            + table_caption
            + "<div class='table-wrap'><table class='audit'>"
            "<thead><tr><th>#</th><th>Asset</th><th>Spender / operator</th>"
            "<th>Allowance</th><th>Risk</th></tr></thead>"
            f"<tbody>{rows_html}</tbody></table></div></div>"
        )
    else:
        table_html = "<p class='card-sub' style='margin:0;'>No allowance data retrieved.</p>"

    balance = report.get("eth_balance")
    balance_txt = f"{balance:.4f}" if isinstance(balance, (int, float)) else "—"
    native = esc(report.get("native_symbol", ""))

    with st.container(border=True, key="audit_report"):
        st.markdown('<div class="card-title">Approval results</div>', unsafe_allow_html=True)
        st.markdown(
            f'<div class="banner {banner_cls}">{banner_icon}{banner_html}</div>',
            unsafe_allow_html=True,
        )
        st.markdown(
            f"""
            <div class="results-grid">
                {table_html}
                <div class="side-stack">
                    <div class="score-card">
                        <div class="score-ring" style="--score:{score};--ring-color:{ring_color};">
                            <div class="inner"><span class="num">{score}</span><span class="den">/ 100</span></div>
                        </div>
                        <div class="score-label">Security score</div>
                        <div class="score-grade" style="color:{grade_color};">{grade}</div>
                    </div>
                    <div class="stat-row">
                        <div class="stat"><div class="label">Flagged</div><div class="value">{len(risks)}<small>approval{'s' if len(risks) != 1 else ''}</small></div></div>
                        <div class="stat"><div class="label">Native balance</div><div class="value">{balance_txt}<small>{native}</small></div></div>
                    </div>
                </div>
            </div>
            """,
            unsafe_allow_html=True,
        )

    # ----------------------------------------------------------------------- #
    # Revoke flow
    # ----------------------------------------------------------------------- #
    if risks:
        st.markdown(
            """
            <div class="section-head">
                <span class="n">03</span><h2>Build a revocation request</h2>
                <span class="hint">unsigned · EIP-681</span>
            </div>
            """,
            unsafe_allow_html=True,
        )
        with st.container(border=True, key="revoke_picker"):
            st.markdown(
                '<div class="card-title">Pick a flagged approval</div>'
                '<p class="card-sub">ColdRevoke builds an unsigned EIP-681 request. Nothing is signed or '
                'broadcast from this page.</p>',
                unsafe_allow_html=True,
            )
            options = {
                risk["id"]: f"{risk.get('token_name', risk.get('token', ''))} → {risk.get('spender_name', risk.get('spender', ''))}"
                for risk in risks
            }
            sel1, sel2 = st.columns([78, 22], gap="small")
            with sel1:
                selected_id = st.selectbox(
                    "Flagged approval",
                    options=list(options),
                    format_func=lambda item: options[item],
                    label_visibility="collapsed",
                )
            with sel2:
                gen_qr = st.button("Generate QR", use_container_width=True)
            if gen_qr:
                selected = next(item for item in risks if item["id"] == selected_id)
                st.session_state["qr_uri"] = build_revoke_uri(selected)
                st.session_state["qr_selected"] = selected
                st.session_state["qr_chain"] = chain_display

    qr_uri = st.session_state.get("qr_uri")
    qr_selected = st.session_state.get("qr_selected")
    if qr_uri and qr_selected:
        image = qr_image(qr_uri)
        image_bytes = png_bytes(image)
        b64 = base64.b64encode(image_bytes).decode()
        is_nft = qr_selected.get("approval_type") == "erc721_operator"
        method = "setApprovalForAll(operator, false)" if is_nft else "approve(spender, 0)"
        value_line = "false" if is_nft else "0 (zero)"
        chain_label = st.session_state.get("qr_chain") or qr_selected.get("chain", "")
        with st.container(border=True, key="qr_card"):
            st.markdown(
                '<div class="card-title">Unsigned revocation request</div>'
                '<p class="card-sub">Scan with a wallet that supports EIP-681, then verify every field on '
                'the signing screen before approving.</p>',
                unsafe_allow_html=True,
            )
            st.markdown(
                """
                <div class="steps">
                    <div class="step"><span class="n">1</span><span><b>Scan</b>Open the QR in your wallet camera or scanner.</span></div>
                    <div class="step"><span class="n">2</span><span><b>Verify</b>Check contract, spender, chain and value on the device.</span></div>
                    <div class="step"><span class="n">3</span><span><b>Sign</b>Approve only if every field matches this page.</span></div>
                    <div class="step"><span class="n">4</span><span><b>Broadcast</b>Your wallet submits it. ColdRevoke never does.</span></div>
                </div>
                """,
                unsafe_allow_html=True,
            )
            st.markdown(
                f"""
                <div class="qr-layout">
                    <div class="qr-box"><img src="data:image/png;base64,{b64}" alt="EIP-681 revocation QR code"></div>
                    <div class="qr-side">
                        <div class="qr-title"><span class="chain">{esc(chain_label)}</span>{esc(qr_selected.get('token_name', qr_selected.get('token', '')))} → {esc(qr_selected.get('spender_name', qr_selected.get('spender', '')))}</div>
                        <p>This QR encodes a single unsigned call: <span class="mono">{esc(method)}</span>.</p>
                        <div class="kv">
                            <div class="k">Token / contract</div><div class="v">{esc(qr_selected.get('token_addr', ''))}</div>
                            <div class="k">Spender / operator</div><div class="v">{esc(qr_selected.get('spender_addr', ''))}</div>
                            <div class="k">New value</div><div class="v"><span class="val-zero">{esc(value_line)}</span></div>
                            <div class="k">Chain id</div><div class="v">{esc(qr_selected.get('chain_id', ''))}</div>
                        </div>
                        <div class="qr-uri">{esc(qr_uri)}</div>
                        <div class="checklist">
                            <div class="ci">{ICON_CHECK}The wallet shows the same contract and spender as above.</div>
                            <div class="ci">{ICON_CHECK}The wallet is on {esc(chain_label)} and the value is {esc(value_line)}.</div>
                            <div class="ci">{ICON_CHECK}You initiated this scan yourself and trust the RPC you used.</div>
                        </div>
                    </div>
                </div>
                """,
                unsafe_allow_html=True,
            )
            st.download_button(
                "Download QR (PNG)",
                data=image_bytes,
                file_name="coldrevoke-qr.png",
                mime="image/png",
            )

# --------------------------------------------------------------------------- #
# How it works
# --------------------------------------------------------------------------- #

st.markdown(
    """
    <div class="section-head" id="why-it-matters" style="margin-top:44px;">
        <span class="n">A</span><h2>Why it matters</h2>
        <span class="hint">the hidden danger in defi</span>
    </div>
    """,
    unsafe_allow_html=True,
)

st.markdown(
    f"""
    <div class="card fade-in">
        <div class="why-intro">
            <p class="why-lead">The Hidden Danger in DeFi</p>
            <p>When you use a DEX like <b>Uniswap</b> or an NFT marketplace like <b>OpenSea</b>, you grant the site
            permission to spend your tokens. For convenience, most ask for an <b>Unlimited Allowance</b> —
            a standing permission that outlives the trade.</p>
            <p>If that app is hacked — even years after you stopped using it — attackers can use that old
            permission to drain your wallet. And the usual fix has the same flaw: web revocation tools ask you to
            connect via WalletConnect or a browser extension. A compromised site or a malicious extension can
            then trick you into signing a draining transaction instead of a safe one.</p>
        </div>
        <div class="why-grid">
            <div class="why-card danger">
                <span class="why-tag">The problem</span>
                <h3>Unlimited approvals never expire</h3>
                <p>A single “Unlimited” approval stays valid on-chain until you revoke it. Any vulnerability in
                the approved contract puts every token it can spend at risk.</p>
            </div>
            <div class="why-card">
                <span class="why-tag">The gap</span>
                <h3>Connecting a wallet is the risk</h3>
                <p>Web tools that need WalletConnect or an extension live in the same browser as the threats
                they guard against. If the page or your extension is compromised, the “fix” becomes the attack.</p>
            </div>
        </div>
        <div class="why-grid" style="margin-top:14px;">
            <div class="why-card" style="grid-column:1 / -1;">
                <span class="why-tag">The solution</span>
                <h3>The air-gapped solution</h3>
                <p>ColdRevoke is a strictly <b>read-only, non-custodial</b> tool. It scans the public blockchain
                for dangerous approvals and generates an <b>EIP-681 QR code</b>. Instead of connecting your wallet,
                you scan the QR with your mobile or hardware wallet (Ledger, Keystone, MetaMask Mobile). Your device
                builds and signs the revocation locally.</p>
                <p><b>Your private key never touches the internet, our servers, or your computer.</b></p>
            </div>
        </div>
    </div>
    """,
    unsafe_allow_html=True,
)

st.markdown(
    """
    <div class="section-head" style="margin-top:12px;">
        <span class="n">B</span><h2>Why use ColdRevoke?</h2>
        <span class="hint">zero trust · zero friction</span>
    </div>
    """,
    unsafe_allow_html=True,
)

st.markdown(
    f"""
    <div class="benefits fade-in">
        <div class="benefit">
            <div class="b-icon">{ICON_OFFLINE}</div>
            <h4>True air-gap</h4>
            <p>No WalletConnect, no signatures. Private keys and seed phrases stay entirely offline.</p>
        </div>
        <div class="benefit">
            <div class="b-icon">{ICON_EYE}</div>
            <h4>Zero-trust architecture</h4>
            <p>Only reads public chain data. Architecturally incapable of broadcasting or touching funds.</p>
        </div>
        <div class="benefit">
            <div class="b-icon">{ICON_KEY}</div>
            <h4>No API keys</h4>
            <p>Built on public RPC nodes. No account, no tracking, no hidden costs.</p>
        </div>
        <div class="benefit">
            <div class="b-icon">{ICON_GLOBE}</div>
            <h4>Multi-chain support</h4>
            <p>Audit exposure across Ethereum, Polygon, Arbitrum and Base from one interface.</p>
        </div>
    </div>
    """,
    unsafe_allow_html=True,
)

st.markdown(
    """
    <div class="section-head" id="how-it-works" style="margin-top:36px;">
        <span class="n">C</span><h2>How it works</h2>
        <span class="hint">five steps · no wallet connection</span>
    </div>
    <div class="card fade-in" style="margin-bottom:0;">
        <div class="how">
            <div class="how-card">
                <div class="step-n"><b>01</b> · INPUT</div>
                <h3>Enter your address</h3>
                <p>Paste your public wallet address into the scanner.</p>
            </div>
            <div class="how-card">
                <div class="step-n"><b>02</b> · AUDIT</div>
                <h3>Read the chain</h3>
                <p>Allowances are checked against major DeFi routers and NFT marketplaces.</p>
            </div>
            <div class="how-card">
                <div class="step-n"><b>03</b> · IDENTIFY</div>
                <h3>Spot the risk</h3>
                <p>The dashboard highlights unlimited or high-risk approvals that are exposed.</p>
            </div>
            <div class="how-card">
                <div class="step-n"><b>04</b> · REVOKE</div>
                <h3>Generate a QR</h3>
                <p>Pick a risk to build a secure, offline EIP-681 revocation request.</p>
            </div>
            <div class="how-card">
                <div class="step-n"><b>05</b> · SIGN</div>
                <h3>Scan and sign offline</h3>
                <p>Scan the code with your hardware or mobile wallet to set the allowance to zero.</p>
            </div>
        </div>
    </div>
    """,
    unsafe_allow_html=True,
)

st.markdown(
    f"""
    <footer class="footer">
        <div class="footer-main">
            <div>
                <div class="footer-brand">COLDREVOKE</div>
                <div class="footer-info">Read-only approval auditor. Private keys never leave your device.
                A clean result means no risky approval in this registry — not that no approvals exist.</div>
            </div>
            <div class="footer-tag">Zero trust · Zero friction</div>
        </div>
        <div class="footer-author">
            <div class="author-note">Designed &amp; built by <b>Muhammed Sakir</b></div>
            <a class="author-link" href="https://muhammed-sakir-k.github.io/Portfolio/" target="_blank" rel="noopener noreferrer">View portfolio {ICON_ARROW}</a>
        </div>
    </footer>
    """,
    unsafe_allow_html=True,
)
