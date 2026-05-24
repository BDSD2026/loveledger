import os
import pytest

# Provide safe defaults so backend.config doesn't fail to load during tests
os.environ.setdefault("HEDERA_ACCOUNT_ID", "0.0.0")
os.environ.setdefault("HEDERA_PRIVATE_KEY", "0x" + "0" * 64)
os.environ.setdefault("HCS_TOPIC_ID", "0.0.0")
os.environ.setdefault("NFT_COLLECTION_ID", "0.0.0")
os.environ.setdefault("LLM_API_KEY", "stub")
