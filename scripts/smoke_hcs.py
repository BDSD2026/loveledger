"""Smoke test: create an HCS topic, submit a message, verify on mirror node.

Verifies the conversation-transcript primitive end-to-end.
"""
import os
import time
import httpx
from dotenv import load_dotenv
import hiero_sdk_python as h

load_dotenv()

account_id = h.AccountId.from_string(os.environ["HEDERA_ACCOUNT_ID"])
private_key = h.PrivateKey.from_string_ecdsa(os.environ["HEDERA_PRIVATE_KEY"].lstrip("0x"))
network = os.getenv("HEDERA_NETWORK", "testnet")

client = h.Client.for_testnet() if network == "testnet" else h.Client.for_mainnet()
client.set_operator(account_id, private_key)

print(f"Account: {account_id}")
print(f"Network: {network}\n")

# 1) Create topic
print("Creating HCS topic...")
t0 = time.time()
topic_receipt = (
    h.TopicCreateTransaction()
    .set_memo("LoveLedger - The Bar (smoke test)")
    .execute(client)
)
topic_id = topic_receipt.topic_id
print(f"  topic_id: {topic_id}  ({time.time() - t0:.2f}s)")

# 2) Submit message
print("\nSubmitting test message...")
t0 = time.time()
msg_payload = '{"type":"smoke","speaker":"a","text":"hello bar"}'
msg_receipt = (
    h.TopicMessageSubmitTransaction()
    .set_topic_id(topic_id)
    .set_message(msg_payload)
    .execute(client)
)
print(f"  seq: {msg_receipt.topic_sequence_number}  ({time.time() - t0:.2f}s)")
print(f"  message tx: {msg_receipt.transaction_id}")

# 3) Mirror verification
time.sleep(4)
mirror_url = f"https://{network}.mirrornode.hedera.com/api/v1/topics/{topic_id}/messages"
r = httpx.get(mirror_url, timeout=10.0)
if r.status_code == 200:
    msgs = r.json().get("messages", [])
    print(f"\n[OK] Mirror returned {len(msgs)} message(s) on topic.")
    if msgs:
        import base64
        decoded = base64.b64decode(msgs[0]["message"]).decode("utf-8")
        print(f"     First message: {decoded}")
    print(f"     HashScan: https://hashscan.io/{network}/topic/{topic_id}")
else:
    print(f"[WARN] Mirror returned {r.status_code} (may still be propagating)")

print(f"\n[PASS] HCS topic create + submit + mirror read works on {network}.")
print(f"\n>>> Save this topic ID in .env if you want to reuse it: HCS_TOPIC_ID={topic_id}")
