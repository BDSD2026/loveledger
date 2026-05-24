"""Wrapper around the official hedera-agent-kit Python SDK and hiero-sdk-python.

Exposes all on-chain operations (HBAR transfers, HCS topic submissions, and
HTS NFT minting) using the official Hedera Agent Kit and its core plugins.
"""
import base64
import json
import httpx
import asyncio
import threading
from concurrent.futures import Future
from typing import Optional

import hiero_sdk_python as h
from hedera_agent_kit import HederaAgentAPI, Context, HcsAuditTrailHook
from hedera_agent_kit.plugins import core_account_plugin, core_consensus_plugin, core_token_plugin


class HederaClient:
    def __init__(self, account_id: str, private_key: str, network: str = "testnet"):
        self.account_id_str = account_id
        self.network = network
        self.account_id = h.AccountId.from_string(account_id)
        self.private_key = h.PrivateKey.from_string_ecdsa(private_key.lstrip("0x"))
        if network == "testnet":
            self.client = h.Client.for_testnet()
        elif network == "mainnet":
            self.client = h.Client.for_mainnet()
        else:
            raise ValueError(f"Unknown network: {network}")
        self.client.set_operator(self.account_id, self.private_key)

        # Initialize the Hedera Agent Kit Context with real-time HCS Audit Trail Hook & API
        from backend.config import settings
        audit_hook = HcsAuditTrailHook(
            relevant_tools=["transfer_hbar_tool", "submit_topic_message_tool", "mint_non_fungible_token_tool"],
            hcs_topic_id=settings.hcs_topic_id
        )
        ctx = Context(account_id=account_id, hooks=[audit_hook])
        all_tools = []
        all_tools.extend(core_account_plugin.tools(ctx))
        all_tools.extend(core_consensus_plugin.tools(ctx))
        all_tools.extend(core_token_plugin.tools(ctx))

        self.api = HederaAgentAPI(client=self.client, context=ctx, tools=all_tools)

    def _run_sync(self, coro):
        """Run an async coroutine synchronously, even inside an active FastAPI event loop."""
        def run_in_thread(c, future):
            try:
                loop = asyncio.new_event_loop()
                asyncio.set_event_loop(loop)
                result = loop.run_until_complete(c)
                future.set_result(result)
            except Exception as e:
                future.set_exception(e)
            finally:
                loop.close()

        future = Future()
        t = threading.Thread(target=run_in_thread, args=(coro, future))
        t.start()
        t.join()
        return future.result()

    @property
    def mirror_base(self) -> str:
        return f"https://{self.network}.mirrornode.hedera.com/api/v1"

    def get_balance_hbar(self) -> float:
        r = httpx.get(f"{self.mirror_base}/accounts/{self.account_id_str}", timeout=10.0)
        r.raise_for_status()
        return r.json().get("balance", {}).get("balance", 0) / 1e8

    async def send_hbar_async(self, to_account_id: str, amount_hbar: float, memo: str = "") -> str:
        # Self-transfer no-op: the Hedera Agent Kit normalizer overwrites the
        # source debit on top of the recipient credit when both are the same
        # account, producing a single-account-negative transfer that fails
        # precheck with INVALID_ACCOUNT_AMOUNTS. We mark it skipped and return
        # a synthetic id so callers can render an explanatory event.
        if to_account_id == self.account_id_str:
            print(f"[send_hbar] skip self-transfer to {to_account_id} (no-op for demo)")
            return f"self-transfer:skipped:{to_account_id}"

        params = {
            "transfers": [
                {"account_id": to_account_id, "amount": amount_hbar}
            ],
            "transaction_memo": memo,
        }
        res = await self.api.run("transfer_hbar_tool", params)
        if res.error:
            raise ValueError(f"HBAR transfer failed: {res.error}")
        return str(res.raw.transaction_id)

    def send_hbar(self, to_account_id: str, amount_hbar: float, memo: str = "") -> str:
        """Send HBAR from operator to `to_account_id` using Hedera Agent Kit. Returns transaction ID."""
        return self._run_sync(self.send_hbar_async(to_account_id, amount_hbar, memo))

    async def submit_hcs_message_async(self, topic_id: str, message: str) -> int:
        params = {
            "topic_id": topic_id,
            "message": message,
        }
        res = await self.api.run("submit_topic_message_tool", params)
        if res.error:
            raise ValueError(f"HCS message submission failed: {res.error}")
        
        # Get sequence number using TransactionGetReceiptQuery
        tx_id = res.raw.transaction_id
        receipt = h.TransactionGetReceiptQuery().set_transaction_id(tx_id).execute(self.client)
        return int(receipt.topic_sequence_number)

    def submit_hcs_message(self, topic_id: str, message: str) -> int:
        """Submit message to HCS topic using Hedera Agent Kit. Returns sequence number."""
        return self._run_sync(self.submit_hcs_message_async(topic_id, message))

    async def mint_couple_nft_async(self, collection_id: str, metadata: dict) -> int:
        params = {
            "token_id": collection_id,
            "uris": [json.dumps(metadata)],
        }
        res = await self.api.run("mint_non_fungible_token_tool", params)
        if res.error:
            raise ValueError(f"NFT mint failed: {res.error}")
        
        # Get serial number using TransactionGetReceiptQuery
        tx_id = res.raw.transaction_id
        receipt = h.TransactionGetReceiptQuery().set_transaction_id(tx_id).execute(self.client)
        return int(receipt.serial_numbers[0])

    def mint_couple_nft(self, collection_id: str, metadata: dict) -> int:
        """Mint a single NFT with metadata using Hedera Agent Kit. Returns serial number."""
        return self._run_sync(self.mint_couple_nft_async(collection_id, metadata))

    async def poll_inbound(self, account_id: str, since: str | None = None) -> list[dict]:
        """Poll mirror node for inbound transfers to `account_id`."""
        params: dict = {"account.id": account_id, "order": "desc", "limit": 50, "transactiontype": "CRYPTOTRANSFER"}
        if since:
            params["timestamp"] = f"gt:{since}"
        async with httpx.AsyncClient(timeout=10.0) as http:
            r = await http.get(f"{self.mirror_base}/transactions", params=params)
            r.raise_for_status()
            data = r.json()
        out = []
        for tx in data.get("transactions", []):
            memo = ""
            if tx.get("memo_base64"):
                try:
                    memo = base64.b64decode(tx["memo_base64"]).decode("utf-8")
                except Exception:
                    pass
            incoming = next(
                (t["amount"] for t in tx.get("transfers", []) if t["account"] == account_id and t["amount"] > 0),
                0,
            )
            if incoming <= 0:
                continue
            from_acc = next(
                (t["account"] for t in tx.get("transfers", []) if t["amount"] < 0),
                "",
            )
            out.append({
                "tx_id": tx["transaction_id"],
                "amount_hbar": incoming / 1e8,
                "from": from_acc,
                "memo": memo,
                "consensus_timestamp": tx["consensus_timestamp"],
            })
        return out
