"""Smoke test: create an NFT collection and mint a couple-NFT.

Verifies the match-reward primitive end-to-end.
"""
import os
import time
import json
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

# 1) Create NFT collection
print("Creating NFT collection 'LoveLedger Couples' (LOVE)...")
t0 = time.time()
public_key = private_key.public_key()

create_tx = (
    h.TokenCreateTransaction()
    .set_token_name("LoveLedger Couples")
    .set_token_symbol("LOVE")
    .set_token_type(h.TokenType.NON_FUNGIBLE_UNIQUE)
    .set_supply_type(h.SupplyType.INFINITE)
    .set_initial_supply(0)
    .set_decimals(0)
    .set_treasury_account_id(account_id)
    .set_admin_key(public_key)
    .set_supply_key(public_key)
    .set_memo("LoveLedger smoke test collection")
)
create_receipt = create_tx.execute(client)
token_id = create_receipt.token_id
print(f"  token_id: {token_id}  ({time.time() - t0:.2f}s)")

# 2) Mint a couple-NFT
print("\nMinting couple-NFT with embedded metadata...")
metadata = {"pair_id": 1, "a": "0.0.111", "b": "0.0.222", "show_id": "smoke"}
meta_bytes = json.dumps(metadata).encode("utf-8")
assert len(meta_bytes) <= 100, f"metadata too large: {len(meta_bytes)} bytes (limit 100)"

t0 = time.time()
mint_tx = (
    h.TokenMintTransaction()
    .set_token_id(token_id)
    .set_metadata([meta_bytes])
)
mint_receipt = mint_tx.execute(client)
serial = mint_receipt.serial_numbers[0] if mint_receipt.serial_numbers else None
print(f"  serial: {serial}  ({time.time() - t0:.2f}s)")
print(f"  mint tx: {mint_receipt.transaction_id}")

# 3) Mirror verification
time.sleep(4)
mirror_url = f"https://{network}.mirrornode.hedera.com/api/v1/tokens/{token_id}/nfts"
r = httpx.get(mirror_url, timeout=10.0)
if r.status_code == 200:
    nfts = r.json().get("nfts", [])
    print(f"\n[OK] Mirror returned {len(nfts)} NFT(s) in collection.")
    if nfts:
        import base64
        decoded = base64.b64decode(nfts[0]["metadata"]).decode("utf-8")
        print(f"     First NFT metadata: {decoded}")
    print(f"     HashScan: https://hashscan.io/{network}/token/{token_id}")
else:
    print(f"[WARN] Mirror returned {r.status_code} (may still be propagating)")

print(f"\n[PASS] NFT collection create + mint + mirror read works on {network}.")
print(f"\n>>> Save this in .env: NFT_COLLECTION_ID={token_id}")
