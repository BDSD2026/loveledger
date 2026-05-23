"""Pre-seed 4 paid NPC players + you, so you can hit 'start show' immediately.

Run this AFTER the backend has been started at least once (DB exists).
Usage:
    .venv/bin/python scripts/seed_demo.py
"""
import json
import sys
import uuid
import os
from pathlib import Path
from datetime import datetime
from dotenv import load_dotenv

# Make sure project root is on sys.path so we can import `backend.*`
sys.path.insert(0, str(Path(__file__).resolve().parent.parent))

load_dotenv()

from backend.db import engine, init_db  # noqa: E402
from backend.models import Player  # noqa: E402
from sqlmodel import Session, select  # noqa: E402

init_db()

# 4 fake-account NPCs (these accounts don't have to exist for the show to run,
# but if they don't, the on-chain refund_send call will fail for them.
# In the demo, set npc_account_id to your own real testnet account so refunds
# go somewhere valid.)
NPCS = [
    ("hopeless_romantic", ["writes bad poetry", "owns a cat named Sappho"]),
    ("roaster", ["former debate kid", "thinks therapy is a scam"]),
    ("mysterious_stranger", ["has been to 30 countries", "won't say which"]),
    ("try_hard", ["MIT grad", "ran 4 marathons", "speaks 3 languages"]),
]


def main():
    import os
    real_account = os.environ["HEDERA_ACCOUNT_ID"]  # send refunds to operator (safe self-loop for demo)
    with Session(engine) as s:
        existing = s.exec(select(Player)).all()
        if len(existing) >= 4:
            print(f"DB already has {len(existing)} players. Nothing seeded.")
            return
        for i, (arch, quirks) in enumerate(NPCS):
            session_id = f"npc-{i}-{uuid.uuid4().hex[:6]}"
            p = Player(
                session_id=session_id,
                hedera_account_id=real_account,  # refunds loop back to operator
                archetype=arch,
                quirks_json=json.dumps(quirks),
                entry_fee_paid=True,
                entry_tx_id=f"seeded:{datetime.utcnow().isoformat()}",
            )
            s.add(p)
            print(f"  seeded {arch} (session: {session_id})")
        s.commit()
    print("\n4 NPCs ready. Now hit POST /show/start (or click the START button in the UI).")


if __name__ == "__main__":
    main()
