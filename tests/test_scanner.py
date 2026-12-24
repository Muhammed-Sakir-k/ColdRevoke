from unittest.mock import MagicMock

import pytest
from web3 import Web3

import coldrevoke_core as core

WALLET = "0x3f4a1a5c4d7f2e9b8c1a6d3e5f7a9b0c1d2e3f4a"
SPENDER = "0x7a250d5630B4cF539739dF2C5dAcb4c659F2488D"


class MockCall:
    def __init__(self, value): self.value = value
    def call(self): return self.value


def make_web3(allowance=0):
    mock = MagicMock()
    mock.eth.gas_price = 20_000_000_000
    mock.eth.get_balance.return_value = 10**18

    class Functions:
        def allowance(self, owner, spender): return MockCall(allowance if spender.lower() == SPENDER.lower() else 0)
        def isApprovedForAll(self, owner, operator): return MockCall(False)

    contract = MagicMock()
    contract.functions = Functions()
    mock.eth.contract.return_value = contract
    return mock


def test_build_erc20_revoke_uri_uses_checksum_addresses():
    uri = core.build_eip681_uri("0xdAC17F958D2ee523a2206206994597C13D831ec7", SPENDER)
    assert uri == f"ethereum:{Web3.to_checksum_address('0xdAC17F958D2ee523a2206206994597C13D831ec7')}@1/approve?address={Web3.to_checksum_address(SPENDER)}&uint256=0"


def test_build_nft_revoke_uri():
    uri = core.build_revoke_uri({"approval_type": "erc721_operator", "token_addr": "0xdAC17F958D2ee523a2206206994597C13D831ec7", "spender_addr": SPENDER, "chain_id": 137})
    assert "/setApprovalForAll?address=" in uri
    assert uri.endswith("&bool=false")


def test_custom_rpc_is_preferred_and_deduplicated(monkeypatch):
    monkeypatch.setenv("COLDREVOKE_RPC_ETH_1", "https://custom.example")
    candidates = core.rpc_candidates("ethereum", "https://custom.example")
    assert candidates[0] == "https://custom.example"
    assert candidates.count("https://custom.example") == 1


def test_scan_detects_only_max_uint_as_unlimited(monkeypatch):
    monkeypatch.setattr(core, "get_web3", lambda *args: make_web3(core.UNLIMITED))
    report = core.scan_chain(WALLET, "ethereum")
    assert len(report["risks"]) == 4  # One Uniswap V2 allowance per curated asset.
    assert {risk["spender_name"] for risk in report["risks"]} == {"Uniswap V2 Router"}
    assert {risk["risk"] for risk in report["risks"]} == {"UNLIMITED"}


def test_scan_marks_nonzero_allowance_limited(monkeypatch):
    monkeypatch.setattr(core, "get_web3", lambda *args: make_web3(42))
    report = core.scan_chain(WALLET, "ethereum")
    matching = [row for row in report["rows"] if row["spender_name"] == "Uniswap V2 Router" and row["approval_type"] == "erc20"]
    assert len(report["risks"]) == 0
    assert {row["risk"] for row in matching} == {"LIMITED"}


def test_invalid_wallet_never_connects(monkeypatch):
    monkeypatch.setattr(core, "get_web3", lambda *args: pytest.fail("RPC must not be called"))
    with pytest.raises(ValueError, match="Invalid wallet"):
        core.scan_chain("not-an-address", "ethereum")


def test_score_accounts_for_nft_operator_risk():
    assert core.compute_risk_score({"risks": [{"approval_type": "erc721_operator"}]}) == 75
