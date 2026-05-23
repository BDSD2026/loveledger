"""Parse the structured vote output from an agent at end-of-show."""
import json
import re
from dataclasses import dataclass
from typing import Literal


VOTE_PROMPT_INSTRUCTIONS = """The 5 rounds are over. Reflect on your conversation partner.

Output ONLY this JSON object (no other text):
{"vote": "yes" | "no", "reason": "<one sentence>"}

Be honest. Vote "yes" only if you'd actually want to match."""


@dataclass
class Vote:
    vote: Literal["yes", "no"]
    reason: str


_JSON_RE = re.compile(r"\{[^{}]*\"vote\"[^{}]*\}", re.DOTALL)


def parse_vote(raw: str) -> Vote:
    match = _JSON_RE.search(raw)
    if not match:
        return Vote(vote="no", reason="(unparseable response)")
    try:
        data = json.loads(match.group(0))
        v = str(data.get("vote", "no")).lower().strip()
        if v not in ("yes", "no"):
            v = "no"
        reason = str(data.get("reason", "")).strip() or "(no reason given)"
        return Vote(vote=v, reason=reason)
    except json.JSONDecodeError:
        return Vote(vote="no", reason="(invalid JSON)")
