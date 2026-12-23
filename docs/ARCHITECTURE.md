# Architecture — ColdRevoke

## Overview
ColdRevoke follows a strict "air-gap" data flow. It is a read-only observer that never handles private keys and never broadcasts transactions. Revocation is performed entirely by the user's signing device.

```
┌─────────────┐      eth_call (read-only)      ┌──────────────────┐
│   User      │ ─────────────────────────────► │ Public RPC Node  │
│  (Address)  │                                │ (Cloudflare/Ankr)│
└─────────────┘                                └────────┬─────────┘
                                                        │ allowance data
                                                        ▼
                                              ┌──────────────────┐
                                              │ ColdRevoke (local) │
                                              │ - parse allowances │
                                              │ - build EIP-681    │
                                              │ - render QR        │
                                              └────────┬─────────┘
                                                       │ QR image / URI
                                                       ▼
                                              ┌──────────────────┐
                                              │ User's Wallet      │
                                              │ (phone / hardware) │
                                              │ signs offline      │
                                              └────────┬─────────┘
                                                       │ signed tx
                                                       ▼
                                              ┌──────────────────┐
                                              │ Broadcast to       │
                                              │ blockchain         │
                                              └──────────────────┘
```

ColdRevoke never sees step 4 (signing) or step 5 (broadcast).

## Tech Stack
- **Language:** Python 3.10+
- **Blockchain:** web3.py
- **CLI UI:** Rich (tables, panels, color-coded risk)
- **Web UI:** Streamlit (responsive, mobile-first)
- **QR:** qrcode + PIL (image) / terminal ASCII (CLI)
- **Hosting:** Streamlit Community Cloud; Docker available for local/air-gapped hosting

## Data Flow (Air-Gap)

1. **Input:** User enters a public address (`0x...`) into ColdRevoke (CLI or Streamlit).
2. **Query:** ColdRevoke issues read-only `eth_call` to a public RPC node for `allowance(owner, spender)` across configured ERC-20 tokens and spenders.
3. **Response:** Blockchain returns allowance values. ColdRevoke parses and classifies them as `SAFE` / `LIMITED` / `UNLIMITED`.
4. **Generation:** For any `UNLIMITED` allowance, ColdRevoke constructs an EIP-681 URI locally:
   ```
   ethereum:<token_address>@<chain_id>/approve?address=<spender_address>&uint256=0
   ```
5. **Visual:** The URI is rendered as a QR code (terminal ASCII in CLI; PIL image in Streamlit).
6. **Signing:** User scans the QR with a mobile/hardware wallet. The private key never leaves the device.
7. **Broadcast:** User's wallet broadcasts the signed `approve(0)` transaction directly to the network.

## Modules

### `coldrevoke.py` — CLI
- `print_banner()` — ASCII logo with animated subtitle.
- `scan_approvals(wallet)` — scans ERC-20 allowances, displays Rich table, prompts for revocation selection.
- `check_balances(wallet)` — native + token balance dashboard.
- `check_gas()` — gas price tracker with good/medium/high status.
- `main()` — interactive menu loop.

### `app.py` — Streamlit Web Dashboard
- Multi-chain support (Ethereum, Polygon, Arbitrum, Base, BNB, Avalanche).
- Dynamic RPC failover with custom RPC injection via env vars / UI.
- Wallet risk score (0–100), real-time gas tracker, native & token balance view.
- Batch-style revocation queue with selectable risks and downloadable PNG QR codes.
- Stateless, no cookies/tracking.

### Shared Constants
- `ERC20_ABI` — minimal ABI for `allowance`, `balanceOf`, `decimals`, `symbol`.
- `TOKENS_MAINNET` / `SPENDERS_MAINNET` — token and spender registries.
- `UNLIMITED` — `uint256.max` threshold.
- `CHAINS` — per-chain RPC endpoints, chain IDs, explorers.

## EIP-681 URI Format
```
ethereum:<token_address>@<chain_id>/approve?address=<spender_address>&uint256=0
```
Setting `uint256=0` resets the allowance to zero, effectively revoking the spender's permission.

## Security Properties
- **No private keys:** zero functions accept, store, or process keys/seeds.
- **Read-only by design:** only `eth_call` and `eth_getBalance` are used. No `eth_sendTransaction`.
- **Stateless sessions:** no persistence; every scan is ephemeral.
- **No mandatory API keys:** public RPC endpoints used by default; private RPC optional.

## Future Work (V2+)
- Docker container for fully local/offline hosting.
- JSON/CSV exportable audit reports.
- Multi-wallet watchlist dashboard.
- Permit2 (EIP-2612) signature-based approval detection.
- Revoke.cash threat-intelligence integration for malicious spender flagging.
