# Threat Model — ColdRevoke

## Scope
ColdRevoke is a read-only, non-custodial scanner of its curated ERC-20 and ERC-721-operator registry. It generates air-gapped EIP-681 QR codes for revocation. This document outlines the security assumptions, trust boundaries, and known limitations of the tool.

## Trust Boundaries

### In Scope (Protected by Design)
- Private keys and seed phrases: never accepted, stored, transmitted, or processed.
- Transaction signing: performed entirely on the user's signing device (mobile/hardware wallet), never by ColdRevoke.
- Transaction broadcasting: performed by the user's wallet directly to the network, never by ColdRevoke.

### Out of Scope / Trusted Third Parties
- Public RPC nodes: ColdRevoke queries read-only endpoints (eth_call, eth_getBalance, eth_gasPrice). The node operator can observe the wallet address being queried and the IP address of the requester. No secrets are revealed.
- QR code rendering: performed entirely client-side (terminal ASCII or Streamlit/PIL image). No QR data is sent to any server.
- EIP-681 URI interpretation: depends on the user's wallet correctly implementing EIP-681 and displaying the transaction details (spender, token, value=0) before signing.

## Threats & Mitigations

| Threat | Severity | Mitigation |
|--------|----------|------------|
| Malicious RPC node returns forged allowance data | Medium | Users can inject a private RPC via env var / UI settings. Defaults use multiple public nodes with failover. |
| Compromised Streamlit host serves tampered QR | Low | QR data is generated locally in the browser tab from the scan result; the host never sees private keys. For paranoid users, run the Docker image locally. |
| User signs a malicious transaction instead of revocation | Medium | Wallet must display full transaction details pre-sign. Users must verify the spender/token/value before confirming. |
| Phishing / look-alike ColdRevoke site | Low | Verify the GitHub source and Streamlit Community Cloud URL. No login/API keys means nothing to phish for credentials. |
| Address leakage via RPC logs | Low | Only the public address is queried. No keys, no transactions, no balances beyond native/token holdings. |
| Incomplete contract coverage | High | `eth_call` cannot discover historical approvals. A clean result only covers the curated registry; do not interpret it as a complete wallet audit. |
| Permit2 / signature-based approvals not fully audited | Medium | Permit2 is included as a spender where deployed, but signature-based permissions and expirations require dedicated indexing. |

## Limitations
- ColdRevoke cannot revoke approvals itself; it only produces the QR/URI for the user to sign.
- The tool checks on-chain `allowance` and `setApprovalForAll` only for configured assets, spenders, and NFT collections. It is not a chain-wide approval indexer.
- Accuracy depends on the RPC node's data freshness. Recently granted/revoked allowances may not be immediately reflected.
- EIP-681 support depends on the receiving wallet. Not all hardware wallets fully support EIP-681 URIs.

## Data Handling
- Stateless: no cookies, localStorage, tracking pixels, or server-side sessions.
- Ephemeral: scan results live only in memory for the duration of the page session and are wiped on refresh.
- No mandatory API keys or user registration.

## Responsible Use
ColdRevoke is a security research and awareness tool. Always verify transaction details on the hardware wallet screen before signing. The authors are not responsible for lost funds.
