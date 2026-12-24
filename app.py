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
        :root { --canvas:#f6f7f9; --surface:#fff; --border:#e3e6ea; --ink:#0f172a; --muted:#64748b; --body:#475569; --safe:#0b8f6a; --danger:#c51616; --shadow:0 1px 2px rgba(16,24,40,.04),0 8px 24px rgba(16,24,40,.06); --radius:16px; }
        .stApp, [data-testid="stAppViewContainer"] { background:var(--canvas); color:var(--ink); font-family:Manrope,Arial,sans-serif; }
        [data-testid="stHeader"], [data-testid="stToolbar"] { background:transparent !important; }
        .block-container { max-width:1200px; padding:0 32px 32px; margin:0 auto; }
        @media(max-width:639px){ .block-container{ padding:0 20px 32px; } }

        @keyframes fadeIn { from { opacity:0; transform:translateY(16px); } to { opacity:1; transform:translateY(0); } }
        .fade-in { animation: fadeIn .7s ease-out both; }

        /* ---------- Header ---------- */
        .topbar { min-height:70px; display:flex; align-items:center; justify-content:space-between; border-bottom:1px solid var(--border); margin-bottom:40px; }
        @media(max-width:639px){ .topbar{ margin-bottom:32px; } }
        .wordmark { color:var(--ink); font-size:1.04rem; font-weight:800; letter-spacing:-.045em; text-decoration:none; }
        .wordmark b { display:inline-block; width:10px; height:10px; margin-right:9px; background:var(--ink); }
        .top-note { font-family:'DM Mono',monospace; font-size:.72rem; letter-spacing:.14em; text-transform:uppercase; color:var(--muted); }

        /* ---------- Hero card ---------- */
        .hero-card { background:var(--surface); border:1px solid var(--border); border-radius:var(--radius); box-shadow:var(--shadow); overflow:hidden; margin-bottom:24px; }
        .hero-grid { display:grid; }
        @media(min-width:1024px){ .hero-grid{ grid-template-columns: 1fr 345px; } }
        @media(max-width:1023px){ .hero-grid{ grid-template-columns: 1fr; } }
        .hero-text { padding:44px 40px; }
        .hero-text .eyebrow { margin:0 0 16px; font-family:'DM Mono',monospace; font-size:.72rem; letter-spacing:.14em; text-transform:uppercase; color:var(--muted); }
        .hero-text h1 { color:var(--ink); font-size:clamp(2.45rem,5vw,3.1rem); font-weight:800; line-height:1.04; letter-spacing:-.02em; margin:0 0 20px 0; }
        .hero-text p { color:var(--body); font-size:1.02rem; line-height:1.6; max-width:46ch; margin:0 0 28px 0; }
        .badges { display:flex; flex-wrap:wrap; gap:8px; color:var(--muted); margin-top:0; }
        .badges span::before { content:'•'; color:var(--safe); margin-right:.45rem; }
        .hero-panel { padding:44px 28px 20px 28px; display:flex; flex-direction:column; justify-content:space-between; min-height:236px; }
        @media(max-width:1023px){ .hero-panel{ min-height:236px; } }
        @media(max-width:639px){
          .hero-text{ padding:36px 24px; }
          .hero-panel{ padding:36px 24px 20px 24px; }
        }
        .scanner-art { width:345px; height:280px; aspect-ratio:390/316; background:var(--canvas); border:1px solid var(--border); border-radius:12px; margin-left:auto; margin-right:0; flex-shrink:0; }
        @media(max-width:1023px){ .scanner-art{ width:100%; max-width:345px; margin:0 auto; } }
        .operating-model{ }
        .aside-label,.section-label{ font-family:'DM Mono',monospace; font-size:.72rem; letter-spacing:.14em; text-transform:uppercase; color:var(--muted); margin:0; }
        .aside-number { color:var(--ink); font-size:2.6rem; font-weight:800; line-height:1; letter-spacing:-.05em; margin:.35rem 0 .65rem 0; }
        .aside-copy { color:var(--body); font-size:.84rem; line-height:1.55; margin:0 0 1rem 0; }
        .stat-divider { border-top:1px solid var(--border); margin:2rem 0 1rem 0; }

        /* ---------- Check approvals card ---------- */
        .scan-card { background:var(--surface); border:1px solid var(--border); border-radius:var(--radius); box-shadow:var(--shadow); margin-top:24px; margin-bottom:24px; }
        @media(min-width:640px){ .scan-card{ padding:20px 28px 20px 28px; } }
        @media(max-width:639px){ .scan-card{ padding:20px 20px 20px 20px; } }
        .form-head { display:flex; align-items:center; justify-content:space-between; gap:14px; margin-top:20px; }
        @media(max-width:767px){ .form-head{ flex-direction:column; align-items:flex-start; gap:8px; } }
        .form-icon { width:44px; height:44px; border-radius:10px; background:var(--canvas); border:1px solid var(--border); display:flex; align-items:center; justify-content:center; font-size:22px; flex-shrink:0; }
        .form-title-group { flex:1; min-width:0; }
        .form-heading { color:var(--ink); font-size:1.08rem; font-weight:800; letter-spacing:-.025em; margin:0 0 4px 0; }
        .form-copy { color:var(--body); font-size:.88rem; line-height:1.55; margin:0; }
        .view-example { font-family:'DM Mono',monospace; font-size:.72rem; letter-spacing:.04em; color:var(--ink); text-decoration:none; font-weight:500; white-space:nowrap; margin-left:auto; }
        @media(max-width:767px){ .view-example{ white-space:normal; margin-left:0; margin-top:8px; } }
        .form-row { display:flex; gap:12px; padding:20px 0; align-items:stretch; }
        @media(min-width:768px){
          .stColumn:nth-child(1){ flex:1 1 0; min-width:0; }
          .stColumn:nth-child(2){ flex:0 0 218px; max-width:218px; }
          .stColumn:nth-child(3){ flex:0 0 176px; max-width:176px; }
          .stColumn + .stColumn{ margin-left:12px; }
        }
        @media(max-width:767px){
          .stColumn{ width:100%; flex:0 0 100%; }
          .stColumn + .stColumn{ margin-left:0; margin-top:12px; }
        }
        .stColumn > div{ width:100%; }
        .stTextInput input,.stSelectbox [data-baseweb="select"] > div { height:48px !important; min-height:48px !important; background:#fff !important; color:var(--ink) !important; border:1px solid #cbd5e1 !important; border-radius:10px !important; box-shadow:none !important; }
        .stTextInput input { font-family:'DM Mono',monospace; font-size:.82rem; }
        .stSelectbox [data-baseweb="select"] span { color:var(--ink) !important; }
        .stTextInput input:focus,.stSelectbox [data-baseweb="select"] > div:focus-within { border-color:var(--safe) !important; box-shadow:0 0 0 3px rgba(11,143,106,.15) !important; }
        [data-baseweb="popover"] [role="listbox"],[data-baseweb="popover"] [role="option"],[data-baseweb="menu"] { background:#fff !important; color:var(--ink) !important; }
        [data-baseweb="popover"] [role="option"]:hover { background:#f1f5f9 !important; }
        .stTextInput label,.stSelectbox label,.button-label { color:var(--body) !important; font-family:'DM Mono',monospace; font-size:.72rem !important; font-weight:500; letter-spacing:.04em; margin-bottom:6px !important; display:block; }
        .button-label { height:auto; margin-bottom:6px; }
        .stButton > button,[data-testid="stFormSubmitButton"] > button { width:100% !important; height:48px !important; min-height:48px !important; margin-top:0 !important; background:var(--ink) !important; color:#fff !important; border:1px solid var(--ink) !important; border-radius:10px !important; font-family:'DM Mono',monospace; font-size:.72rem; letter-spacing:.06em; text-transform:uppercase; }
        .stButton > button:hover,[data-testid="stFormSubmitButton"] > button:hover { background:#334155 !important; border-color:#334155 !important; }
        [data-testid="stForm"] [data-testid="InputInstructions"] { display:none !important; }

        /* ---------- Advanced ---------- */
        .advanced-options { border-top:1px solid var(--border); margin-top:24px; padding-top:12px; min-height:48px; color:var(--muted); font:.72rem 'DM Mono',monospace; letter-spacing:.08em; text-transform:uppercase; }

        /* ---------- Sections ---------- */
        .section { border-top:1px solid var(--border); margin-top:24px; padding-top:12px; }
        .section-title { font-size:1.6rem; letter-spacing:-.05em; font-weight:800; margin:0; }

        /* ---------- Results card ---------- */
        .results-card { background:var(--surface); border:1px solid var(--border); border-radius:var(--radius); box-shadow:var(--shadow); margin-top:24px; }
        @media(min-width:640px){ .results-card{ padding:16px 28px 16px 28px; } }
        @media(max-width:639px){ .results-card{ padding:16px 20px 16px 20px; } }
        .results-head { display:flex; align-items:center; justify-content:space-between; padding:16px 0; gap:12px; }
        .results-title { font-size:1.6rem; letter-spacing:-.05em; font-weight:800; color:var(--ink); margin:0; }
        .status-badge { display:inline-flex; align-items:center; gap:6px; padding:4px 10px; border-radius:20px; font-size:.78rem; font-weight:600; }
        .status-safe { background:rgba(11,143,106,.1); color:var(--safe); border:1px solid rgba(11,143,106,.2); }
        .status-danger { background:rgba(197,22,22,.1); color:var(--danger); border:1px solid rgba(197,22,22,.2); }
        .empty-state { display:flex; align-items:center; gap:14px; margin:14px 0; }
        .empty-icon { width:40px; height:40px; border-radius:10px; background:var(--canvas); border:1px solid var(--border); display:flex; align-items:center; justify-content:center; font-size:20px; flex-shrink:0; }
        .empty-text { color:var(--body); font-size:.94rem; line-height:1.55; margin:0; }
        .metric { background:var(--surface); border:1px solid var(--border); border-radius:12px; padding:22px; min-height:124px; }
        .metric .value { font-size:2rem; font-weight:800; letter-spacing:-.07em; }
        .metric .label { color:var(--muted); font-size:.76rem; }

        /* ---------- QR ---------- */
        .qr-layout { display:flex; gap:20px; align-items:flex-start; }
        @media(max-width:767px){ .qr-layout{ flex-direction:column; } }
        .qr-shell { border:1px solid var(--border); border-radius:12px; background:#fff; box-shadow:var(--shadow); width:224px; height:224px; flex-shrink:0; display:flex; align-items:center; justify-content:center; padding:0; }
        .qr-shell img{ width:224px; height:224px; object-fit:contain; display:block; }
        .qr-caption { color:var(--muted); font-size:.85rem; margin-top:8px; }
        .uri-block { flex:1; min-width:0; }
        .uri { background:#f8fafc; color:var(--ink); border-radius:10px; padding:16px; overflow-wrap:anywhere; word-break:break-all; font:.73rem/1.65 'DM Mono',monospace; }

        /* ---------- Misc ---------- */
        .foot { border-top:1px solid var(--border); margin-top:48px; padding-top:24px; line-height:1.7; color:var(--muted); font-size:.85rem; }
        [data-testid="stDataFrame"] { border:1px solid var(--border); border-radius:10px; overflow:hidden !important; }
        .stAlert { border-radius:10px; }
        </style>
        """,
        unsafe_allow_html=True,
    )


inject_css()
st.session_state.setdefault("scan_result", None)

# ---------- Header ----------
st.markdown(
    """<div class="topbar"><div class="wordmark"><b></b>COLDREVOKE</div><div class="top-note">Read-only approval auditor · v0.3</div></div>""",
    unsafe_allow_html=True,
)

# ---------- Hero card ----------
st.markdown(
    """
    <div class="hero-card fade-in">
        <div class="hero-grid">
            <div class="hero-text">
                <div class="eyebrow">Wallet approval security, without a wallet connection</div>
                <h1>Know what can move your assets.</h1>
                <p>Audit selected public-token approvals, then create an unsigned revocation request for your hardware or mobile wallet to verify and sign independently.</p>
                <div class="badges"><span>No wallet connect</span><span>No private keys</span><span>No transaction broadcast</span></div>
            </div>
            <div class="hero-panel">
                <div class="scanner-art" aria-hidden="true"></div>
                <div class="operating-model">
                    <div class="aside-label">Operating model</div>
                    <div class="aside-number">0</div>
                    <p class="aside-copy">Private keys handled by ColdRevoke.</p>
                    <div class="stat-divider"></div>
                    <div class="aside-label">Read-only</div>
                    <p class="aside-copy" style="margin-top:.55rem">Public blockchain data in. Unsigned wallet request out.</p>
                </div>
            </div>
        </div>
    </div>
    """,
    unsafe_allow_html=True,
)

# ---------- Check approvals card ----------
with st.form("audit_form", border=False):
    st.markdown('<div class="scan-card fade-in">', unsafe_allow_html=True)
    st.markdown(
        """
        <div class="form-head">
            <div class="form-icon">\U0001F50D</div>
            <div class="form-title-group">
                <p class="form-heading">Check a public wallet address</p>
                <p class="form-copy">ColdRevoke only performs read-only RPC calls. A result covers the curated registry, not every historic approval on a wallet.</p>
            </div>
            <a class="view-example" href="#">View example</a>
        </div>
        """,
        unsafe_allow_html=True,
    )
    st.markdown('<div class="form-row">', unsafe_allow_html=True)
    address_column, network_column, action_column = st.columns([5, 3, 2], gap="small")
    with address_column:
        wallet_address = st.text_input("Wallet address", placeholder="0x…")
    with network_column:
        chain_key = st.selectbox("Network", options=list(CHAINS), format_func=lambda key: CHAINS[key]["name"])
    with action_column:
        st.markdown('<span class="button-label">Audit action</span>', unsafe_allow_html=True)
        scan = st.form_submit_button("Check approvals", use_container_width=True)
    st.markdown('</div>', unsafe_allow_html=True)
    st.markdown('<div class="advanced-options">Advanced options</div>', unsafe_allow_html=True)
    with st.expander("Advanced · use a custom RPC endpoint"):
        custom_rpc = st.text_input("Custom RPC (optional)", placeholder="https://your-rpc.example", help="Used only for this request and never stored.")
    st.markdown('</div>', unsafe_allow_html=True)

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
    st.markdown('<div class="results-card fade-in">', unsafe_allow_html=True)
    alert_class = "status-safe" if not report["risks"] else "status-danger"
    badge_text = "No flagged approvals" if not report["risks"] else f"{len(report['risks'])} approval(s) need attention"
    st.markdown(
        f"""
        <div class="results-head">
            <div class="results-title">Approval exposure</div>
            <div class="status-badge {alert_class}">{badge_text}</div>
        </div>
        """,
        unsafe_allow_html=True,
    )
    if not report["risks"]:
        st.markdown(
            """
            <div class="empty-state">
                <div class="empty-icon">\u2705</div>
                <p class="empty-text">This does not prove the wallet has no other approvals.</p>
            </div>
            """,
            unsafe_allow_html=True,
        )
    else:
        st.markdown(
            f'<p class="empty-text" style="margin:14px 0 0 0;">Review every contract and operator before creating a revocation request.</p>',
            unsafe_allow_html=True,
        )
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
        st.markdown('<div class="qr-layout">', unsafe_allow_html=True)
        st.markdown('<div class="qr-shell">', unsafe_allow_html=True)
        st.image(image_bytes, caption="Unsigned EIP-681 revocation request", use_container_width=True)
        st.download_button("Download QR · PNG", image_bytes, file_name=f"coldrevoke_{selected['token_name']}_revoke.png", mime="image/png", use_container_width=True)
        st.markdown('</div>', unsafe_allow_html=True)
        st.markdown('<div class="uri-block">', unsafe_allow_html=True)
        st.markdown('<div class="section-label">Wallet-readable request</div>', unsafe_allow_html=True)
        st.markdown(f'<div class="uri">{uri}</div>', unsafe_allow_html=True)
        st.markdown("Before signing, verify the chain, token contract, spender/operator, and the `0` or `false` value on the signing-device screen. ColdRevoke cannot sign or broadcast this request.")
        st.markdown('</div>', unsafe_allow_html=True)
        st.markdown('</div>', unsafe_allow_html=True)
    st.markdown('</div>', unsafe_allow_html=True)

st.markdown('<div class="foot"><strong>Scope note.</strong> ColdRevoke reads a conservative contract registry through public RPCs. It does not index every approval event and cannot guarantee a complete wallet history. Never enter a seed phrase or private key; this app will never ask for one.</div>', unsafe_allow_html=True)
