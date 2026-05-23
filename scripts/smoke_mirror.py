"""Smoke test: read testnet account via Hedera mirror node REST API.

No SDK required. Confirms the account ID is valid and we can read on-chain state.
"""
import os
import sys
import httpx
from dotenv import load_dotenv

load_dotenv()

account_id = os.getenv("HEDERA_ACCOUNT_ID")
network = os.getenv("HEDERA_NETWORK", "testnet")

if not account_id:
    print("ERROR: HEDERA_ACCOUNT_ID not set in .env", file=sys.stderr)
    sys.exit(1)

url = f"https://{network}.mirrornode.hedera.com/api/v1/accounts/{account_id}"
print(f"GET {url}")

try:
    r = httpx.get(url, timeout=15.0)
    r.raise_for_status()
    data = r.json()
except httpx.HTTPStatusError as e:
    print(f"HTTP {e.response.status_code}: {e.response.text[:200]}", file=sys.stderr)
    sys.exit(2)
except Exception as e:
    print(f"Request failed: {e}", file=sys.stderr)
    sys.exit(3)

balance_tinybars = data.get("balance", {}).get("balance", 0)
balance_hbar = balance_tinybars / 1e8
evm_address = data.get("evm_address", "(none)")
created_ts = data.get("created_timestamp", "(unknown)")

print(f"\nAccount:          {data.get('account')}")
print(f"EVM address:      {evm_address}")
print(f"Balance:          {balance_hbar:,.2f} HBAR ({balance_tinybars:,} tinybars)")
print(f"Created:          {created_ts}")
print(f"Memo:             {data.get('memo', '')}")
print(f"Key type:         {data.get('key', {}).get('_type', '(unknown)')}")

expected_evm = os.getenv("HEDERA_EVM_ADDRESS", "").lower()
if expected_evm:
    actual = (evm_address or "").lower()
    if expected_evm == actual:
        print(f"\n[OK] EVM address matches the one in .env")
    else:
        print(f"\n[WARN] EVM address mismatch:")
        print(f"  .env says: {expected_evm}")
        print(f"  chain says: {actual}")

if balance_hbar <= 0:
    print("\n[FAIL] Account has no HBAR — get testnet funds from portal.hedera.com")
    sys.exit(4)

print(f"\n[PASS] Account is live and funded.")
