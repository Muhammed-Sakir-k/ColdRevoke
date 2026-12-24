"""ColdRevoke's read-only terminal interface."""

from __future__ import annotations

import qrcode
from rich.console import Console
from rich.panel import Panel
from rich.table import Table
from web3 import Web3

from coldrevoke_core import CHAINS, build_revoke_uri, compute_risk_score, scan_chain

console = Console()


def print_banner() -> None:
    console.print(Panel.fit("[bold cyan]ColdRevoke[/bold cyan]\n[green]Air-gapped approval audit · read-only by design[/green]"))


def choose_chain() -> str:
    table = Table(show_header=True)
    table.add_column("#", style="cyan")
    table.add_column("Network")
    keys = list(CHAINS)
    for index, key in enumerate(keys, 1):
        table.add_row(str(index), CHAINS[key]["name"])
    console.print(table)
    answer = console.input("[bold]Choose network [1]: [/bold]").strip() or "1"
    try:
        return keys[int(answer) - 1]
    except (ValueError, IndexError):
        raise ValueError("Please choose a network from the list.")


def print_report(report: dict) -> None:
    table = Table(title=f"Approval report — {report['chain']}", show_lines=True)
    table.add_column("#", style="dim", justify="right")
    table.add_column("Asset", style="cyan")
    table.add_column("Spender")
    table.add_column("Approval", justify="right")
    table.add_column("Risk")
    for row in report["rows"]:
        color = "green" if row["risk"] == "SAFE" else ("red" if row["risk"] in {"UNLIMITED", "NFT OPERATOR"} else "yellow")
        table.add_row(str(row["id"]), row["token"], row["spender"], row["allowance"], f"[{color}]{row['risk']}[/{color}]")
    console.print(table)
    console.print(f"Security score: [bold]{compute_risk_score(report)}/100[/bold]")
    if report["errors"]:
        console.print(f"[yellow]Some registry calls failed ({len(report['errors'])}); results are incomplete.[/yellow]")


def render_revoke_qr(risk: dict) -> None:
    uri = build_revoke_uri(risk)
    console.print("\n[bold cyan]Unsigned revocation request — verify every field on your wallet:[/bold cyan]")
    console.print(uri)
    qr = qrcode.QRCode(error_correction=qrcode.constants.ERROR_CORRECT_H)
    qr.add_data(uri)
    qr.make(fit=True)
    qr.print_ascii(invert=True)


def main() -> None:
    print_banner()
    wallet = console.input("[bold]Public wallet address: [/bold]").strip()
    if not Web3.is_address(wallet):
        console.print("[bold red]Invalid EVM address. No request was made.[/bold red]")
        return
    try:
        chain = choose_chain()
    except ValueError as exc:
        console.print(f"[bold red]{exc}[/bold red]")
        return
    custom_rpc = console.input("Custom RPC URL (optional, press Enter to use failover list): ").strip() or None
    with console.status("Reading public chain data…"):
        try:
            report = scan_chain(wallet, chain, custom_rpc)
        except Exception as exc:  # noqa: BLE001
            console.print(f"[bold red]Scan failed: {exc}[/bold red]")
            return
    print_report(report)
    if not report["risks"]:
        console.print("[green]No unlimited ERC-20 or configured NFT-operator approvals were found.[/green]")
        return
    choice = console.input("Enter a risk # to render a revocation QR, or q to quit: ").strip().lower()
    if choice == "q":
        return
    selected = next((risk for risk in report["risks"] if str(risk["id"]) == choice), None)
    if not selected:
        console.print("[bold red]That is not a revocable risk row.[/bold red]")
        return
    render_revoke_qr(selected)
    console.print("[yellow]ColdRevoke cannot sign or broadcast this transaction.[/yellow]")


if __name__ == "__main__":
    main()
