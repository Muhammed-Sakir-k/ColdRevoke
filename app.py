import os
import io

import streamlit as st
from web3 import Web3
from qrcode import QRCode
from PIL import Image

# ---------------------------------------------------------------------------
# PAGE CONFIG
# ---------------------------------------------------------------------------
st.set_page_config(
    page_title="ColdRevoke | Air-Gapped Wallet Security",
    page_icon="\U0001F510",
    layout="wide",
    initial_sidebar_state="collapsed",
)

# ---------------------------------------------------------------------------
# CHAIN & RPC CONFIG (Multi-chain with dynamic failover)
# ---------------------------------------------------------------------------
CHAINS = {
    "ethereum": {
        "name": "Ethereum Mainnet",
        "chain_id": 1,
        "rpcs": [
            os.getenv("COLDREVOKE_RPC_ETH_1", "https://cloudflare-eth.com"),
            os.getenv("COLDREVOKE_RPC_ETH_2", "https://rpc.ankr.com/eth"),
            os.getenv("COLDREVOKE_RPC_ETH_3", "https://1rpc.io/eth"),
        ],
        "explorer": "https://etherscan.io",
    },
    "polygon": {
        "name": "Polygon",
        "chain_id": 137,
        "rpcs": [
            os.getenv("COLDREVOKE_RPC_POLY_1", "https://polygon-rpc.com"),
            os.getenv("COLDREVOKE_RPC_POLY_2", "https://rpc.ankr.com/polygon"),
        ],
        "explorer": "https://polygonscan.com",
    },
    "arbitrum": {
        "name": "Arbitrum One",
        "chain_id": 42161,
        "rpcs": [
            os.getenv("COLDREVOKE_RPC_ARB_1", "https://arb1.arbitrum.io/rpc"),
            os.getenv("COLDREVOKE_RPC_ARB_2", "https://rpc.ankr.com/arbitrum"),
        ],
        "explorer": "https://arbiscan.io",
    },
    "base": {
        "name": "Base",
        "chain_id": 8453,
        "rpcs": [
            os.getenv("COLDREVOKE_RPC_BASE_1", "https://mainnet.base.org"),
            os.getenv("COLDREVOKE_RPC_BASE_2", "https://rpc.ankr.com/base"),
        ],
        "explorer": "https://basescan.org",
    },
    "bnb": {
        "name": "BNB Chain",
        "chain_id": 56,
        "rpcs": [
            os.getenv("COLDREVOKE_RPC_BNB_1", "https://rpc.ankr.com/bsc"),
            os.getenv("COLDREVOKE_RPC_BNB_2", "https://bsc-dataseed.binance.org"),
        ],
        "explorer": "https://bscscan.com",
    },
    "avalanche": {
        "name": "Avalanche C-Chain",
        "chain_id": 43114,
        "rpcs": [
            os.getenv("COLDREVOKE_RPC_AVAX_1", "https://api.avax.network/ext/bc/C/rpc"),
            os.getenv("COLDREVOKE_RPC_AVAX_2", "https://rpc.ankr.com/avalanche"),
        ],
        "explorer": "https://snowtrace.io",
    },
}

# ---------------------------------------------------------------------------
# TOKEN & SPENDER REGISTRY
# ---------------------------------------------------------------------------
ERC20_ABI = [
    {
        "constant": True,
        "inputs": [
            {"name": "_owner", "type": "address"},
            {"name": "_spender", "type": "address"},
        ],
        "name": "allowance",
        "outputs": [{"name": "", "type": "uint256"}],
        "type": "function",
    },
    {
        "constant": True,
        "inputs": [{"name": "_owner", "type": "address"}],
        "name": "balanceOf",
        "outputs": [{"name": "balance", "type": "uint256"}],
        "type": "function",
    },
    {
        "constant": True,
        "inputs": [],
        "name": "decimals",
        "outputs": [{"name": "", "type": "uint8"}],
        "type": "function",
    },
    {
        "constant": True,
        "inputs": [],
        "name": "symbol",
        "outputs": [{"name": "", "type": "string"}],
        "type": "function",
    },
]

UNLIMITED = int("ffffffffffffffffffffffffffffffffffffffffffffffffffffffffffffffff", 16)

TOKENS_MAINNET = {
    "USDT": "0xdAC17F958D2ee523a2206206994597C13D831ec7",
    "USDC": "0xA0b86991c6218b36c1d19D4a2e9Eb0cE3606eB48",
    "DAI": "0x6B175474E89094C44Da98b954EedeAC495271d0F",
    "WETH": "0xC02aaA39b223FE8D0A0e5C4F27eAD9083C756Cc2",
}

SPENDERS_MAINNET = {
    "Uniswap V2 Router": "0x7a250d5630B4cF539739dF2C5dAcb4c659F2488D",
    "Uniswap V3 Router": "0xE592427A0AEce92De3Edee1F18E0157C05861564",
    "1inch Router": "0x1111111254fb6c44bAC0beD2854e76F90643097d",
    "OpenSea (Seaport)": "0x0000000000000068F116a894984e2DB1123eB395",
    "Permit2": "0x000000000022D6338604157A9C3FE2504fb76567",
}

# ---------------------------------------------------------------------------
# WEB3 CONNECTION HELPERS (with RPC failover)
# ---------------------------------------------------------------------------
@st.cache_resource(show_spinner=False)
def get_web3(chain_key: str) -> Web3:
    chain = CHAINS[chain_key]
    last_error = None
    for rpc in chain["rpcs"]:
        if not rpc:
            continue
        try:
            w3 = Web3(Web3.HTTPProvider(rpc, request_kwargs={"timeout": 10}))
            if w3.is_connected():
                return w3
        except Exception:  # noqa: BLE001
            last_error = "rpc_fail"
            continue
    raise RuntimeError(f"Unable to connect to {chain['name']}")


# ---------------------------------------------------------------------------
# QR CODE GENERATION (PIL image for web, EIP-681 URI)
# ---------------------------------------------------------------------------
def build_eip681_uri(token_address: str, spender_address: str, chain_id: int = 1) -> str:
    return (
        f"ethereum:{Web3.to_checksum_address(token_address)}@{chain_id}"
        f"/approve?address={Web3.to_checksum_address(spender_address)}&uint256=0"
    )


def generate_qr_image(data: str) -> Image.Image:
    import qrcode.constants
    qr = QRCode(
        version=None,
        error_correction=qrcode.constants.ERROR_CORRECT_H,
        box_size=10,
        border=4,
    )
    qr.add_data(data)
    qr.make(fit=True)
    img = qr.make_image(fill_color="black", back_color="white").convert("RGB")
    return img


def image_to_bytes(img: Image.Image) -> bytes:
    buf = io.BytesIO()
    img.save(buf, format="PNG")
    return buf.getvalue()


# ---------------------------------------------------------------------------
# SCANNING LOGIC
# ---------------------------------------------------------------------------
def scan_chain(wallet_address: str, chain_key: str):
    chain = CHAINS[chain_key]
    w3 = get_web3(chain_key)
    checksum = Web3.to_checksum_address(wallet_address)

    tokens = TOKENS_MAINNET
    spenders = SPENDERS_MAINNET

    rows = []
    risks = []
    row_id = 0

    for token_name, token_addr in tokens.items():
        try:
            contract = w3.eth.contract(
                address=Web3.to_checksum_address(token_addr), abi=ERC20_ABI
            )
            for spender_name, spender_addr in spenders.items():
                allowance = contract.functions.allowance(checksum, Web3.to_checksum_address(spender_addr)).call()
                row_id += 1
                if allowance == 0:
                    risk = "SAFE"
                    display = "0"
                elif allowance >= UNLIMITED:
                    risk = "UNLIMITED"
                    display = "\u221e"
                    risks.append(
                        {
                            "id": row_id,
                            "token_name": token_name,
                            "token_addr": token_addr,
                            "spender_name": spender_name,
                            "spender_addr": spender_addr,
                            "chain": chain_key,
                            "chain_id": chain["chain_id"],
                        }
                    )
                else:
                    risk = "LIMITED"
                    display = str(allowance)
                rows.append(
                    {
                        "id": row_id,
                        "token": token_name,
                        "spender": spender_name,
                        "allowance": display,
                        "risk": risk,
                    }
                )
        except Exception:  # noqa: BLE001
            continue

    gas_gwei = None
    eth_balance = None
    try:
        gas_gwei = float(Web3.from_wei(w3.eth.gas_price, "gwei"))
    except Exception:
        pass
    try:
        eth_balance = float(Web3.from_wei(w3.eth.get_balance(checksum), "ether"))
    except Exception:
        pass

    return {
        "chain": chain["name"],
        "chain_key": chain_key,
        "chain_id": chain["chain_id"],
        "explorer": chain["explorer"],
        "rows": rows,
        "risks": risks,
        "gas_gwei": gas_gwei,
        "eth_balance": eth_balance,
    }


def compute_risk_score(report):
    base = 100
    unlimited = len(report["risks"])
    score = max(0, base - (unlimited * 15))
    return score


# ---------------------------------------------------------------------------
# CSS / THEME — Casely inspired minimalist professional design
# ---------------------------------------------------------------------------
def inject_css():
    st.markdown(
        """
    <style>
    @import url('https://fonts.googleapis.com/css2?family=Inter:wght@300;400;500;600;700&family=JetBrains+Mono:wght@400;500&display=swap');

    :root {
        --bg: #ffffff;
        --bg-soft: #f8fafc;
        --card: #ffffff;
        --border: #e2e8f0;
        --text: #0f172a;
        --text-soft: #64748b;
        --muted: #94a3b8;
        --primary: #0ea5e9;
        --primary-hover: #0284c7;
        --accent: #10b981;
        --danger: #ef4444;
        --warning: #f59e0b;
        --radius: 12px;
    }

    html, body, [data-testid="stAppViewContainer"] {
        background: var(--bg) !important;
        color: var(--text) !important;
        font-family: 'Inter', sans-serif !important;
    }

    [data-testid="stHeader"] { background: transparent !important; }
    [data-testid="stToolbar"] { display: none !important; }
    [data-testid="stDecoration"] { display: none !important; }
    [data-testid="stStatusWidget"] { display: none !important; }

    .block-container {
        padding-top: 2rem !important;
        padding-bottom: 3rem !important;
        max-width: 1080px !important;
    }

    /* Animations */
    @keyframes fadeIn {
        from { opacity: 0; transform: translateY(16px); }
        to { opacity: 1; transform: translateY(0); }
    }
    .fade-in { animation: fadeIn 0.7s ease-out both; }

    /* ---------- Header / Nav ---------- */
    .nav {
        display: flex;
        align-items: center;
        justify-content: space-between;
        padding: 1.5rem 0;
        margin-bottom: 3rem;
        border-bottom: 1px solid var(--border);
    }
    .nav-logo {
        font-family: 'JetBrains Mono', monospace;
        font-weight: 700;
        font-size: 1.25rem;
        color: var(--text);
        text-decoration: none;
        letter-spacing: -0.05em;
    }
    .nav-logo span { color: var(--primary); }
    .nav-links { display: none; } /* minimalist: no nav links on landing */

    /* ---------- Hero ---------- */
    .hero {
        text-align: center;
        padding: 4rem 1rem 3rem 1rem;
        max-width: 720px;
        margin: 0 auto;
    }
    .hero .badge {
        display: inline-flex;
        align-items: center;
        gap: 0.5rem;
        background: rgba(14, 165, 233, 0.08);
        border: 1px solid rgba(14, 165, 233, 0.2);
        color: var(--primary);
        padding: 0.5rem 1rem;
        border-radius: 20px;
        font-size: 0.8rem;
        font-weight: 600;
        letter-spacing: 0.05em;
        text-transform: uppercase;
        margin-bottom: 1.5rem;
    }
    .hero h1 {
        font-size: 3.5rem;
        font-weight: 700;
        line-height: 1.1;
        margin: 0 0 1.25rem 0;
        letter-spacing: -0.03em;
        color: var(--text);
    }
    .hero h1 em { font-style: normal; color: var(--primary); }
    .hero p.lead {
        font-size: 1.2rem;
        color: var(--text-soft);
        line-height: 1.7;
        margin: 0 auto 2.5rem auto;
    }

    /* ---------- Search Bar ---------- */
    .search-section {
        max-width: 720px;
        margin: 0 auto 4rem auto;
    }
    .search-card {
        background: var(--card);
        border: 1px solid var(--border);
        border-radius: var(--radius);
        padding: 2rem;
        box-shadow: 0 1px 3px 0 rgb(0 0 0 / 0.05), 0 1px 2px -1px rgb(0 0 0 / 0.05);
    }
    .search-label {
        font-size: 0.8rem;
        text-transform: uppercase;
        letter-spacing: 0.1em;
        color: var(--muted);
        margin-bottom: 0.75rem;
        display: block;
        font-weight: 600;
    }

    /* ---------- Sections ---------- */
    .section { padding: 3rem 1rem; }
    .section-title {
        font-size: 1.5rem;
        font-weight: 700;
        margin-bottom: 0.75rem;
        color: var(--text);
        letter-spacing: -0.02em;
    }
    .section-sub {
        color: var(--text-soft);
        margin-bottom: 2.5rem;
        font-size: 1.05rem;
        line-height: 1.6;
    }

    /* ---------- Cards ---------- */
    .card-grid { display: grid; gap: 1.25rem; }
    .grid-2 { grid-template-columns: repeat(auto-fit, minmax(280px, 1fr)); }
    .grid-3 { grid-template-columns: repeat(auto-fit, minmax(240px, 1fr)); }
    .card {
        background: var(--card);
        border: 1px solid var(--border);
        border-radius: var(--radius);
        padding: 1.75rem;
        transition: border-color 0.2s, box-shadow 0.2s;
        display: flex;
        flex-direction: column;
    }
    .card:hover { border-color: var(--primary); box-shadow: 0 10px 25px -5px rgb(14 165 233 / 0.08); }
    .card-icon { font-size: 1.5rem; margin-bottom: 1rem; }
    .card h3 { font-size: 1.1rem; font-weight: 600; margin: 0 0 0.75rem 0; color: var(--text); }
    .card p { color: var(--text-soft); font-size: 0.95rem; line-height: 1.6; margin: 0; }

    /* ---------- Steps ---------- */
    .steps { display: grid; gap: 1rem; }
    .step {
        display: flex;
        gap: 1rem;
        align-items: flex-start;
        background: var(--bg-soft);
        border: 1px solid var(--border);
        border-radius: var(--radius);
        padding: 1.5rem;
    }
    .step-num {
        flex-shrink: 0;
        width: 2.5rem;
        height: 2.5rem;
        border-radius: 50%;
        background: var(--primary);
        color: #fff;
        font-weight: 700;
        font-size: 1rem;
        display: flex;
        align-items: center;
        justify-content: center;
    }
    .step-content h4 { margin: 0 0 0.4rem 0; font-size: 1rem; font-weight: 600; color: var(--text); }
    .step-content p { margin: 0; color: var(--text-soft); font-size: 0.95rem; line-height: 1.5; }

    /* ---------- Result Dashboard ---------- */
    .result-header {
        display: flex;
        align-items: center;
        justify-content: space-between;
        background: var(--card);
        border: 1px solid var(--border);
        border-radius: var(--radius);
        padding: 1.5rem 2rem;
        margin-bottom: 1.5rem;
        box-shadow: 0 1px 3px 0 rgb(0 0 0 / 0.05);
    }
    .metric { text-align: center; }
    .metric .val { font-size: 2rem; font-weight: 700; font-family: 'JetBrains Mono', monospace; color: var(--text); }
    .metric .lab { font-size: 0.8rem; color: var(--text-soft); text-transform: uppercase; letter-spacing: 0.1em; margin-top: 0.25rem; }

    .risk-badge {
        display: inline-flex;
        align-items: center;
        gap: 0.4rem;
        padding: 0.4rem 1rem;
        border-radius: 20px;
        font-size: 0.85rem;
        font-weight: 600;
    }
    .risk-safe { background: rgba(16, 185, 129, 0.1); color: var(--accent); border: 1px solid rgba(16, 185, 129, 0.2); }
    .risk-danger { background: rgba(239, 68, 68, 0.1); color: var(--danger); border: 1px solid rgba(239, 68, 68, 0.2); }

    table.allowance { width: 100%; border-collapse: collapse; margin-top: 1rem; font-size: 0.95rem; }
    table.allowance th {
        text-align: left;
        color: var(--muted);
        font-size: 0.75rem;
        text-transform: uppercase;
        letter-spacing: 0.08em;
        font-weight: 600;
        padding: 1rem;
        border-bottom: 1px solid var(--border);
    }
    table.allowance td { padding: 1rem; border-bottom: 1px solid var(--border); color: var(--text); }
    table.allowance tr:last-child td { border-bottom: none; }
    table.allowance tr:hover td { background: var(--bg-soft); }

    .risk-cell { font-weight: 600; font-size: 0.85rem; padding: 0.35rem 0.75rem; border-radius: 6px; display: inline-block; }
    .risk-safe-cell { background: rgba(16, 185, 129, 0.1); color: var(--accent); }
    .risk-danger-cell { background: rgba(239, 68, 68, 0.1); color: var(--danger); }
    .risk-limited-cell { background: rgba(245, 158, 11, 0.1); color: var(--warning); }

    /* QR Section */
    .qr-wrap {
        background: #fff;
        border: 1px solid var(--border);
        border-radius: var(--radius);
        padding: 1.75rem;
        text-align: center;
        box-shadow: 0 1px 3px 0 rgb(0 0 0 / 0.05);
    }
    .qr-caption { color: var(--text-soft); font-size: 0.85rem; margin-top: 0.75rem; }

    /* Disclaimer */
    .disclaimer {
        margin-top: 3rem;
        padding: 1.5rem;
        border-radius: var(--radius);
        background: rgba(239, 68, 68, 0.05);
        border: 1px solid rgba(239, 68, 68, 0.1);
        color: var(--text-soft);
        font-size: 0.85rem;
        line-height: 1.6;
    }

    /* Widget overrides — clean minimalist inputs */
    div[data-testid="stTextInput"] > div > div > input {
        background: #ffffff !important;
        border: 1px solid var(--border) !important;
        color: var(--text) !important;
        border-radius: 8px !important;
        padding: 0.875rem 1rem !important;
        font-size: 0.95rem !important;
        font-family: 'JetBrains Mono', monospace !important;
        box-shadow: 0 1px 2px 0 rgb(0 0 0 / 0.05) !important;
    }
    div[data-testid="stTextInput"] > div > div > input:focus {
        border-color: var(--primary) !important;
        box-shadow: 0 0 0 3px rgba(14, 165, 233, 0.1) !important;
        outline: none !important;
    }
    .stButton > button {
        background: var(--primary) !important;
        color: #ffffff !important;
        border: none !important;
        border-radius: 8px !important;
        font-weight: 600 !important;
        padding: 0.875rem 1.75rem !important;
        font-size: 0.95rem !important;
        width: 100% !important;
        transition: background 0.2s, transform 0.1s !important;
        box-shadow: 0 4px 6px -1px rgba(14, 165, 233, 0.25) !important;
    }
    .stButton > button:hover { background: var(--primary-hover) !important; transform: translateY(-1px); }
    .stSelectbox > div > div {
        background: #ffffff !important;
        border: 1px solid var(--border) !important;
        color: var(--text) !important;
        border-radius: 8px !important;
        box-shadow: 0 1px 2px 0 rgb(0 0 0 / 0.05) !important;
    }
    .stDataFrame { border: 1px solid var(--border) !important; border-radius: var(--radius) !important; overflow: hidden !important; }

    .stAlert { border-radius: 8px !important; border: 1px solid var(--border) !important; }
    </style>
    """,
        unsafe_allow_html=True,
    )


inject_css()

# ---------------------------------------------------------------------------
# STATE
# ---------------------------------------------------------------------------
if "scan_result" not in st.session_state:
    st.session_state["scan_result"] = None
if "selected_risk" not in st.session_state:
    st.session_state["selected_risk"] = None

# ---------------------------------------------------------------------------
# HEADER / NAV
# ---------------------------------------------------------------------------
st.markdown(
    """
    <div class="nav fade-in">
        <a class="nav-logo" href="#">Cold<span>Revoke</span></a>
        <div class="nav-links"></div>
    </div>
    """,
    unsafe_allow_html=True,
)

# ---------------------------------------------------------------------------
# HERO
# ---------------------------------------------------------------------------
st.markdown('<div class="hero fade-in">', unsafe_allow_html=True)
st.markdown(
    '<span class="badge">Air-Gapped \u00b7 Zero Trust \u00b7 Non-Custodial</span>',
    unsafe_allow_html=True,
)
st.markdown('<h1>ColdRevoke</h1>', unsafe_allow_html=True)
st.markdown(
    '<p class="lead">Audit and revoke dangerous smart contract approvals without ever connecting your wallet to a website.</p>',
    unsafe_allow_html=True,
)
st.markdown('</div>', unsafe_allow_html=True)

# ---------------------------------------------------------------------------
# SEARCH BAR — native columns for perfect alignment
# ---------------------------------------------------------------------------
st.markdown('<div class="search-section fade-in">', unsafe_allow_html=True)
st.markdown('<div class="search-card">', unsafe_allow_html=True)
st.markdown('<span class="search-label">Wallet Address</span>', unsafe_allow_html=True)

col1, col2, col3 = st.columns([3.4, 2.0, 1.6], gap="medium")
with col1:
    wallet_address = st.text_input(
        "Address",
        placeholder="0x71C...7642",
        label_visibility="collapsed",
        key="addr_input",
    )
with col2:
    chain_choice = st.selectbox(
        "Chain",
        options=list(CHAINS.keys()),
        format_func=lambda k: CHAINS[k]["name"],
        index=0,
        key="chain_select",
    )
with col3:
    st.markdown("<div style='height: 2.6rem;'></div>", unsafe_allow_html=True)
    scan_btn = st.button("\U0001F50D Scan Wallet", use_container_width=True)

st.markdown('</div>', unsafe_allow_html=True)
st.markdown('</div>', unsafe_allow_html=True)

# ---------------------------------------------------------------------------
# PROBLEM / SOLUTION
# ---------------------------------------------------------------------------
st.markdown('<div class="section">', unsafe_allow_html=True)
st.markdown('<h2 class="section-title">The Problem</h2>', unsafe_allow_html=True)
st.markdown(
    '<p class="section-sub">When you interact with DeFi protocols or NFT marketplaces, you grant permission to spend your tokens. Most platforms request <strong>Unlimited Allowance</strong>. If that platform is hacked, attackers can drain your wallet \u2014 even if you no longer use the service.</p>',
    unsafe_allow_html=True,
)

st.markdown('<div class="card-grid grid-2">', unsafe_allow_html=True)
st.markdown(
    """
    <div class="card">
        <span class="card-icon">\u26A0</span>
        <h3>The "Unlimited Allowance" Trap</h3>
        <p>Protocols like Uniswap and Aave ask for <code>uint256.max</code> approvals. Years later, a hack can drain your wallet even after you stopped using the site.</p>
    </div>
    <div class="card">
        <span class="card-icon">\U0001F512</span>
        <h3>The Wallet Connect Risk</h3>
        <p>Existing revocation tools require connecting your wallet to a website. A compromised site or malicious browser extension can trick you into signing a fraudulent transaction.</p>
    </div>
    """,
    unsafe_allow_html=True,
)
st.markdown('</div>', unsafe_allow_html=True)

st.markdown('<h2 class="section-title">The ColdRevoke Solution</h2>', unsafe_allow_html=True)
st.markdown(
    '<p class="section-sub">ColdRevoke is a strictly read-only, non-custodial security tool. We scan the public blockchain for dangerous approvals and generate an EIP-681 compliant QR code. No wallet connection. No signatures requested. Your private keys stay entirely offline.</p>',
    unsafe_allow_html=True,
)
st.markdown('</div>', unsafe_allow_html=True)

# ---------------------------------------------------------------------------
# WHY USE / FEATURES
# ---------------------------------------------------------------------------
st.markdown('<div class="section">', unsafe_allow_html=True)
st.markdown('<h2 class="section-title">Why Use ColdRevoke?</h2>', unsafe_allow_html=True)
st.markdown('<div class="card-grid grid-3">', unsafe_allow_html=True)
st.markdown(
    """
    <div class="card">
        <span class="card-icon">\U0001F510</span>
        <h3>True Air-Gap</h3>
        <p>We do not use WalletConnect. We do not ask for signatures. Your private keys and seed phrases remain entirely offline.</p>
    </div>
    <div class="card">
        <span class="card-icon">\u26A1</span>
        <h3>Zero Trust</h3>
        <p>The application only reads public blockchain data. It is architecturally incapable of broadcasting transactions or accessing funds.</p>
    </div>
    <div class="card">
        <span class="card-icon">\u2709</span>
        <h3>No API Keys</h3>
        <p>Built on public RPC nodes. No account creation, no tracking, no hidden costs.</p>
    </div>
    <div class="card">
        <span class="card-icon">\U0001F310</span>
        <h3>Multi-Chain</h3>
        <p>Audit your exposure across Ethereum, Polygon, Arbitrum, Base, BNB Chain, and Avalanche from one interface.</p>
    </div>
    <div class="card">
        <span class="card-icon">\U0001F4F2</span>
        <h3>EIP-681 QR</h3>
        <p>Generate standardized revocation URIs encoded as QR codes for mobile and hardware wallet scanning.</p>
    </div>
    <div class="card">
        <span class="card-icon">\U0001F50E</span>
        <h3>Stateless</h3>
        <p>No cookies, localStorage, or tracking pixels. Every scan is ephemeral and wiped on refresh.</p>
    </div>
    """,
    unsafe_allow_html=True,
)
st.markdown('</div>', unsafe_allow_html=True)
st.markdown('</div>', unsafe_allow_html=True)

# ---------------------------------------------------------------------------
# HOW IT WORKS
# ---------------------------------------------------------------------------
st.markdown('<div class="section">', unsafe_allow_html=True)
st.markdown('<h2 class="section-title">How It Works</h2>', unsafe_allow_html=True)
st.markdown('<div class="steps">', unsafe_allow_html=True)
steps = [
    ("1", "Enter Address", "Paste your public wallet address into the search bar."),
    ("2", "Audit", "ColdRevoke checks your allowances against major DeFi routers and NFT marketplaces."),
    ("3", "Identify", "The dashboard highlights Unlimited or high-risk approvals."),
    ("4", "Revoke", "Select a risk to generate a secure EIP-681 QR code."),
    ("5", "Sign", "Scan the code with your hardware or mobile wallet to set the allowance to zero."),
]
for num, title, desc in steps:
    st.markdown(
        f"""
        <div class="step">
            <div class="step-num">{num}</div>
            <div class="step-content">
                <h4>{title}</h4>
                <p>{desc}</p>
            </div>
        </div>
        """,
        unsafe_allow_html=True,
    )
st.markdown('</div>', unsafe_allow_html=True)
st.markdown('</div>', unsafe_allow_html=True)

# ---------------------------------------------------------------------------
# SCAN FLOW / RESULTS
# ---------------------------------------------------------------------------
if scan_btn:
    if not wallet_address or not Web3.is_address(wallet_address):
        st.error("Please enter a valid Ethereum address.")
    else:
        with st.spinner(f"Scanning {CHAINS[chain_choice]['name']}..."):
            try:
                st.session_state["scan_result"] = scan_chain(wallet_address, chain_choice)
                st.session_state["selected_risk"] = None
            except Exception as exc:  # noqa: BLE001
                st.error(f"Scan failed: {exc}")

result = st.session_state["scan_result"]

if result:
    st.markdown('<div class="section">', unsafe_allow_html=True)
    score = compute_risk_score(result)
    score_label = "Secure" if score >= 75 else ("Caution" if score >= 40 else "At Risk")

    st.markdown(
        f"""
        <div class="result-header">
            <div>
                <div class="metric"><div class="val">{score}/100</div><div class="lab">Wallet Risk Score &bull; {score_label}</div></div>
            </div>
            <div style="text-align:right;">
                <div class="risk-badge {'risk-safe' if not result['risks'] else 'risk-danger'}">
                    {'\u2705 No Risks' if not result['risks'] else f'{len(result["risks"])} Unlimited Allowance(s)'}
                </div>
            </div>
        </div>
        """,
        unsafe_allow_html=True,
    )

    # Context row — 3 aligned cards via Streamlit columns
    c1, c2, c3 = st.columns(3)
    with c1:
        st.markdown(
            f"""
            <div class="card" style="text-align:center;">
                <div class="metric"><div class="val">{result['eth_balance']:.4f}</div><div class="lab">Native Balance</div></div>
            </div>
            """,
            unsafe_allow_html=True,
        )
    with c2:
        st.markdown(
            f"""
            <div class="card" style="text-align:center;">
                <div class="metric"><div class="val">{result['gas_gwei']:.2f}</div><div class="lab">Gas Price (gwei)</div></div>
            </div>
            """,
            unsafe_allow_html=True,
        )
    with c3:
        gas_status = (
            ("\U0001F7E2 Good time to transact", "var(--accent)")
            if result["gas_gwei"] is not None and result["gas_gwei"] < 20
            else (("\U0001F7E0 Medium", "var(--warning)") if result["gas_gwei"] is not None and result["gas_gwei"] < 50
                  else ("\U0001F534 High (Wait)", "var(--danger)")) if result["gas_gwei"] is not None
            else ("n/a", "var(--muted)")
        )
        st.markdown(
            f"""
            <div class="card" style="text-align:center;">
                <div style="font-size:1.15rem;color:{gas_status[1]};">{gas_status[0]}</div>
                <div class="lab" style="margin-top:0.25rem;">Network Status</div>
            </div>
            """,
            unsafe_allow_html=True,
        )

    st.markdown('<br>', unsafe_allow_html=True)

    # Allowance table
    st.markdown(
        f'<h3 style="color:var(--text);font-weight:700;margin-bottom:1rem;">Allowance Report \u2014 {result["chain"]}</h3>',
        unsafe_allow_html=True,
    )
    if not result["rows"]:
        st.info("No allowance data retrieved.")
    else:
        import pandas as pd
        df = pd.DataFrame(result["rows"])
        st.dataframe(
            df[["id", "token", "spender", "allowance", "risk"]],
            use_container_width=True,
            hide_index=True,
            column_config={
                "id": "#",
                "token": "Token",
                "spender": "Spender",
                "allowance": "Allowance",
                "risk": "Risk",
            },
        )

    st.markdown('<br>', unsafe_allow_html=True)

    # Revocation queue + QR
    if result["risks"]:
        st.markdown(
            '<h3 style="color:var(--text);font-weight:700;margin-bottom:1rem;">\U0001F6A8 Revocation Queue</h3>',
            unsafe_allow_html=True,
        )
        st.markdown(
            '<p style="color:var(--text-soft);margin-bottom:1.25rem;">Select an unlimited allowance to generate an air-gapped EIP-681 QR code. Scan it with your mobile or hardware wallet to sign offline.</p>',
            unsafe_allow_html=True,
        )

        risk_options = {r["id"]: f"[{r['id']}] {r['token_name']} \u2192 {r['spender_name']}" for r in result["risks"]}
        selected_id = st.selectbox(
            "Choose an approval to revoke",
            options=list(risk_options.keys()),
            format_func=lambda i: risk_options[i],
            key="risk_select",
        )

        selected_risk = next((r for r in result["risks"] if r["id"] == selected_id), None)
        if selected_risk:
            st.session_state["selected_risk"] = selected_risk
            eip681 = build_eip681_uri(
                selected_risk["token_addr"],
                selected_risk["spender_addr"],
                selected_risk["chain_id"],
            )

            qr_img = generate_qr_image(eip681)
            qr_bytes = image_to_bytes(qr_img)

            qc1, qc2 = st.columns([1, 1], gap="large")
            with qc1:
                st.markdown('<div class="qr-wrap">', unsafe_allow_html=True)
                st.image(qr_bytes, caption="EIP-681 Revocation QR", use_container_width=True)
                st.markdown('<div class="qr-caption">Scan with your mobile/hardware wallet to revoke offline</div>', unsafe_allow_html=True)
                st.markdown('</div>', unsafe_allow_html=True)
                st.download_button(
                    label="Download QR Code (PNG)",
                    data=qr_bytes,
                    file_name=f"coldrevoke_revoke_{selected_risk['token_name']}_{selected_risk['spender_name']}.png",
                    mime="image/png",
                    use_container_width=True,
                )
            with qc2:
                st.code(eip681, language="text")
                st.markdown(
                    '<div class="card" style="margin-top:1rem;">'
                    '<div style="color:var(--text-soft);font-size:0.8rem;margin-bottom:0.5rem;">How to sign</div>'
                    '<ol style="color:var(--text);font-size:0.9rem;line-height:1.7; margin:0; padding-left:1.2rem;">'
                    '<li>Open your hardware/mobile wallet app</li>'
                    '<li>Use the QR scanner to read the code above</li>'
                    '<li>Verify the spender and token on your device screen</li>'
                    '<li>Confirm the <code>approve(0)</code> transaction</li>'
                    '<li>Broadcast from your device \u2014 ColdRevoke never sees it</li>'
                    '</ol>'
                    '</div>',
                    unsafe_allow_html=True,
                )
                st.warning(
                    "The private key never touches this page. Sign and broadcast directly from your signing device."
                )
    else:
        st.success("\u2705 No unlimited allowances found. Wallet is clean on this chain.")

    st.markdown('</div>', unsafe_allow_html=True)

# ---------------------------------------------------------------------------
# DISCLAIMER
# ---------------------------------------------------------------------------
st.markdown(
    """
    <div class="disclaimer">
        <strong>Security Disclaimer.</strong> ColdRevoke is a security research and awareness tool.
        Always verify the transaction details, contract addresses, and gas fees on your physical hardware wallet
        screen before signing. The authors are not responsible for lost funds.
    </div>
    """,
    unsafe_allow_html=True,
)
