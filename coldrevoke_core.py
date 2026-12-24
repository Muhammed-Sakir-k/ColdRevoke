"""Read-only approval scanning primitives used by the CLI and Streamlit app.

This module intentionally contains no signing, private-key, or transaction
broadcasting code.  It only performs JSON-RPC reads and builds transaction
requests that a separate wallet may choose to sign.
"""

from __future__ import annotations

import os
from typing import Any

from web3 import Web3

UINT256_MAX = 2**256 - 1
UNLIMITED = UINT256_MAX  # Backwards-compatible public name.

ERC20_ABI = [
    {"constant": True, "inputs": [{"name": "owner", "type": "address"}, {"name": "spender", "type": "address"}], "name": "allowance", "outputs": [{"name": "", "type": "uint256"}], "type": "function"},
]
ERC721_ABI = [
    {"constant": True, "inputs": [{"name": "owner", "type": "address"}, {"name": "operator", "type": "address"}], "name": "isApprovedForAll", "outputs": [{"name": "", "type": "bool"}], "type": "function"},
]

CHAINS: dict[str, dict[str, Any]] = {
    "ethereum": {"name": "Ethereum Mainnet", "chain_id": 1, "native_symbol": "ETH", "env": "ETH", "rpcs": ["https://cloudflare-eth.com", "https://ethereum.publicnode.com", "https://1rpc.io/eth"], "explorer": "https://etherscan.io"},
    "polygon": {"name": "Polygon", "chain_id": 137, "native_symbol": "POL", "env": "POLY", "rpcs": ["https://polygon-rpc.com", "https://polygon-bor.publicnode.com"], "explorer": "https://polygonscan.com"},
    "arbitrum": {"name": "Arbitrum One", "chain_id": 42161, "native_symbol": "ETH", "env": "ARB", "rpcs": ["https://arb1.arbitrum.io/rpc", "https://arbitrum-one.publicnode.com"], "explorer": "https://arbiscan.io"},
    "base": {"name": "Base", "chain_id": 8453, "native_symbol": "ETH", "env": "BASE", "rpcs": ["https://mainnet.base.org", "https://base.publicnode.com"], "explorer": "https://basescan.org"},
    "bnb": {"name": "BNB Chain", "chain_id": 56, "native_symbol": "BNB", "env": "BNB", "rpcs": ["https://bsc-dataseed.binance.org", "https://bsc.publicnode.com"], "explorer": "https://bscscan.com"},
    "avalanche": {"name": "Avalanche C-Chain", "chain_id": 43114, "native_symbol": "AVAX", "env": "AVAX", "rpcs": ["https://api.avax.network/ext/bc/C/rpc", "https://avalanche-c-chain.publicnode.com"], "explorer": "https://snowtrace.io"},
}

# This is an intentionally conservative registry, not a chain-wide indexer.
# A full inventory requires indexing Approval events, which public eth_call alone
# cannot discover.  Users can audit additional contracts by extending this map.
ASSETS: dict[str, dict[str, dict[str, str]]] = {
    "ethereum": {"USDT": {"address": "0xdAC17F958D2ee523a2206206994597C13D831ec7"}, "USDC": {"address": "0xA0b86991c6218b36c1d19D4a2e9Eb0cE3606eB48"}, "DAI": {"address": "0x6B175474E89094C44Da98b954EedeAC495271d0F"}, "WETH": {"address": "0xC02aaA39b223FE8D0A0e5C4F27eAD9083C756Cc2"}},
    "polygon": {"USDC": {"address": "0x3c499c542cEF5E3811e1192ce70d8cc03d5c3359"}, "USDT0": {"address": "0xc2132d05d31c914a87c6611c10748aeb04b58e8f"}, "DAI": {"address": "0x8f3Cf7ad23Cd3CaDbD9735AFf958023239c6A063"}, "WMATIC": {"address": "0x0d500b1d8e8ef31e21c99d1db9a6444d3adf1270"}},
    "arbitrum": {"USDC": {"address": "0xaf88d065e77c8cC2239327C5EDb3A432268e5831"}, "USDT": {"address": "0xfd086bC7CD5C481DCC9C85eFfA478A1C0b69FCbb"}, "WETH": {"address": "0x82aF49447D8a07e3bd95BD0d56f35241523fBab1"}},
    "base": {"USDC": {"address": "0x833589fCD6EDB6E08f4c7C32D4f71b54bdA02913"}, "WETH": {"address": "0x4200000000000000000000000000000000000006"}},
    "bnb": {"USDT": {"address": "0x55d398326f99059fF775485246999027B3197955"}, "USDC": {"address": "0x8AC76a51cc950d9822D68b83fE1Ad97B32Cd580d"}, "WBNB": {"address": "0xbb4CdB9CBd36B01bD1cBaEBF2De08d9173bc095c"}},
    "avalanche": {"USDC": {"address": "0xB97EF9Ef8734C71904D8002F8b6Bc66Dd9c48a6E"}, "USDT": {"address": "0x9702230A8Ea53601f5cd2dc00fDBC13d4dF4A8c7"}, "WAVAX": {"address": "0xB31f66AA3C1e785363F0875A1B74E27b85FD66c7"}},
}
SPENDERS = {
    "ethereum": {"Uniswap V2 Router": "0x7a250d5630B4cF539739dF2C5dAcb4c659F2488D", "Uniswap V3 Router": "0xE592427A0AEce92De3Edee1F18E0157C05861564", "1inch Router": "0x1111111254fb6c44bAC0beD2854e76F90643097d", "OpenSea Seaport": "0x0000000000000068F116a894984e2DB1123eB395", "Permit2": "0x000000000022D473030F116dDEE9F6B43aC78BA3"},
    "polygon": {"Uniswap V3 Router": "0xE592427A0AEce92De3Edee1F18E0157C05861564", "1inch Router": "0x1111111254fb6c44bAC0beD2854e76F90643097d", "Permit2": "0x000000000022D473030F116dDEE9F6B43aC78BA3"},
    "arbitrum": {"Uniswap V3 Router": "0xE592427A0AEce92De3Edee1F18E0157C05861564", "1inch Router": "0x1111111254fb6c44bAC0beD2854e76F90643097d", "Permit2": "0x000000000022D473030F116dDEE9F6B43aC78BA3"},
    "base": {"Uniswap V3 Router": "0xE592427A0AEce92De3Edee1F18E0157C05861564", "Permit2": "0x000000000022D473030F116dDEE9F6B43aC78BA3"},
    "bnb": {"PancakeSwap V2 Router": "0x10ED43C718714eb63d5aA57B78B54704E256024E"},
    "avalanche": {"Trader Joe Router": "0x60aE616a2155Ee3d9A68541Ba4544862310933d4"},
}
# The NFT map is deliberately empty until collection addresses are verified and
# curated.  The scanner supports ERC-721 operators without claiming false
# coverage for a wallet's entire NFT history.
NFT_COLLECTIONS: dict[str, dict[str, str]] = {
    "ethereum": {
        "Bored Ape Yacht Club": "0xbc4ca0eda7647a8ab7c2061c2e118a18a936f13d",
        "Pudgy Penguins": "0xbd3531da5cf5857e7cfaa92426877b022e612cf8",
    },
    **{key: {} for key in CHAINS if key != "ethereum"},
}


def rpc_candidates(chain_key: str, custom_rpc: str | None = None) -> list[str]:
    """Return a de-duplicated RPC sequence, preferring a supplied endpoint."""
    chain = CHAINS[chain_key]
    configured = [os.getenv(f"COLDREVOKE_RPC_{chain['env']}_{number}") for number in range(1, 4)]
    return list(dict.fromkeys(url for url in [custom_rpc, *configured, *chain["rpcs"]] if url))


def get_web3(chain_key: str, custom_rpc: str | None = None) -> Web3:
    if chain_key not in CHAINS:
        raise ValueError(f"Unsupported chain: {chain_key}")
    for rpc in rpc_candidates(chain_key, custom_rpc):
        try:
            client = Web3(Web3.HTTPProvider(rpc, request_kwargs={"timeout": 12}))
            if client.is_connected():
                return client
        except Exception:  # The next read-only endpoint is safe to try.
            continue
    raise RuntimeError(f"Unable to connect to {CHAINS[chain_key]['name']} through any configured RPC")


def build_eip681_uri(token_address: str, spender_address: str, chain_id: int = 1) -> str:
    return f"ethereum:{Web3.to_checksum_address(token_address)}@{chain_id}/approve?address={Web3.to_checksum_address(spender_address)}&uint256=0"


def build_revoke_uri(approval: dict[str, Any]) -> str:
    """Build an unsigned EIP-681 request for an ERC-20 or ERC-721 approval."""
    if approval.get("approval_type") == "erc721_operator":
        return f"ethereum:{Web3.to_checksum_address(approval['token_addr'])}@{approval['chain_id']}/setApprovalForAll?address={Web3.to_checksum_address(approval['spender_addr'])}&bool=false"
    return build_eip681_uri(approval["token_addr"], approval["spender_addr"], approval["chain_id"])


def _risk_row(row_id: int, token_name: str, token_addr: str, spender_name: str, spender_addr: str, chain_key: str, allowance: int) -> dict[str, Any]:
    unlimited = allowance == UINT256_MAX
    return {"id": row_id, "token": token_name, "token_name": token_name, "token_addr": token_addr, "spender": spender_name, "spender_name": spender_name, "spender_addr": spender_addr, "chain": chain_key, "chain_id": CHAINS[chain_key]["chain_id"], "approval_type": "erc20", "allowance": "∞" if unlimited else str(allowance), "risk": "UNLIMITED" if unlimited else ("LIMITED" if allowance else "SAFE")}


def scan_chain(wallet_address: str, chain_key: str, custom_rpc: str | None = None) -> dict[str, Any]:
    """Scan the curated token/operator registry with read-only eth_call requests."""
    if chain_key not in CHAINS:
        raise ValueError(f"Unsupported chain: {chain_key}")
    if not Web3.is_address(wallet_address):
        raise ValueError("Invalid wallet address")
    chain, w3 = CHAINS[chain_key], get_web3(chain_key, custom_rpc)
    owner = Web3.to_checksum_address(wallet_address)
    rows: list[dict[str, Any]] = []
    risks: list[dict[str, Any]] = []
    errors: list[str] = []
    row_id = 0
    for token_name, token in ASSETS[chain_key].items():
        try:
            contract = w3.eth.contract(address=Web3.to_checksum_address(token["address"]), abi=ERC20_ABI)
            for spender_name, spender in SPENDERS[chain_key].items():
                row_id += 1
                allowance = contract.functions.allowance(owner, Web3.to_checksum_address(spender)).call()
                row = _risk_row(row_id, token_name, token["address"], spender_name, spender, chain_key, allowance)
                rows.append(row)
                if row["risk"] == "UNLIMITED":
                    risks.append(row)
        except Exception as exc:
            errors.append(f"{token_name}: {type(exc).__name__}")
    for collection_name, collection in NFT_COLLECTIONS[chain_key].items():
        try:
            contract = w3.eth.contract(address=Web3.to_checksum_address(collection), abi=ERC721_ABI)
            for operator_name, operator in SPENDERS[chain_key].items():
                row_id += 1
                approved = contract.functions.isApprovedForAll(owner, Web3.to_checksum_address(operator)).call()
                row = {"id": row_id, "token": collection_name, "token_name": collection_name, "token_addr": collection, "spender": operator_name, "spender_name": operator_name, "spender_addr": operator, "chain": chain_key, "chain_id": chain["chain_id"], "approval_type": "erc721_operator", "allowance": "Approved" if approved else "Not approved", "risk": "NFT OPERATOR" if approved else "SAFE"}
                rows.append(row)
                if approved:
                    risks.append(row)
        except Exception as exc:
            errors.append(f"{collection_name}: {type(exc).__name__}")
    gas_gwei = eth_balance = None
    try: gas_gwei = float(Web3.from_wei(w3.eth.gas_price, "gwei"))
    except Exception: pass
    try: eth_balance = float(Web3.from_wei(w3.eth.get_balance(owner), "ether"))
    except Exception: pass
    return {"chain": chain["name"], "chain_key": chain_key, "chain_id": chain["chain_id"], "native_symbol": chain["native_symbol"], "explorer": chain["explorer"], "rows": rows, "risks": risks, "errors": errors, "gas_gwei": gas_gwei, "eth_balance": eth_balance}


def compute_risk_score(report: dict[str, Any]) -> int:
    penalty = sum(25 if risk.get("approval_type") == "erc721_operator" else 15 for risk in report["risks"])
    return max(0, 100 - penalty)
