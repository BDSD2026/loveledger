"""Pre-seed paid NPC players with full profiles so the show is demo-able zero-config.

Run after the backend has started at least once (DB schema created).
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

sys.path.insert(0, str(Path(__file__).resolve().parent.parent))
load_dotenv()

from backend.db import engine, init_db  # noqa: E402
from backend.models import Player  # noqa: E402
from sqlmodel import Session, select  # noqa: E402

init_db()

# 4 demo NPCs. Each gets a real Hedera account ID (the operator) so refunds
# loop back safely. The pairings should produce at least one match given the
# stub LLM's deterministic match rules.
NPCS = [
    {
        "display_name": "Asha",
        "gender": "woman",
        "interested_in": ["men", "non-binary"],
        "age_bucket": "25-29",
        "archetype": "hopeless_romantic",
        "interests": ["writes bad poetry", "owns a cat named Sappho", "cries at Pixar"],
        "dealbreaker": "people who say 'i'm not really a reader'",
        "pitch": "i'd plan a date around eclipse season and i won't apologize",
    },
    {
        "display_name": "Rohan",
        "gender": "man",
        "interested_in": ["women"],
        "age_bucket": "25-29",
        "archetype": "try_hard",
        "interests": ["MIT grad", "ran 4 marathons last year", "speaks 3 languages"],
        "dealbreaker": "passive-aggressive texting",
        "pitch": "i meal-prep on sundays and i have feelings about it",
    },
    {
        "display_name": "Kavi",
        "gender": "non-binary",
        "interested_in": ["any"],
        "age_bucket": "30-34",
        "archetype": "mysterious_stranger",
        "interests": ["has been to 30 countries", "won't tell you which", "owns one knife"],
        "dealbreaker": "people who post grocery hauls",
        "pitch": "i'll never tell you my favorite movie. that's the deal.",
    },
    {
        "display_name": "Mira",
        "gender": "woman",
        "interested_in": ["men", "women"],
        "age_bucket": "30-34",
        "archetype": "roaster",
        "interests": ["former debate kid", "thinks therapy is a scam", "drinks black coffee"],
        "dealbreaker": "people who use the word 'utilize'",
        "pitch": "i will absolutely insult you and you'll be into it",
    },
]


def main():
    real_account = os.environ["HEDERA_ACCOUNT_ID"]  # refunds loop back to operator
    with Session(engine) as s:
        existing = s.exec(select(Player)).all()
        if len(existing) >= len(NPCS):
            print(f"DB already has {len(existing)} players. Nothing seeded.")
            return
        for npc in NPCS:
            session_id = f"npc-{npc['display_name'].lower()}-{uuid.uuid4().hex[:6]}"
            p = Player(
                session_id=session_id,
                hedera_account_id=real_account,
                display_name=npc["display_name"],
                gender=npc["gender"],
                interested_in_json=json.dumps(npc["interested_in"]),
                age_bucket=npc["age_bucket"],
                archetype=npc["archetype"],
                interests_json=json.dumps(npc["interests"]),
                dealbreaker=npc["dealbreaker"],
                pitch=npc["pitch"],
                entry_fee_paid=True,
                entry_tx_id=f"seeded:{datetime.utcnow().isoformat()}",
            )
            s.add(p)
            print(f"  seeded {npc['display_name']} ({npc['archetype']}, {npc['gender']} → {','.join(npc['interested_in'])})")
        s.commit()
    print("\nNPCs ready. POST /show/start (or click the START button in the UI).")


if __name__ == "__main__":
    main()
