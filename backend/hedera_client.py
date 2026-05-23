"""Thin wrapper around hiero-sdk-python for all on-chain ops we need.

Note: this replaces the spec's reference to `hedera-agent-kit` Python.
`hiero-sdk-python` is the modern pure-Python SDK, verified working in
smoke tests against testnet for: HBAR transfer, HCS topic write, NFT mint,
mirror node read.
"""
import base64
import json
import httpx
import hiero_sdk_python as h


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

    @property
    def mirror_base(self) -> str:
        return f"https://{self.network}.mirrornode.hedera.com/api/v1"

    def get_balance_hbar(self) -> float:
        r = httpx.get(f"{self.mirror_base}/accounts/{self.account_id_str}", timeout=10.0)
        r.raise_for_status()
        return r.json().get("balance", {}).get("balance", 0) / 1e8

    def send_hbar(self, to_account_id: str, amount_hbar: float, memo: str = "") -> str:
        """Send HBAR from operator to `to_account_id`. Returns the transaction id."""
        to_id = h.AccountId.from_string(to_account_id)
        tx = (
            h.TransferTransaction()
            .add_hbar_transfer(self.account_id, h.Hbar(-amount_hbar))
            .add_hbar_transfer(to_id, h.Hbar(amount_hbar))
            .set_transaction_memo(memo[:100])
        )
        receipt = tx.execute(self.client)
        return str(receipt.transaction_id)

    def submit_hcs_message(self, topic_id: str, message: str) -> int:
        """Submit `message` to HCS topic. Returns the consensus sequence number."""
        tx = (
            h.TopicMessageSubmitTransaction()
            .set_topic_id(h.TopicId.from_string(topic_id))
            .set_message(message)
        )
        receipt = tx.execute(self.client)
        return int(receipt.topic_sequence_number)

    def mint_couple_nft(self, collection_id: str, metadata: dict) -> int:
        """Mint a single NFT with `metadata` JSON-serialized into the metadata bytes.
        Returns the serial number of the newly minted NFT."""
        meta_bytes = json.dumps(metadata).encode("utf-8")
        if len(meta_bytes) > 100:
            raise ValueError(f"NFT metadata too large: {len(meta_bytes)} bytes (limit 100)")
        tx = (
            h.TokenMintTransaction()
            .set_token_id(h.TokenId.from_string(collection_id))
            .set_metadata([meta_bytes])
        )
        receipt = tx.execute(self.client)
        return int(receipt.serial_numbers[0])

    async def poll_inbound(self, account_id: str, since: str | None = None) -> list[dict]:
        """Poll mirror node for inbound transfers to `account_id`.

        Returns a list of dicts:
            {tx_id, amount_hbar, from, memo, consensus_timestamp}
        """
        params: dict = {"account.id": account_id, "order": "desc", "limit": 50}
        if since:
            params["timestamp"] = f"gt:{since}"
        async with httpx.AsyncClient(timeout=10.0) as http:
            r = await http.get(
                f"{self.mirror_base}/accounts/{account_id}/transactions", params=params
            )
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
