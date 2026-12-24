"""ColdRevoke's intentionally minimal, read-only Streamlit dashboard."""

from __future__ import annotations

import io

import qrcode.constants
import streamlit as st
from PIL import Image
from qrcode import QRCode
from web3 import Web3

from coldrevoke_core import CHAINS, build_revoke_uri, compute_risk_score, scan_chain

st.set_page_config(page_title="ColdRevoke — Wallet approval audit", page_icon="◼", layout="wide")


def qr_image(data: str) -> Image.Image:
    qr = QRCode(version=None, error_correction=qrcode.constants.ERROR_CORRECT_H, box_size=12, border=3)
    qr.add_data(data)
    qr.make(fit=True)
    return qr.make_image(fill_color="#111111", back_color="#ffffff").convert("RGB")


def png_bytes(image: Image.Image) -> bytes:
    buffer = io.BytesIO()
    image.save(buffer, format="PNG")
    return buffer.getvalue()


def inject_css() -> None:
    st.markdown(
        """
        <style>
        @import url('https://fonts.googleapis.com/css2?family=DM+Mono:wght@400;500&family=Manrope:wght@400;500;600;700;800&display=swap');
        :root { --canvas:#f6f7f9; --surface:#fff; --border:#e3e6ea; --ink:#0f172a; --muted:#64748b; --body:#475569; --safe:#0b8f6a; --danger:#c51616; --shadow:0 1px 2px rgba(16,24,40,.04),0 8px 24px rgba(16,24,40,.06); }
        .stApp, [data-testid="stAppViewContainer"] { background:var(--canvas); color:var(--ink); font-family:Manrope,Arial,sans-serif; }
        [data-testid="stHeader"], [data-testid="stToolbar"] { background:transparent !important; }
        .block-container { max-width:1080px; padding:0 1.5rem 5rem; }
        .topbar { min-height:78px; display:flex; align-items:center; justify-content:space-between; border-bottom:1px solid var(--border); }
        .wordmark { color:var(--ink); font-size:1.04rem; font-weight:800; letter-spacing:-.045em; } .wordmark b { display:inline-block; width:10px; height:10px; margin-right:9px; background:var(--ink); }
        .top-note,.eyebrow,.hero-footer,.aside-label,.section-label { font-family:'DM Mono',monospace; font-size:.72rem; letter-spacing:.14em; text-transform:uppercase; } .top-note,.eyebrow,.aside-label,.section-label { color:var(--muted); }
        .hero-panel { padding:3.5rem 3.75rem 2.75rem; }
        .hero-copy { padding-right:1rem; } .eyebrow { margin:0 0 1.35rem; } .hero-copy h1 { color:var(--ink); font-size:clamp(2.45rem,5vw,3.1rem); font-weight:800; line-height:1.04; letter-spacing:-.02em; margin:0; } .hero-copy p { color:var(--body); font-size:1.02rem; line-height:1.6; max-width:46ch; margin:1.35rem 0 0; }
        .hero-footer { display:flex; flex-wrap:wrap; gap:.75rem 1.4rem; color:var(--muted); margin-top:2.35rem; } .hero-footer span::before { content:'•'; color:var(--safe); margin-right:.45rem; }
        .stat-card { align-self:flex-start; background:#f8fafc; border:1px solid var(--border); border-radius:12px; padding:1.25rem 1.35rem; } .aside-number { color:var(--ink); font-size:2.6rem; font-weight:800; line-height:1; letter-spacing:-.05em; margin:.35rem 0 .65rem; } .aside-copy { color:var(--body); font-size:.84rem; line-height:1.55; margin:0; } .stat-divider { border-top:1px solid var(--border); margin:2.25rem 0 1.25rem; }
        .stForm { background:var(--surface); border:1px solid var(--border) !important; border-radius:16px !important; box-shadow:var(--shadow); margin-top:3rem !important; padding:3.5rem 3.75rem 2.5rem !important; } .form-heading { color:var(--ink); font-size:1.08rem; font-weight:800; letter-spacing:-.025em; margin:0 0 .35rem; } .form-copy { color:var(--body); font-size:.88rem; line-height:1.55; margin:0 0 1.35rem; }
        .stTextInput label,.stSelectbox label,.button-label { color:var(--body) !important; font-family:'DM Mono',monospace; font-size:.72rem !important; font-weight:500; letter-spacing:.04em; margin-bottom:9px !important; } .button-label { display:block; height:18px; }
        .stTextInput input,.stSelectbox [data-baseweb="select"] > div { box-sizing:border-box !important; height:48px !important; min-height:48px !important; background:#fff !important; color:var(--ink) !important; border:1px solid #cbd5e1 !important; border-radius:10px !important; box-shadow:none !important; } .stTextInput input { font-family:'DM Mono',monospace; font-size:.82rem; } .stSelectbox [data-baseweb="select"] span { color:var(--ink) !important; } .stTextInput input:focus,.stSelectbox [data-baseweb="select"] > div:focus-within { border-color:var(--safe) !important; box-shadow:0 0 0 3px rgba(11,143,106,.15) !important; }
        [data-baseweb="popover"] [role="listbox"],[data-baseweb="popover"] [role="option"],[data-baseweb="menu"] { background:#fff !important; color:var(--ink) !important; } [data-baseweb="popover"] [role="option"]:hover { background:#f1f5f9 !important; }
        .stButton > button,[data-testid="stFormSubmitButton"] > button { width:100%; height:48px !important; min-height:48px !important; margin-top:0 !important; background:var(--ink) !important; color:#fff !important; border:1px solid var(--ink) !important; border-radius:10px !important; font-family:'DM Mono',monospace; font-size:.72rem; letter-spacing:.06em; text-transform:uppercase; } .stButton > button:hover,[data-testid="stFormSubmitButton"] > button:hover { background:#334155 !important; border-color:#334155 !important; } [data-testid="stForm"] [data-testid="InputInstructions"] { display:none !important; } .advanced-options { border-top:1px solid var(--border); margin-top:1.75rem; padding-top:1.25rem; color:var(--muted); font:.72rem 'DM Mono',monospace; letter-spacing:.08em; text-transform:uppercase; }
        .section { border-top:1px solid var(--border); margin-top:4.5rem; padding-top:1.25rem; } .section-title { font-size:1.6rem; letter-spacing:-.05em; font-weight:800; margin:0; } .metric { background:var(--surface); border:1px solid var(--border); border-radius:12px; padding:22px; min-height:124px; } .metric .value { font-size:2rem; font-weight:800; letter-spacing:-.07em; } .metric .label,.result-alert span,.foot { color:var(--muted); font-size:.76rem; } .result-alert { border-left:4px solid var(--danger); background:#fff; border-radius:10px; box-shadow:var(--shadow); padding:17px 19px; margin:22px 0; } .result-alert.safe { border-left-color:var(--safe); } .result-alert strong { display:block; font-size:1rem; } [data-testid="stDataFrame"] { border:1px solid var(--border); border-radius:10px; } .qr-shell { border:1px solid var(--border); border-radius:12px; padding:22px; background:#fff; box-shadow:var(--shadow); } .uri { background:#f8fafc; color:var(--ink); border-radius:10px; padding:16px; overflow-wrap:anywhere; font:.73rem/1.65 'DM Mono',monospace; } .foot { border-top:1px solid var(--border); margin-top:80px; padding-top:19px; line-height:1.7; } .stAlert { border-radius:10px; }
        @media(max-width:760px) { .block-container { padding:0 1rem 3rem; } .stForm { padding:2.25rem 1.5rem !important; } .hero-copy { padding-right:0; } .stat-card { margin-top:1.5rem; } }
        </style>
        """,
        unsafe_allow_html=True,
    )


inject_css()
st.session_state.setdefault("scan_result", None)

st.markdown(
    """<div class="topbar"><div class="wordmark"><b></b>COLDREVOKE</div><div class="top-note">Read-only approval auditor · v0.3</div></div>""",
    unsafe_allow_html=True,
)
with st.form("audit_form", border=False):
    hero_column, stat_column = st.columns([7, 3], gap="large")
    with hero_column:
        st.markdown("""<div class="hero-copy"><div class="eyebrow">Wallet approval security, without a wallet connection</div><h1>Know what can move your assets.</h1><p>Audit selected public-token approvals, then create an unsigned revocation request for your hardware or mobile wallet to verify and sign independently.</p><div class="hero-footer"><span>No wallet connect</span><span>No private keys</span><span>No transaction broadcast</span></div></div>""", unsafe_allow_html=True)
    with stat_column:
        st.markdown("""<div class="stat-card"><div class="aside-label">Operating model</div><div class="aside-number">0</div><p class="aside-copy">Private keys handled by ColdRevoke.</p><div class="stat-divider"></div><div class="aside-label">Read-only</div><p class="aside-copy" style="margin-top:.55rem">Public blockchain data in. Unsigned wallet request out.</p></div>""", unsafe_allow_html=True)
    st.divider()
    st.markdown('<p class="form-heading">Check a public wallet address</p><p class="form-copy">ColdRevoke only performs read-only RPC calls. A result covers the curated registry, not every historic approval on a wallet.</p>', unsafe_allow_html=True)
    address_column, network_column, action_column = st.columns([5, 3, 2], gap="small")
    with address_column:
        wallet_address = st.text_input("Wallet address", placeholder="0x…")
    with network_column:
        chain_key = st.selectbox("Network", options=list(CHAINS), format_func=lambda key: CHAINS[key]["name"])
    with action_column:
        st.markdown('<span class="button-label">Audit action</span>', unsafe_allow_html=True)
        scan = st.form_submit_button("Check approvals", use_container_width=True)
    st.markdown('<div class="advanced-options">Advanced options</div>', unsafe_allow_html=True)
    with st.expander("Advanced · use a custom RPC endpoint"):
        custom_rpc = st.text_input("Custom RPC (optional)", placeholder="https://your-rpc.example", help="Used only for this request and never stored.")

if scan:
    if not Web3.is_address(wallet_address):
        st.error("Enter a valid public EVM address. No network request was sent.")
    else:
        with st.spinner(f"Reading {CHAINS[chain_key]['name']}…"):
            try:
                st.session_state.scan_result = scan_chain(wallet_address, chain_key, custom_rpc or None)
            except Exception as exc:  # noqa: BLE001
                st.error(f"The audit could not complete: {exc}")

report = st.session_state.scan_result
if report:
    score = compute_risk_score(report)
    st.markdown('<section class="section"><div class="section-label">Audit result</div><h2 class="section-title">Approval exposure</h2></section>', unsafe_allow_html=True)
    alert_class = "safe" if not report["risks"] else ""
    headline = "No flagged approvals found in this registry." if not report["risks"] else f"{len(report['risks'])} approval(s) need your attention."
    subline = "This does not prove the wallet has no other approvals." if not report["risks"] else "Review every contract and operator before creating a revocation request."
    st.markdown(f'<div class="result-alert {alert_class}"><strong>{headline}</strong><span>{subline}</span></div>', unsafe_allow_html=True)
    score_col, balance_col, gas_col = st.columns(3, gap="small")
    score_col.markdown(f'<div class="metric"><div class="value">{score}<span style="font-size:1rem">/100</span></div><div class="label">Registry risk score</div></div>', unsafe_allow_html=True)
    balance_col.markdown(f'<div class="metric"><div class="value">{(report["eth_balance"] or 0):.4f}</div><div class="label">{report["native_symbol"]} balance</div></div>', unsafe_allow_html=True)
    gas_text = "—" if report["gas_gwei"] is None else f"{report['gas_gwei']:.1f}"
    gas_col.markdown(f'<div class="metric"><div class="value">{gas_text}</div><div class="label">Current gas · gwei</div></div>', unsafe_allow_html=True)

    st.markdown('<section class="section"><div class="section-label">Curated registry scan</div><h2 class="section-title">What was checked</h2></section>', unsafe_allow_html=True)
    if report["rows"]:
        import pandas as pd
        frame = pd.DataFrame(report["rows"])[["id", "token", "spender", "allowance", "risk"]]
        st.dataframe(frame, use_container_width=True, hide_index=True, column_config={"id": "#", "token": "Asset", "spender": "Spender / operator", "allowance": "Permission", "risk": "Status"})
    else:
        st.warning("No registry calls returned data. Try a different RPC endpoint.")
    if report["errors"]:
        st.caption(f"{len(report['errors'])} contract call(s) could not be completed; this audit is partial.")

    if report["risks"]:
        st.markdown('<section class="section"><div class="section-label">Air-gapped action</div><h2 class="section-title">Create a revocation request</h2></section>', unsafe_allow_html=True)
        options = {risk["id"]: f"{risk['token_name']} → {risk['spender_name']} · {risk['risk']}" for risk in report["risks"]}
        selected_id = st.selectbox("Flagged approval", options=list(options), format_func=lambda item: options[item])
        selected = next(item for item in report["risks"] if item["id"] == selected_id)
        uri = build_revoke_uri(selected)
        image = qr_image(uri)
        image_bytes = png_bytes(image)
        qr_column, detail_column = st.columns([1, 1.25], gap="large")
        with qr_column:
            st.markdown('<div class="qr-shell">', unsafe_allow_html=True)
            st.image(image_bytes, caption="Unsigned EIP-681 revocation request", use_container_width=True)
            st.download_button("Download QR · PNG", image_bytes, file_name=f"coldrevoke_{selected['token_name']}_revoke.png", mime="image/png", use_container_width=True)
            st.markdown('</div>', unsafe_allow_html=True)
        with detail_column:
            st.markdown('<div class="section-label">Wallet-readable request</div>', unsafe_allow_html=True)
            st.markdown(f'<div class="uri">{uri}</div>', unsafe_allow_html=True)
            st.markdown("Before signing, verify the chain, token contract, spender/operator, and the `0` or `false` value on the signing-device screen. ColdRevoke cannot sign or broadcast this request.")

st.markdown('<div class="foot"><strong>Scope note.</strong> ColdRevoke reads a conservative contract registry through public RPCs. It does not index every approval event and cannot guarantee a complete wallet history. Never enter a seed phrase or private key; this app will never ask for one.</div>', unsafe_allow_html=True)
