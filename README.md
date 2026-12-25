# ColdRevoke

**Air-gapped, read-only wallet approval auditing for EVM chains.**

ColdRevoke never asks for a wallet connection, a signature, a private key, or a seed phrase. It reads public allowance data over JSON-RPC and renders an unsigned EIP-681 revocation request as a QR code. Your phone or hardware wallet signs and broadcasts independently.

## Why it exists

When you use a DEX (Uniswap) or an NFT marketplace (OpenSea), you grant the app permission to spend your tokens — usually an **Unlimited Allowance** that never expires on-chain. If that app is later hacked, that old permission can drain your wallet years afterward.

Most revocation tools ask you to connect via WalletConnect or a browser extension. If the site or an extension is compromised, the "fix" becomes the attack. ColdRevoke closes that gap: it only reads chain data and hands you an **EIP-681 QR code** to scan with your mobile or hardware wallet (Ledger, Keystone, MetaMask Mobile). Your device builds and signs locally — your private key never touches the internet, our servers, or your computer.

## What it does

- Audits a conservative, documented ERC-20 token/spender registry on Ethereum, Polygon, Arbitrum, Base, BNB Chain, and Avalanche.
- Detects `uint256.max` ERC-20 allowances, limited non-zero allowances, and configured ERC-721 `setApprovalForAll` operators.
- Generates `approve(spender, 0)` and `setApprovalForAll(operator, false)` EIP-681 requests; it never broadcasts them.
- Scores wallet exposure (0–100), shows gas and native balance, and highlights flagged rows first.
- Uses a public RPC failover list, with an optional per-session custom RPC or `COLDREVOKE_RPC_<NETWORK>_<1..3>` environment variables.
- Ships as a monochrome Streamlit dashboard, a Rich-powered CLI, and a Docker image for local hosting.

## Dashboard

The Streamlit app (`app.py`) is a single dark, black-and-white page:

| Section | What it shows |
| --- | --- |
| Top bar | `COLDREVOKE` wordmark and jump links: **Scan**, **How it works**, **Why it matters** |
| 01 · Scan a public address | Address input, network selector, optional custom RPC, and a live registry strip (tokens / spenders / NFT collections / chain id) |
| 02 · Audit report | Flagged-approvals alert, security-score ring, native balance, and a risk table with flagged rows first |
| 03 · Build a revocation request | Pick a flagged approval → QR code, exact call, EIP-681 URI, and an on-device verification checklist |
| A · Why it matters | The problem (unlimited approvals never expire), the gap (connecting a wallet is the risk), and the air-gapped solution |
| B · Why use ColdRevoke | True air-gap, zero-trust architecture, no API keys, multi-chain support |
| C · How it works | Five steps: Input → Audit → Identify → Revoke → Sign |

## Important scope boundary

An RPC `eth_call` cannot discover every contract a wallet has ever approved. ColdRevoke therefore checks the curated registry in [`coldrevoke_core.py`](coldrevoke_core.py), rather than claiming a complete wallet inventory. A full approval history requires indexing on-chain Approval events. Treat a clean result as "no risky approval found in this registry," not "no approvals exist."

The built-in NFT operator registry currently includes BAYC and Pudgy Penguins on Ethereum; add verified collection addresses to `NFT_COLLECTIONS` to expand it. Permit2 and off-chain permit signatures are not a complete audit in this version.

## Install and run

Requires **Python 3.10+** (the Docker image uses 3.12).

```bash
git clone https://github.com/Muhammed-Sakir-k/ColdRevoke.git
cd ColdRevoke
python -m venv venv
# Windows: venv\Scripts\activate   |   macOS/Linux: source venv/bin/activate
pip install -r requirements.txt

streamlit run app.py
# or
python coldrevoke.py
```

Streamlit normally opens `http://localhost:8501`. On a server or in a script, add `--server.headless true` to avoid the first-run email prompt.

For a local container:

```bash
docker build -t coldrevoke .
docker run --rm -p 8501:8501 coldrevoke
```

## Configuration

Optional environment variables for private or premium RPC endpoints (checked before the built-in public list):

| Variable | Chain |
| --- | --- |
| `COLDREVOKE_RPC_ETH_1..3` | Ethereum Mainnet |
| `COLDREVOKE_RPC_POLY_1..3` | Polygon |
| `COLDREVOKE_RPC_ARB_1..3` | Arbitrum One |
| `COLDREVOKE_RPC_BASE_1..3` | Base |
| `COLDREVOKE_RPC_BNB_1..3` | BNB Chain |
| `COLDREVOKE_RPC_AVAX_1..3` | Avalanche C-Chain |

## Safe revocation workflow

1. Enter only a public EVM address.
2. Review each flagged token, spender/operator, chain, and QR URI.
3. Scan the QR using a wallet that supports EIP-681.
4. On the wallet screen, confirm the contract, spender/operator, chain, and zero/false value before signing.
5. Broadcast from the wallet. ColdRevoke does not see or submit the signed transaction.

## Security properties

- No private-key, mnemonic, WalletConnect, signing, or transaction-send APIs.
- Reads are limited to `eth_call`, `eth_getBalance`, and `eth_gasPrice`.
- The dashboard does not persist scan results; optional custom RPC values are used only for the current scan.
- RPC providers can associate the queried public address with your IP address. Run locally with your own RPC for stronger privacy.

See [the threat model](docs/THREAT_MODEL.md) and [architecture notes](docs/ARCHITECTURE.md) before relying on the tool.

## Test

```bash
python -m pytest -q
```

## Disclaimer

Security software cannot replace verifying a transaction on the signing device. ColdRevoke is provided for research and awareness; use it at your own risk.

## License

MIT
