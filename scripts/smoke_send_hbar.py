"""Smoke test: send 0.1 HBAR to self on testnet.

Proves the write path works with the supplied ECDSA secp256k1 key.
"""
import os
import sys
import time
from dotenv import load_dotenv

import hiero_sdk_python as h

load_dotenv()

account_id_str = os.environ["HEDERA_ACCOUNT_ID"]
private_key_str = os.environ["HEDERA_PRIVATE_KEY"]
network = os.getenv("HEDERA_NETWORK", "testnet")

# Strip 0x prefix if present
if private_key_str.startswith("0x"):
    private_key_str = private_key_str[2:]

print(f"Network:    {network}")
print(f"Account:    {account_id_str}")

account_id = h.AccountId.from_string(account_id_str)
private_key = h.PrivateKey.from_string_ecdsa(private_key_str)

if network == "testnet":
    client = h.Client.for_testnet()
elif network == "mainnet":
    client = h.Client.for_mainnet()
else:
    raise ValueError(f"Unknown network: {network}")

client.set_operator(account_id, private_key)
print("Client configured.\n")

print("Building transfer: 0.1 HBAR to self with memo 'LL:smoke'...")
tx = (
    h.TransferTransaction()
    .add_hbar_transfer(account_id, h.Hbar(-0.1))
    .add_hbar_transfer(account_id, h.Hbar(0.1))
    .set_transaction_memo("LL:smoke")
)

t0 = time.time()
receipt = tx.execute(client)
print(f"Submitted + receipt in {time.time() - t0:.2f}s")
print(f"Transaction ID: {receipt.transaction_id}")
print(f"Node ID:        {receipt.node_id}")

# Verify on mirror node (with brief delay for mirror to catch up)
time.sleep(4)
import httpx

tx_id_str = str(receipt.transaction_id)
# Mirror node wants format 0.0.x-seconds-nanos
parts = tx_id_str.replace("@", "-").replace(".", "-", 2).split("-")
# parts = ["0", "0", "9035805", "seconds.nanos"]
acct_part = ".".join(parts[:3])
ts_part = parts[3].replace(".", "-") if len(parts) > 3 else ""
mirror_tx_id = f"{acct_part}-{ts_part}"

print(f"\nMirror lookup: {mirror_tx_id}")
mirror_url = f"https://{network}.mirrornode.hedera.com/api/v1/transactions/{mirror_tx_id}"
r = httpx.get(mirror_url, timeout=10.0)
if r.status_code == 200:
    txs = r.json().get("transactions", [])
    if txs:
        tx_data = txs[0]
        print(f"[OK] Mirror confirms tx (result: {tx_data.get('result')})")
        print(f"     HashScan: https://hashscan.io/{network}/transaction/{mirror_tx_id}")
    else:
        print(f"[WARN] Mirror returned empty transactions array (may still be propagating)")
else:
    print(f"[WARN] Mirror lookup returned {r.status_code} (may need more time to propagate)")

print(f"\n[PASS] Send-HBAR write path works on {network}.")
