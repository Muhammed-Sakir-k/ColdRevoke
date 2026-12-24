"""ColdRevoke's intentionally minimal, read-only Streamlit dashboard."""

from __future__ import annotations

import base64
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


def short_addr(addr: str) -> str:
    if not addr:
        return ""
    return f"{addr[:6]}…{addr[-4:]}"


def inject_css() -> None:
    st.markdown(
        """
        <style>
        @import url('https://fonts.googleapis.com/css2?family=DM+Mono:wght@400;500&family=Manrope:wght@400;500;600;700;800&display=swap');
        :root { --canvas:#f6f7f9; --surface:#fff; --border:#e3e6ea; --ink:#0f172a; --muted:#64748b; --body:#475569; --safe:#0b8f6a; --danger:#c51616; --radius:12px; }
        .stApp, [data-testid="stAppViewContainer"] { background:var(--canvas); color:var(--ink); font-family:Manrope,Arial,sans-serif; }
        [data-testid="stHeader"], [data-testid="stToolbar"] { background:transparent !important; }
        .cr-wrap { max-width:1200px; margin:0 auto; padding:0 32px; }
        @media(max-width:639px){ .cr-wrap{ padding:0 20px; } }

        /* ---------- Header ---------- */
        .topbar { min-height:70px; display:flex; align-items:center; justify-content:space-between; border-bottom:1px solid var(--border); margin-bottom:24px; }
        .wordmark { color:var(--ink); font-size:1.04rem; font-weight:800; letter-spacing:-.045em; text-decoration:none; }
        .wordmark b { display:inline-block; width:10px; height:10px; margin-right:9px; background:var(--ink); }
        .top-note { font-family:'DM Mono',monospace; font-size:.72rem; letter-spacing:.14em; text-transform:uppercase; color:var(--muted); }

        /* ---------- Card base ---------- */
        .card { background:var(--surface); border:1px solid var(--border); border-radius:12px; padding:24px 32px; margin-bottom:24px; }
        .card:last-child{ margin-bottom:0; }

        /* ---------- Hero ---------- */
        .hero { background:var(--canvas); }
        .hero-grid{ display:grid; gap:24px; }
        @media(min-width:1024px){ .hero-grid{ grid-template-columns: 1fr 370px; } }
        @media(max-width:1023px){ .hero-grid{ grid-template-columns: 1fr; } }
        .hero-left .subtitle{ color:var(--body); font-size:1rem; line-height:1.5; margin:0 0 14px 0; display:-webkit-box; -webkit-line-clamp:2; -webkit-box-orient:vertical; overflow:hidden; }
        .badges{ display:flex; gap:12px; margin-top:8px; flex-wrap:wrap; }
        .badge{ display:inline-flex; align-items:center; gap:6px; height:36px; padding:0 12px; border-radius:8px; background:var(--surface); border:1px solid var(--border); font-size:.85rem; color:var(--ink); font-weight:500; }
        .badge .bi{ font-size:1rem; }
        .hero-panel{ padding:20px; background:var(--surface); border:1px solid var(--border); border-radius:10px; }
        .op-label{ font-family:'DM Mono',monospace; font-size:.72rem; letter-spacing:.14em; text-transform:uppercase; color:var(--muted); margin:0 0 8px 0; }
        .op-number{ color:var(--ink); font-size:48px; font-weight:800; line-height:1; letter-spacing:-.05em; margin:0 0 10px 0; }
        .op-divider{ border-top:1px solid var(--border); margin:10px 0; }
        .op-readonly{ margin:0 0 6px 0; font-weight:600; color:var(--ink); font-size:.88rem; }
        .op-desc{ color:var(--body); font-size:.88rem; line-height:1.55; margin:0; }

        /* ---------- Scan card ---------- */
        .scan-head{ display:flex; align-items:center; justify-content:space-between; gap:12px; margin-bottom:8px; }
        .scan-icon{ width:44px; height:44px; border-radius:10px; background:var(--canvas); border:1px solid var(--border); display:flex; align-items:center; justify-content:center; font-size:22px; flex-shrink:0; }
        .scan-title{ font-size:1.08rem; font-weight:800; color:var(--ink); letter-spacing:-.025em; margin:0; }
        .view-example{ font-family:'DM Mono',monospace; font-size:.72rem; letter-spacing:.04em; color:var(--ink); text-decoration:none; font-weight:500; white-space:nowrap; margin-left:auto; }
        @media(max-width:767px){ .view-example{ white-space:normal; margin-left:0; margin-top:8px; } }
        .scan-sub{ color:var(--body); font-size:.88rem; line-height:1.55; margin:0 0 0 0; }
        .form-row{ display:flex; gap:12px; padding:20px 0; align-items:stretch; }
        @media(min-width:768px){
          .col-input{ flex:1 1 0; min-width:0; }
          .col-dropdown{ flex:0 0 25%; max-width:25%; }
          .col-button{ flex:0 0 20%; max-width:20%; }
          .col-input + .col-dropdown, .col-dropdown + .col-button{ margin-left:12px; }
        }
        @media(max-width:767px){
          .col-input,.col-dropdown,.col-button{ width:100%; flex:0 0 100%; }
          .col-dropdown,.col-button{ margin-top:12px; margin-left:0; }
        }
        .stColumn > div{ width:100%; }

        /* ---------- Advanced ---------- */
        .advanced{ border-top:1px solid var(--border); padding-top:16px; margin-top:20px; }

        /* ---------- Results card ---------- */
        .results-head{ display:flex; align-items:center; justify-content:space-between; padding:16px 0; gap:12px; }
        .results-title{ display:flex; align-items:center; gap:8px; font-size:1rem; font-weight:700; color:var(--ink); margin:0; }
        .scan-complete{ display:inline-flex; align-items:center; gap:6px; padding:4px 10px; border-radius:20px; border:1px solid var(--border); font-size:.78rem; font-weight:600; color:var(--ink); }
        .summary{ color:var(--body); font-size:.94rem; line-height:1.55; margin:10px 0 0 0; }
        .summary b{ color:var(--ink); }

        table.audit{ width:100%; border-collapse:collapse; font-size:.9rem; margin-top:12px; }
        table.audit th{ background:#f8fafc; color:var(--muted); font-size:.75rem; text-transform:uppercase; letter-spacing:.08em; font-weight:600; padding:10px 8px; text-align:left; border-bottom:1px solid var(--border); }
        table.audit td{ padding:10px 8px; border-bottom:1px solid var(--border); color:var(--ink); vertical-align:middle; }
        table.audit tr:last-child td{ border-bottom:none; }
        table.audit tr:hover td{ background:var(--canvas); }
        .spender-name{ display:block; font-weight:600; color:var(--ink); font-size:.88rem; }
        .spender-addr{ display:block; color:var(--muted); font-size:.78rem; font-family:'DM Mono',monospace; margin-top:2px; overflow-wrap:anywhere; }
        .risk-pill{ display:inline-flex; align-items:center; gap:6px; padding:3px 8px; border-radius:6px; font-size:.78rem; font-weight:600; }
        .risk-unlimited{ background:rgba(197,22,22,.1); color:var(--danger); border:1px solid rgba(197,22,22,.2); }

        .select-row{ margin-top:16px; }
        .select-label{ font-family:'DM Mono',monospace; font-size:.72rem; letter-spacing:.08em; text-transform:uppercase; color:var(--muted); margin:0 0 8px 0; display:block; }
        .select-controls{ display:flex; gap:12px; align-items:stretch; }
        @media(min-width:768px){ .select-dropdown{ flex:1; min-width:0; } .select-button{ flex:0 0 176px; max-width:176px; } }
        @media(max-width:767px){ .select-controls{ flex-direction:column; } .select-dropdown,.select-button{ width:100%; } .select-button{ margin-top:12px; margin-left:0; }

        /* ---------- QR card ---------- */
        .qr-layout{ display:flex; gap:24px; align-items:center; }
        @media(max-width:767px){ .qr-layout{ flex-direction:column; align-items:flex-start; } }
        .qr-box{ width:224px; height:224px; border:1px solid var(--border); border-radius:10px; background:#fff; display:flex; align-items:center; justify-content:center; flex-shrink:0; overflow:hidden; }
        .qr-box img{ width:224px; height:224px; object-fit:contain; display:block; }
        .qr-content{ flex:1; min-width:0; }
        .qr-title{ font-size:1rem; font-weight:700; color:var(--ink); margin:0 0 8px 0; }
        .qr-desc{ color:var(--body); font-size:.94rem; line-height:1.55; margin:0 0 10px 0; }
        .qr-summary{ font-weight:600; color:var(--ink); font-size:.9rem; margin:0 0 10px 0; }
        .qr-summary b{ color:var(--ink); }
        .qr-uri{ background:#f8fafc; color:var(--ink); border-radius:10px; padding:16px; overflow-wrap:anywhere; word-break:break-all; font:.73rem/1.65 'DM Mono',monospace; margin:0 0 10px 0; }
        .copy-uri{ font-family:'DM Mono',monospace; font-size:.72rem; letter-spacing:.04em; color:var(--ink); text-decoration:none; font-weight:500; display:inline-flex; align-items:center; gap:6px; }

        /* ---------- Footer ---------- */
        .footer{ border-top:1px solid var(--border); padding:20px 0; margin-top:24px; display:flex; align-items:center; justify-content:space-between; gap:12px; }
        .footer-info{ display:flex; align-items:center; gap:8px; font-size:.85rem; color:var(--muted); }
        .footer-tagline{ font-family:'DM Mono',monospace; font-size:.72rem; letter-spacing:.08em; text-transform:uppercase; font-weight:600; color:var(--ink); white-space:nowrap; }

        /* ---------- Widgets ---------- */
        .stTextInput input,.stSelectbox [data-baseweb="select"] > div { height:48px !important; min-height:48px !important; background:#fff !important; color:var(--ink) !important; border:1px solid #cbd5e1 !important; border-radius:10px !important; box-shadow:none !important; }
        .stTextInput input { font-family:'DM Mono',monospace; font-size:.82rem; }
        .stSelectbox [data-baseweb="select"] span { color:var(--ink) !important; }
        .stTextInput input:focus,.stSelectbox [data-baseweb="select"] > div:focus-within { border-color:var(--safe) !important; box-shadow:0 0 0 3px rgba(11,143,106,.15) !important; }
        [data-baseweb="popover"] [role="listbox"],[data-baseweb="popover"] [role="option"],[data-baseweb="menu"] { background:#fff !important; color:var(--ink) !important; }
        [data-baseweb="popover"] [role="option"]:hover { background:#f1f5f9 !important; }
        .stTextInput label,.stSelectbox label{ color:var(--body) !important; font-family:'DM Mono',monospace; font-size:.72rem !important; font-weight:500; letter-spacing:.04em; margin-bottom:6px !important; display:block; }
        .stButton > button,[data-testid="stFormSubmitButton"] > button { width:100% !important; height:48px !important; min-height:48px !important; margin-top:0 !important; background:var(--ink) !important; color:#fff !important; border:1px solid var(--ink) !important; border-radius:10px !important; font-family:'DM Mono',monospace; font-size:.72rem; font-weight:600; letter-spacing:.06em; text-transform:uppercase; display:inline-flex; align-items:center; justify-content:center; gap:8px; padding:0 16px; }
        .stButton > button:hover,[data-testid="stFormSubmitButton"] > button:hover { background:#334155 !important; border-color:#334155 !important; }
        [data-testid="stForm"] [data-testid="InputInstructions"] { display:none !important; }
        [data-testid="stExpander"]{ border:none !important; margin-top:8px; }
        [data-testid="stExpander"] > div[role="button"]{ width:100%; text-align:left; background:none !important; border:none !important; padding:0 !important; font-family:'DM Mono',monospace; font-size:.72rem; font-weight:500; letter-spacing:.08em; text-transform:uppercase; color:var(--muted); display:flex; align-items:center; justify-content:space-between; gap:12px; }
        </style>
        """,
        unsafe_allow_html=True,
    )


inject_css()
st.session_state.setdefault("scan_result", None)
st.session_state.setdefault("qr_uri", None)
st.session_state.setdefault("qr_selected", None)

# ---------- Header ----------
st.markdown(
    """
    <div class="topbar">
        <a class="wordmark" href="#"><b></b>COLDREVOKE</a>
        <div class="top-note">Read-only approval auditor &middot; v0.3</div>
    </div>
    """,
    unsafe_allow_html=True,
)

# ---------- Hero card ----------
st.markdown(
    """
    <div class="card hero fade-in">
        <div class="hero-grid">
            <div class="hero-left">
                <p class="subtitle">Audit and revoke dangerous smart contract approvals without ever connecting your wallet to a website.</p>
                <div class="badges">
                    <span class="badge"><span class="bi">\u2709</span>No wallet connect</span>
                    <span class="badge"><span class="bi">\U0001F510</span>No private keys</span>
                    <span class="badge"><span class="bi">\U0001F6E1</span>No transaction broadcast</span>
                </div>
            </div>
            <div class="hero-panel">
                <div class="op-label">OPERATING MODEL</div>
                <div class="op-number">0</div>
                <div class="op-divider"></div>
                <div class="op-readonly">Read-only</div>
                <p class="op-desc">Public blockchain data in. Unsigned wallet request out.</p>
            </div>
        </div>
    </div>
    """,
    unsafe_allow_html=True,
)

# ---------- Scan card ----------
with st.form("audit_form", border=False):
    st.markdown('<div class="card scan-card fade-in">', unsafe_allow_html=True)
    st.markdown(
        """
        <div class="scan-head">
            <div class="scan-icon">\U0001F50D</div>
            <div class="scan-title">Check a public wallet address</div>
            <a class="view-example" href="#">View example &rarr;</a>
        </div>
        <p class="scan-sub">ColdRevoke only performs read-only RPC calls. A result covers the curated registry, not every historic approval on a wallet.</p>
        <div class="form-row">
        """,
        unsafe_allow_html=True,
    )
    col1, col2, col3 = st.columns([55, 25, 20], gap="small")
    with col1:
        st.markdown('<div class="col-input">', unsafe_allow_html=True)
        wallet_address = st.text_input("Wallet address", placeholder="0x…", label_visibility="collapsed")
        st.markdown('</div>', unsafe_allow_html=True)
    with col2:
        st.markdown('<div class="col-dropdown">', unsafe_allow_html=True)
        chain_key = st.selectbox("Network", options=list(CHAINS), format_func=lambda k: CHAINS[k]["name"], label_visibility="collapsed")
        st.markdown('</div>', unsafe_allow_html=True)
    with col3:
        st.markdown('<div class="col-button">', unsafe_allow_html=True)
        st.markdown('<span class="button-label">Audit action</span>', unsafe_allow_html=True)
        scan = st.form_submit_button("\U0001F50D Check approvals", use_container_width=True)
        st.markdown('</div>', unsafe_allow_html=True)
    st.markdown('</div>', unsafe_allow_html=True)
    st.markdown('<div class="advanced">', unsafe_allow_html=True)
    with st.expander("\u2699 Advanced &middot; Use a custom RPC endpoint", expanded=False):
        custom_rpc = st.text_input("Custom RPC (optional)", placeholder="https://your-rpc.example", help="Used only for this request and never stored.")
    st.markdown('</div>', unsafe_allow_html=True)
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

    # ---------- Results card ----------
    st.markdown(
        f"""
        <div class="card results-card fade-in">
            <div class="results-head">
                <div class="results-title"><span>\U0001F4CA</span>Approval results</div>
                <div class="scan-complete">SCAN COMPLETE</div>
            </div>
            <p class="summary">Scanned <b>{short_addr(wallet_address)}</b> on <b>{report['chain']}</b>. {len(report['risks'])} critical risk found.</p>
        """,
        unsafe_allow_html=True,
    )

    # Table
    if report["rows"]:
        rows_html = ""
        for r in report["rows"]:
            risk_cls = "risk-unlimited" if r["risk"] == "UNLIMITED" else ""
            risk_label = r["risk"]
            rows_html += (
                f"<tr>"
                f"<td>{r['token_name']}</td>"
                f"<td><span class='spender-name'>{r['spender_name']}</span><span class='spender-addr'>{short_addr(r['spender_addr'])}</span></td>"
                f"<td>{'&#8734;' if r['allowance'] == '\u221e' else r['allowance']}</td>"
                f"<td><span class='risk-pill {risk_cls}'>{risk_label}</span></td>"
                f"</tr>"
            )
        st.markdown(
            f"""
            <table class="audit">
                <thead><tr><th>Token</th><th>Spender</th><th>Allowance</th><th>Risk level</th></tr></thead>
                <tbody>{rows_html}</tbody>
            </table>
            """,
            unsafe_allow_html=True,
        )
    else:
        st.info("No allowance data retrieved.")

    # Select approval row
    st.markdown('<div class="select-row"><span class="select-label">Select approval</span><div class="select-controls">', unsafe_allow_html=True)
    sel1, sel2 = st.columns([4, 1], gap="small")
    with sel1:
        st.markdown('<div class="select-dropdown">', unsafe_allow_html=True)
        options = {risk["id"]: f"{risk['token_name']} &rarr; {risk['spender_name']}" for risk in report["risks"]}
        selected_id = st.selectbox("Flagged approval", options=list(options), format_func=lambda item: options[item], label_visibility="collapsed")
        st.markdown('</div>', unsafe_allow_html=True)
    with sel2:
        st.markdown('<div class="select-button">', unsafe_allow_html=True)
        gen_qr = st.button("\U0001F5F7 Generate revocation QR", use_container_width=True)
        st.markdown('</div>', unsafe_allow_html=True)
    st.markdown('</div></div>', unsafe_allow_html=True)

    st.markdown('</div>', unsafe_allow_html=True)

    if gen_qr:
        selected = next(item for item in report["risks"] if item["id"] == selected_id)
        qr_uri = build_revoke_uri(selected)
        st.session_state["qr_uri"] = qr_uri
        st.session_state["qr_selected"] = selected

    qr_uri = st.session_state.get("qr_uri")
    qr_selected = st.session_state.get("qr_selected")
    if qr_uri and qr_selected:
        image = qr_image(qr_uri)
        image_bytes = png_bytes(image)
        b64 = base64.b64encode(image_bytes).decode()
        # ---------- QR card ----------
        st.markdown(
            f"""
            <div class="card qr-card fade-in">
                <div class="qr-layout">
                    <div class="qr-box"><img src="data:image/png;base64,{b64}" alt="QR"></div>
                    <div class="qr-content">
                        <div class="qr-title">Unsigned revocation request</div>
                        <p class="qr-desc">Scan this QR code with your mobile or hardware wallet to create and sign the revocation transaction offline. Your private key never leaves your device.</p>
                        <div class="qr-summary"><b>{qr_selected['chain']}</b> &middot; <b>{qr_selected['token_name']}</b> &middot; <b>{qr_selected['spender_name']}</b> &middot; Set allowance to zero</div>
                        <div class="qr-uri">{qr_uri}</div>
                        <a class="copy-uri" href="#">\U0001F4CB Copy URI</a>
                    </div>
                </div>
            </div>
            """,
            unsafe_allow_html=True,
        )

# ---------- Footer ----------
st.markdown(
    """
    <div class="footer">
        <div class="footer-info"><span>\u2139</span>ColdRevoke is a security research tool. Always verify transaction details on your hardware wallet before signing.</div>
        <div class="footer-tagline">ZERO TRUST, ZERO FRICTION.</div>
    </div>
    """,
    unsafe_allow_html=True,
)
