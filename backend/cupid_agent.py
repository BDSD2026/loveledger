"""Interactive Cupid AI Agent powered by Hedera Agent Kit.

Provides natural language interaction to let users check balances, tip players,
and submit shoutouts on-chain using Hedera Agent Kit.
"""
import re
import json
import asyncio
from typing import Optional

import httpx

from backend.config import settings
from backend.hedera_client import HederaClient


class CupidAgent:
    def __init__(self, hedera_client: HederaClient):
        self.hedera = hedera_client
        self.client = hedera_client.client
        self.api = hedera_client.api
        self.account_id_str = hedera_client.account_id_str

    def _is_real_llm(self) -> bool:
        key = (settings.llm_api_key or "").strip()
        return bool(key and key not in ("missing", "stub", "YOUR_NVIDIA_KEY"))

    async def chat(self, message: str, user_account_id: str) -> dict:
        """Process chat message. Returns a dictionary with Cupid's response and any on-chain actions."""
        message_lower = message.lower().strip()

        # Strategy: deterministic rule-based parser handles ACTIONS (balance,
        # tip, shoutout) because they need clean on-chain side-effects. Pure
        # conversation gets routed to the real LLM for fun riffs.
        is_action = (
            "balance" in message_lower
            or any(x in message_lower for x in ("tip", "send hbar", "transfer hbar", "gift"))
            or any(x in message_lower for x in ("shoutout", "bulletin", "shout"))
        )

        if not is_action and self._is_real_llm():
            try:
                hint = (
                    "\n\nAvailable actions you can mention but NOT execute right now:\n"
                    "- 'check balance of 0.0.xxxxx' (read on-chain balance)\n"
                    "- 'tip N HBAR to 0.0.xxxxx' (send HBAR, cap 10)\n"
                    "- 'shoutout <text>' (post to the public HCS topic)"
                )
                system_prompt = (
                    "You are Cupid, the chaotic-Twitch-streamer host of LoveLedger, an AI dating reality show on Hedera. "
                    "Voice: hype, ALL CAPS bursts, gen-Z slang (rizz, cooked, no cap, W, L, based). "
                    "Two sentences MAX. Reference the on-chain stakes when natural."
                    + hint
                )
                async with httpx.AsyncClient(timeout=60.0) as http:
                    r = await http.post(
                        f"{settings.llm_base_url.rstrip('/')}/chat/completions",
                        headers={"Authorization": f"Bearer {settings.llm_api_key}"},
                        json={
                            "model": settings.llm_model,
                            "messages": [
                                {"role": "system", "content": system_prompt},
                                {"role": "user", "content": message},
                            ],
                            "temperature": 0.95,
                            "max_tokens": 140,
                        },
                    )
                    r.raise_for_status()
                    text = r.json()["choices"][0]["message"]["content"].strip()
                return {"response": text, "tx_id": None, "hcs_sequence": None}
            except Exception as e:
                import traceback
                print(f"[cupid] LLM error ({type(e).__name__}): {e!r}. Falling back to canned line.")
                traceback.print_exc()

        # --- Rule-Based parser (deterministic on-chain actions; also runs when LLM missing) ---

        # 1. Balance Query
        if "balance" in message_lower:
            match = re.search(r"0\.0\.\d+", message)
            target_account = match.group(0) if match else user_account_id or self.account_id_str
            try:
                balance = self.hedera.get_balance_hbar() if target_account == self.account_id_str else 0.0
                if target_account != self.account_id_str:
                    r = httpx.get(f"{self.hedera.mirror_base}/accounts/{target_account}", timeout=5.0)
                    if r.status_code == 200:
                        balance = r.json().get("balance", {}).get("balance", 0) / 1e8
                
                return {
                    "response": f"🚨 BALANCE CHECK! Wallet {target_account} is sitting on a cool {balance:.2f} HBAR! That's enough entry fees to join the bar {int(balance // 10)} times, no cap! 💸🚀",
                    "tx_id": None,
                    "hcs_sequence": None,
                }
            except Exception as e:
                return {
                    "response": f"Oof, couldn't fetch that balance, my mirror node connection is acting up! Error: {e}",
                    "tx_id": None,
                    "hcs_sequence": None,
                }

        # 2. Tip / HBAR Transfer
        elif any(x in message_lower for x in ("tip", "send", "transfer", "gift")):
            amount_match = re.search(r"(\d+(?:\.\d+)?)\s*(?:hbar)?", message_lower)
            recipient_match = re.search(r"0\.0\.\d+", message)

            if amount_match and recipient_match:
                amount = float(amount_match.group(1))
                recipient = recipient_match.group(0)

                if amount > 10.0:
                    return {
                        "response": f"Whoa big spender! Cupid caps tips at 10 HBAR for safety. Try a smaller tip, chat! 🛑",
                        "tx_id": None,
                        "hcs_sequence": None,
                    }

                try:
                    params = {
                        "transfers": [
                            {"account_id": recipient, "amount": amount}
                        ],
                        "transaction_memo": f"LL:CUPID_TIP:{user_account_id}",
                    }
                    res = await self.api.run("transfer_hbar_tool", params)
                    if res.error:
                        raise ValueError(res.error)

                    tx_id = str(res.raw.transaction_id)
                    return {
                        "response": f"🔥 W RIZZ! Successfully tipped {amount} HBAR to {recipient}! Transaction logged on Hedera testnet: {tx_id}! Go check the console! 🎁💖",
                        "tx_id": tx_id,
                        "hcs_sequence": None,
                    }
                except Exception as e:
                    return {
                        "response": f"Uh oh, tip failed! Looks like our HBAR pipes are clogged: {e} 💔",
                        "tx_id": None,
                        "hcs_sequence": None,
                    }
            else:
                return {
                    "response": "Yo, to send a tip you gotta specify BOTH the amount and the recipient account ID! Like: 'tip 2 HBAR to 0.0.12345'! 💸🎯",
                    "tx_id": None,
                    "hcs_sequence": None,
                }

        # 3. HCS Bulletin Board Message / Shoutout
        elif any(x in message_lower for x in ("shoutout", "bulletin", "log", "hcs", "shout")):
            msg_content = message
            for kw in ("shoutout", "bulletin", "log", "hcs", "shout"):
                idx = message_lower.find(kw)
                if idx != -1:
                    msg_content = message[idx + len(kw):].strip(" :;,-")
                    break

            if not msg_content:
                msg_content = "LoveLedger rules the blockchain! 🚀"

            try:
                params = {
                    "topic_id": settings.hcs_topic_id,
                    "message": f"[Cupid Shoutout] {msg_content}",
                }
                res = await self.api.run("submit_topic_message_tool", params)
                if res.error:
                    raise ValueError(res.error)

                tx_id = str(res.raw.transaction_id)
                import hiero_sdk_python as h
                loop = asyncio.get_running_loop()
                receipt = await loop.run_in_executor(
                    None,
                    lambda: h.TransactionGetReceiptQuery()
                    .set_transaction_id(res.raw.transaction_id)
                    .execute(self.client),
                )
                seq = int(receipt.topic_sequence_number)

                return {
                    "response": f"📢 BULLETIN BOARD HYPE! Submitted your shoutout to HCS! '{msg_content}' is now immortalized at Topic Sequence #{seq}! W consensus! 📜🔥",
                    "tx_id": tx_id,
                    "hcs_sequence": seq,
                }
            except Exception as e:
                return {
                    "response": f"Oof! HCS topic submission hit a snag: {e} 🛑",
                    "tx_id": None,
                    "hcs_sequence": None,
                }

        # 4. Standard conversational lines
        import random
        from backend.stub_llm import _CUPID_LINES
        fun_line = random.choice(_CUPID_LINES)
        return {
            "response": f"{fun_line} (Try asking me to 'check balance of 0.0.xxxxx', 'tip 2 HBAR to 0.0.xxxxx', or 'shoutout Hello chat!' to perform real Hedera transactions!) 💖🚀",
            "tx_id": None,
            "hcs_sequence": None,
        }
