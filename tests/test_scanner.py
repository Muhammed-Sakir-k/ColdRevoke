import pytest
from unittest.mock import MagicMock
from web3 import Web3

from app import (
    build_eip681_uri,
    compute_risk_score,
    generate_qr_image,
    scan_chain,
    UNLIMITED,
)

WALLET = "0x3f4a1a5c4d7f2e9b8c1a6d3e5f7a9b0c1d2e3f4a"
TOKEN_ADDR = "0xdAC17F958D2ee523a2206206994597C13D831ec7"
SPENDER_ADDR = "0x7a250d5630B4cF539739dF2C5dAcb4c659F2488D"


def _make_mock_w3(allowance_values):
    """Build a Web3 mock whose contract.allowance returns values from the dict."""
    mock = MagicMock()
    mock.is_address.return_value = True
    mock.to_checksum_address = Web3.to_checksum_address
    mock.eth.gas_price = 20_000_000_000
    mock.eth.get_balance.return_value = 1 * 10**18

    class MockFunctions:
        def __init__(self, allowances):
            self._allowances = allowances

        def allowance(self, owner, spender):
            return MockCall(self._allowances.get((owner.lower(), spender.lower()), 0))

    class MockContract:
        def __init__(self, address, abi):
            self.functions = MockFunctions(allowance_values)

    mock.eth.contract.return_value = MockContract(None, None)
    return mock


class MockCall:
    def __init__(self, value):
        self._value = value

    def call(self):
        return self._value


def test_build_eip681_uri():
    uri = build_eip681_uri(TOKEN_ADDR, SPENDER_ADDR, chain_id=1)
    assert uri.startswith("ethereum:")
    assert Web3.to_checksum_address(TOKEN_ADDR) in uri
    assert Web3.to_checksum_address(SPENDER_ADDR) in uri
    assert "approve?address=" in uri
    assert "uint256=0" in uri


def test_compute_risk_score_clean():
    report = {"risks": []}
    assert compute_risk_score(report) == 100


def test_compute_risk_score_with_risks():
    report = {"risks": [{"id": 1}, {"id": 2}]}
    assert compute_risk_score(report) == 70


def test_generate_qr_image_returns_pil():
    img = generate_qr_image("ethereum:0xabc@1/approve?address=0xdef&uint256=0")
    from PIL import Image

    assert isinstance(img, Image.Image)


def test_scan_chain_detects_unlimited(monkeypatch):
    allowances = {
        (WALLET.lower(), SPENDER_ADDR.lower()): UNLIMITED,
    }
    mock_w3 = _make_mock_w3(allowances)
    monkeypatch.setattr("app.get_web3", lambda chain: mock_w3)

    report = scan_chain(WALLET, "ethereum")
    assert report["chain"] == "Ethereum Mainnet"
    assert len(report["risks"]) == 4
    assert all(r["spender_name"] == "Uniswap V2 Router" for r in report["risks"])
    assert {r["token_name"] for r in report["risks"]} == {"USDT", "USDC", "DAI", "WETH"}


def test_scan_chain_safe_when_zero(monkeypatch):
    allowances = {
        (WALLET.lower(), SPENDER_ADDR.lower()): 0,
    }
    mock_w3 = _make_mock_w3(allowances)
    monkeypatch.setattr("app.get_web3", lambda chain: mock_w3)

    report = scan_chain(WALLET, "ethereum")
    assert len(report["risks"]) == 0
