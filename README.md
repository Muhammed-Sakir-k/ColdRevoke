# ColdRevoke

**Air-Gapped ERC-20 Token Allowance Scanner & Wallet Security Dashboard**

ColdRevoke is a privacy-focused, terminal-based CLI tool that scans Ethereum wallets for dangerous "Unlimited" token approvals and generates air-gapped QR codes to revoke them. 

Unlike web-based tools that require users to connect their wallets to a third-party website, ColdRevoke never touches private keys. It constructs an EIP-681 compliant URI and renders it as a QR code directly in the terminal, allowing users to sign the revocation entirely offline using a hardware wallet or mobile app.

## Why ColdRevoke

- **Zero Trust:** Never connect a hardware wallet to a web interface.
- **Zero Configuration:** Uses public RPC endpoints (Cloudflare). No API keys (Alchemy/Infura) required.
- **Air-Gapped:** Generates EIP-681 QR codes directly in the terminal.
- **Professional UI:** Clean, structured tables using the `rich` library.

## Features

1. **Token Allowance Scanner:** Checks major stablecoins (USDT, USDC, DAI, WETH) against top DeFi routers (Uniswap V2/V3, 1inch, OpenSea) for unlimited allowances.
2. **Air-Gapped Revocation:** Select a risky approval and generate a terminal QR code to revoke it instantly.
3. **Balance Dashboard:** View current ETH and ERC-20 token holdings.
4. **Gas Tracker:** Check current network gas fees to determine optimal transaction times.

## Installation

```bash
# Clone the repository
git clone https://github.com/Muhammed-Sakir-k/ColdRevoke.git
cd ColdRevoke

# Create a virtual environment (recommended)
python3 -m venv venv
source venv/bin/activate

# Install dependencies
pip install -r requirements.txt
```

## Usage

Run the tool:
```bash
python coldrevoke.py
```

**Workflow:**
1. Enter the wallet address to audit.
2. Select **Option 1** to scan for dangerous token approvals.
3. If `UNLIMITED` risks are found, enter the row number (`#`) of the risk to revoke.
4. Scan the generated ASCII QR code with a compatible mobile wallet (MetaMask Mobile, Keystone, Ledger Live, etc.) to sign the `approve(0)` transaction.

## Technical Implementation: The Air-Gap

When a risk is selected for revocation, ColdRevoke constructs an **EIP-681 URI**:

`ethereum:<token_address>@1/approve?address=<spender_address>&uint256=0`

This URI is encoded into a QR code. When scanned by a compatible wallet, it pre-fills a transaction that sets the token allowance to `0`. The private key never leaves the signing device, and the transaction is broadcast directly from the user's wallet.

## Contributing

Pull requests are welcome. If you find a bug or want to add support for additional chains or tokens, please open an issue.

## Disclaimer

ColdRevoke is a security research and awareness tool. Always verify transaction details on the hardware wallet screen before signing. The author is not responsible for lost funds.

## License

MIT License.
