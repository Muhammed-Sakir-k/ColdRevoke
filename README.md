# ColdRevoke

**Air-gapped, read-only wallet approval auditing for EVM chains.**

ColdRevoke never asks for a wallet connection, a signature, a private key, or a seed phrase. It reads public allowance data over JSON-RPC and renders an unsigned EIP-681 revocation request as a QR code. Your phone or hardware wallet signs and broadcasts independently.

## What it does

- Audits a conservative, documented ERC-20 token/spender registry on Ethereum, Polygon, Arbitrum, Base, BNB Chain, and Avalanche.
- Detects `uint256.max` ERC-20 allowances and configured ERC-721 `setApprovalForAll` operators.
- Generates `approve(spender, 0)` and `setApprovalForAll(operator, false)` EIP-681 requests; it never broadcasts them.
- Uses a public RPC failover list, with optional per-session custom RPC or `COLDREVOKE_RPC_<NETWORK>_<1..3>` environment variables.
- Ships as a Streamlit dashboard, a Rich-powered CLI, and a Docker image for local hosting.

## Important scope boundary

An RPC `eth_call` cannot discover every contract a wallet has ever approved. ColdRevoke therefore checks the curated registry in [`coldrevoke_core.py`](coldrevoke_core.py), rather than claiming a complete wallet inventory. A full approval history requires indexing on-chain Approval events. Treat a clean result as “no risky approval found in this registry,” not “no approvals exist.”

The built-in NFT operator registry currently includes BAYC and Pudgy Penguins on Ethereum; add verified collection addresses to `NFT_COLLECTIONS` to expand it. Permit2 and off-chain permit signatures are not a complete audit in this version.

## Install and run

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

For a local container:

```bash
docker build -t coldrevoke .
docker run --rm -p 8501:8501 coldrevoke
```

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
