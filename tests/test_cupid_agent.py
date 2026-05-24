import pytest
from unittest.mock import AsyncMock, MagicMock, patch
from backend.cupid_agent import CupidAgent
from backend.hedera_client import HederaClient


@pytest.mark.asyncio
async def test_cupid_agent_fallback_conversational():
    # Setup mocked HederaClient
    mock_hedera = MagicMock(spec=HederaClient)
    mock_hedera.account_id_str = "0.0.12345"
    mock_hedera.client = MagicMock()
    mock_hedera.api = AsyncMock()

    agent = CupidAgent(mock_hedera)

    # Standard conversational input should draw from cupid lines
    res = await agent.chat("hello cupid!", "0.0.99999")
    assert "response" in res
    assert "(Try asking me to" in res["response"]
    assert res["tx_id"] is None
    assert res["hcs_sequence"] is None


@pytest.mark.asyncio
async def test_cupid_agent_fallback_balance():
    mock_hedera = MagicMock(spec=HederaClient)
    mock_hedera.account_id_str = "0.0.12345"
    mock_hedera.client = MagicMock()
    mock_hedera.api = AsyncMock()
    mock_hedera.get_balance_hbar.return_value = 42.0

    agent = CupidAgent(mock_hedera)

    # Ask for balance
    res = await agent.chat("what's the balance of 0.0.12345?", "0.0.12345")
    assert "response" in res
    assert "42.00 HBAR" in res["response"]
    assert res["tx_id"] is None
    assert res["hcs_sequence"] is None


@pytest.mark.asyncio
async def test_cupid_agent_fallback_tip():
    mock_hedera = MagicMock(spec=HederaClient)
    mock_hedera.account_id_str = "0.0.12345"
    mock_hedera.client = MagicMock()
    
    mock_api = AsyncMock()
    mock_raw = MagicMock()
    mock_raw.transaction_id = "0.0.12345@1234567.890"
    mock_res = MagicMock()
    mock_res.error = None
    mock_res.raw = mock_raw
    mock_api.run.return_value = mock_res
    mock_hedera.api = mock_api

    agent = CupidAgent(mock_hedera)

    # Ask to tip
    res = await agent.chat("tip 5 HBAR to 0.0.98765", "0.0.12345")
    assert "response" in res
    assert "Successfully tipped 5.0 HBAR to 0.0.98765" in res["response"]
    assert res["tx_id"] == "0.0.12345@1234567.890"
    assert res["hcs_sequence"] is None

    # Verify tool execution parameters
    mock_api.run.assert_called_once_with(
        "transfer_hbar_tool",
        {
            "transfers": [{"account_id": "0.0.98765", "amount": 5.0}],
            "transaction_memo": "LL:CUPID_TIP:0.0.12345",
        }
    )


@pytest.mark.asyncio
async def test_cupid_agent_fallback_shoutout():
    mock_hedera = MagicMock(spec=HederaClient)
    mock_hedera.account_id_str = "0.0.12345"
    mock_hedera.client = MagicMock()
    
    mock_api = AsyncMock()
    mock_raw = MagicMock()
    mock_raw.transaction_id = "0.0.12345@1234567.890"
    mock_res = MagicMock()
    mock_res.error = None
    mock_res.raw = mock_raw
    mock_api.run.return_value = mock_res
    mock_hedera.api = mock_api

    agent = CupidAgent(mock_hedera)

    # Mock mirror node or receipt query
    mock_receipt = MagicMock()
    mock_receipt.topic_sequence_number = 999

    with patch("hiero_sdk_python.TransactionGetReceiptQuery") as mock_query_class:
        mock_query = MagicMock()
        mock_query.set_transaction_id.return_value = mock_query
        mock_query.execute.return_value = mock_receipt
        mock_query_class.return_value = mock_query

        # Ask to shoutout
        res = await agent.chat("shoutout Love is in the air!", "0.0.12345")
        assert "response" in res
        assert "Submitted your shoutout to HCS!" in res["response"]
        assert "Love is in the air!" in res["response"]
        assert res["tx_id"] == "0.0.12345@1234567.890"
        assert res["hcs_sequence"] == 999
