import time
import sys
from web3 import Web3
from rich.console import Console
from rich.table import Table
from rich.panel import Panel
import qrcode

console = Console()

# --- CONNECTION ---
PUBLIC_RPC = "https://cloudflare-eth.com"
w3 = Web3(Web3.HTTPProvider(PUBLIC_RPC))

if not w3.is_connected():
    console.print("[bold red][!] Failed to connect to Ethereum network.[/bold red]")
    exit()

# --- ABIs ---
# Minimal ABI for checking allowances AND balances
erc20_abi = [
    {
        "constant": True,
        "inputs": [{"name": "_owner", "type": "address"}, {"name": "_spender", "type": "address"}],
        "name": "allowance",
        "outputs": [{"name": "", "type": "uint256"}],
        "type": "function"
    },
    {
        "constant": True,
        "inputs": [{"name": "_owner", "type": "address"}],
        "name": "balanceOf",
        "outputs": [{"name": "balance", "type": "uint256"}],
        "type": "function"
    },
    {
        "constant": True,
        "inputs": [],
        "name": "decimals",
        "outputs": [{"name": "", "type": "uint8"}],
        "type": "function"
    }
]

# --- DATA ---
TOKENS = {
    "USDT": "0xdAC17F958D2ee523a2206206994597C13D831ec7",
    "USDC": "0xA0b86991c6218b36c1d19D4a2e9Eb0cE3606eB48",
    "DAI":  "0x6B175474E89094C44Da98b954EedeAC495271d0F",
    "WETH": "0xC02aaA39b223FE8D0A0e5C4F27eAD9083C756Cc2"
}

SPENDERS = {
    "Uniswap V2 Router": "0x7a250d5630B4cF539739dF2C5dAcb4c659F2488D",
    "Uniswap V3 Router": "0xE592427A0AEce92De3Edee1F18E0157C05861564",
    "1inch Router":      "0x1111111254fb6c44bAC0beD2854e76F90643097d",
    "OpenSea (Seaport)": "0x0000000000000068F116a894984e2DB1123eB395"
}

# --- BANNER ---
def print_banner():
    logo = r"""
  ____ _                 _    ____            _             
 / ___| | ___  _   _  __| |  / ___|___  _ __ | |_ ___ _ __ 
| |   | |/ _ \| | | |/ _` | | |   / _ \| '_ \| __/ _ \ '__|
| |___| | (_) | |_| | (_| | | |__| (_) | | | | ||  __/ |   
 \____|_|\___/ \__,_|\__,_|  \____\___/|_| |_|\__\___|_|   
    """
    console.print(f"[bold cyan]{logo}[/bold cyan]")
    subtitle = ">> Air-Gapped Wallet Security Dashboard v0.2 <<"
    for char in subtitle:
        console.print(char, end="", style="bold green", highlight=False)
        time.sleep(0.01) 
    print("\n")

# --- FEATURE 1: APPROVAL SCANNER ---
def scan_approvals(wallet_address):
    console.print(Panel("[bold]Module: Token Allowance Scanner[/bold]", expand=False))
    table = Table(title=f"Allowance Report for {wallet_address[:6]}...{wallet_address[-4:]}", show_lines=True)
    table.add_column("#", style="dim", justify="center")
    table.add_column("Token", style="cyan", no_wrap=True)
    table.add_column("Spender", style="magenta")
    table.add_column("Allowance", justify="right", style="green")
    table.add_column("Risk", justify="center")

    risks_found = []
    row_count = 1

    for token_name, token_addr in TOKENS.items():
        contract = w3.eth.contract(address=Web3.to_checksum_address(token_addr), abi=erc20_abi)
        for spender_name, spender_addr in SPENDERS.items():
            allowance = contract.functions.allowance(
                Web3.to_checksum_address(wallet_address), 
                Web3.to_checksum_address(spender_addr)
            ).call()
            
            UNLIMITED = 115792089237316195423570985008687907853269984665640564039457584007913129639935
            
            if allowance == 0:
                risk = "[green]SAFE[/green]"
                display_allowance = "0"
            elif allowance >= UNLIMITED:
                risk = "[bold red]UNLIMITED[/bold red]"
                display_allowance = "∞"
                risks_found.append({"id": row_count, "token_addr": token_addr, "spender_addr": spender_addr, "token_name": token_name, "spender_name": spender_name})
            else:
                risk = "[yellow]LIMITED[/yellow]"
                display_allowance = str(allowance)

            table.add_row(str(row_count), token_name, spender_name, display_allowance, risk)
            row_count += 1

    console.print(table)
    
    if not risks_found:
        console.print("\n[bold green][+] No unlimited allowances found. Wallet is clean![/bold green]")
        return

    console.print(f"\n[bold red][!] Found {len(risks_found)} UNLIMITED allowances![/bold red]")
    choice = console.input("[bold]Enter the number (#) to generate Revoke QR, or 'q' to quit: [/bold]")
    
    if choice.lower() == 'q': return
        
    try:
        choice_id = int(choice)
        selected_risk = next((r for r in risks_found if r["id"] == choice_id), None)
        if not selected_risk:
            console.print("[bold red][!] Invalid number.[/bold red]")
            return
            
        console.print(f"\n[bold]Generating Air-Gapped Revocation QR for {selected_risk['token_name']}...[/bold]")
        eip681_uri = f"ethereum:{selected_risk['token_addr']}@1/approve?address={selected_risk['spender_addr']}&uint256=0"
        
        qr = qrcode.QRCode()
        qr.add_data(eip681_uri)
        qr.make(fit=True)
        console.print("\n[bold cyan][*] Scan this QR code with your mobile/hardware wallet:[/bold cyan]\n")
        qr.print_ascii(invert=True)
        
    except ValueError:
        console.print("[bold red][!] Please enter a valid number.[/bold red]")

# --- FEATURE 2: BALANCE CHECKER ---
def check_balances(wallet_address):
    console.print(Panel("[bold]Module: Wallet Balance Dashboard[/bold]", expand=False))
    table = Table(title=f"Asset Holdings for {wallet_address[:6]}...{wallet_address[-4:]}", show_lines=True)
    table.add_column("Asset", style="cyan", no_wrap=True)
    table.add_column("Balance", justify="right", style="green")

    # Check ETH
    eth_balance = w3.eth.get_balance(wallet_address)
    table.add_row("ETH", f"{w3.from_wei(eth_balance, 'ether'):.4f}")

    # Check Tokens
    for token_name, token_addr in TOKENS.items():
        contract = w3.eth.contract(address=Web3.to_checksum_address(token_addr), abi=erc20_abi)
        decimals = contract.functions.decimals().call()
        balance = contract.functions.balanceOf(Web3.to_checksum_address(wallet_address)).call()
        formatted_balance = balance / (10 ** decimals)
        table.add_row(token_name, f"{formatted_balance:.2f}")

    console.print(table)

# --- FEATURE 3: GAS TRACKER ---
def check_gas():
    console.print(Panel("[bold]Module: Network Gas Tracker[/bold]", expand=False))
    gas_wei = w3.eth.gas_price
    gas_gwei = w3.from_wei(gas_wei, 'gwei')
    
    # Simple logic to tell user if gas is high or low
    if gas_gwei < 20:
        status = "[bold green]LOW (Good time to transact)[/bold green]"
    elif gas_gwei < 50:
        status = "[bold yellow]MEDIUM[/bold yellow]"
    else:
        status = "[bold red]HIGH (Wait if possible)[/bold red]"

    console.print(f"Current Gas Price: [bold cyan]{gas_gwei:.2f} Gwei[/bold cyan]")
    console.print(f"Network Status: {status}\n")

# --- MAIN MENU LOOP ---
def main():
    print_banner()
    wallet_address = console.input("[bold][?] Enter target wallet address: [/bold]")
    
    if not w3.is_address(wallet_address):
        console.print("[bold red][!] Invalid Ethereum address. Exiting.[/bold red]")
        return

    while True:
        console.print("\n[bold cyan]--- ColdRevoke Main Menu ---[/bold cyan]")
        console.print("[1] Scan Token Approvals (Risk Analysis)")
        console.print("[2] Check Wallet Balances (Asset Dashboard)")
        console.print("[3] Check Network Gas Fees")
        console.print("[0] Exit")
        
        choice = console.input("\n[bold][?] Select an option: [/bold]")
        
        if choice == '1':
            scan_approvals(wallet_address)
        elif choice == '2':
            check_balances(wallet_address)
        elif choice == '3':
            check_gas()
        elif choice == '0':
            console.print("[bold]Exiting ColdRevoke. Stay safe.[/bold]")
            break
        else:
            console.print("[bold red][!] Invalid option. Try again.[/bold red]")

if __name__ == "__main__":
    main()
