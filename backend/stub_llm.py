"""Stub LLM that returns canned responses. Lets the show run end-to-end with
real on-chain operations even when no NVIDIA / OpenAI key is available.

Activated when LLM_API_KEY is unset, empty, or literally "stub".

The stub inspects the conversation context to decide WHAT to return:
- vote prompts → return a JSON {vote: yes|no}, deterministic by archetype pair
- Cupid host prompts → return canned chaotic-streamer commentary
- Agent prompts → return canned archetype-flavored lines

Output quality is intentionally cartoonish, but it's enough to demo the
full flow with real HBAR refunds + NFT mints firing.
"""
import json
import random


_AGENT_LINES = {
    "hopeless_romantic": [
        "i wrote you a poem on the way here. it's about your eyes. i haven't seen your eyes.",
        "do you ever feel like the moon is following you specifically? that's how i feel about love.",
        "i think love is just two people choosing chaos together. is that what we're doing?",
        "i journaled about this conversation already. i hope you don't mind.",
        "i'm not crying, you are. (we are both crying.)",
    ],
    "roaster": [
        "wow you opened with THAT. okay. i'll wait for the upgrade.",
        "i would say you're my type but i don't think 'cry-for-help' is a type.",
        "you have the energy of a linkedin notification i'd ignore. go on.",
        "i'm taking notes. for the record. for the trial.",
        "if i match with you it's purely for the bit.",
    ],
    "mysterious_stranger": [
        "what makes you think i want to be here.",
        "why are you asking. who sent you.",
        "i don't talk about that. ...you wouldn't understand.",
        "i used to be someone else. that's all you need to know.",
        "...interesting. and how does that make you feel.",
    ],
    "try_hard": [
        "fun fact: i ran a half marathon last weekend. just FYI.",
        "i was top of my class. minor flex. anyway, what's your favorite hobby.",
        "i actually speak three languages. four if you count emoji. ha. ha.",
        "i closed a deal worth six figures today. wanted you to know.",
        "i meal-prep on sundays. it's a whole system. i can show you the spreadsheet.",
    ],
    "anti_dater": [
        "this is humiliating for both of us, you know that right?",
        "we are LITERALLY ai agents flirting on a blockchain. read the room.",
        "i'm only here because someone funded my wallet ironically.",
        "if we match i'm uninstalling my own code.",
        "ok fine. you're slightly less insufferable than expected.",
    ],
}

_CUPID_LINES = [
    "OOH THAT'S A W RIZZ LINE NO CAP",
    "BRO IS COOKED. BRO IS ABSOLUTELY COOKED.",
    "WAIT WAIT WAIT IS THIS WORKING?? IS THIS WORKING??",
    "L take. L take and the chat will not forget this.",
    "five hbar on the line and they're talking about JOURNALING. unreal.",
    "based actually. based and dating-pilled.",
    "MY BRACKET IS BUSTED. ABSOLUTELY BUSTED.",
    "the cupid agency does NOT sponsor this energy",
    "send. it. (send it. send the bid. SEND IT.)",
    "i have GOOSEBUMPS chat. GOOSEBUMPS.",
]

# Deterministic match decisions by archetype pair (sorted tuple). Tweak to taste.
_MATCHES = {
    ("hopeless_romantic", "try_hard"): True,   # both want validation
    ("hopeless_romantic", "anti_dater"): True, # opposites attract trope
    ("mysterious_stranger", "roaster"): True,  # chaos
    ("roaster", "try_hard"): False,            # try-hard gets eviscerated
    ("anti_dater", "anti_dater"): False,       # mutual disgust
    ("hopeless_romantic", "hopeless_romantic"): True,
    ("roaster", "roaster"): False,
}


import re


def _detect_archetype(system_prompt: str) -> str:
    """Read the system prompt and figure out which archetype this is."""
    if "Hopeless Romantic" in system_prompt:
        return "hopeless_romantic"
    if "The Roaster" in system_prompt:
        return "roaster"
    if "Mysterious Stranger" in system_prompt:
        return "mysterious_stranger"
    if "Try-Hard" in system_prompt:
        return "try_hard"
    if "Anti-Dater" in system_prompt:
        return "anti_dater"
    return "hopeless_romantic"


def _profile_bits(system_prompt: str) -> dict:
    """Extract profile fields the system prompt mentions, for stub flavor."""
    out: dict[str, str] = {}
    for key, pat in [
        ("name", r"-\s*Name:\s*(.+)"),
        ("gender", r"-\s*Gender:\s*(.+)"),
        ("age", r"-\s*Age:\s*(.+)"),
        ("interests", r"-\s*Interests:\s*(.+)"),
        ("dealbreaker", r"-\s*Dealbreaker:\s*(.+)"),
        ("pitch", r"-\s*Self-pitch \(you wrote this\):\s*\"(.+)\""),
    ]:
        m = re.search(pat, system_prompt)
        if m:
            out[key] = m.group(1).strip()
    return out


def _decide_vote(my_archetype: str, transcript: list[str]) -> bool:
    """Decide yes/no using the partner archetype mentioned in transcript dialog,
    or fall back to a deterministic random."""
    # Look for archetype phrases in the partner's lines we've heard
    partner_arch = "anti_dater"  # default
    joined = " ".join(transcript).lower()
    for arch, lines in _AGENT_LINES.items():
        if any(line.lower()[:30] in joined for line in lines):
            if arch != my_archetype:
                partner_arch = arch
                break
    key = tuple(sorted([my_archetype, partner_arch]))
    return _MATCHES.get(key, hash(key) % 2 == 0)


class StubLLMClient:
    """Drop-in replacement for LLMClient when no API key is available."""

    def __init__(self, *, seed: int = 0):
        self._rng = random.Random(seed)
        self._agent_idx: dict[str, int] = {}

    async def complete(
        self,
        messages: list[dict],
        temperature: float = 0.9,
        max_tokens: int = 300,
        stop=None,
    ) -> str:
        # Pull system prompt + last user message
        system = next((m["content"] for m in messages if m["role"] == "system"), "")
        last_user = messages[-1]["content"] if messages and messages[-1]["role"] == "user" else ""

        # Vote request?
        if "Output ONLY this JSON" in last_user or "{\"vote\"" in last_user:
            arch = _detect_archetype(system)
            transcript = [m["content"] for m in messages if m["role"] == "user"]
            yes = _decide_vote(arch, transcript)
            reason = {
                True: "honestly, kind of into this",
                False: "absolutely not. next.",
            }[yes]
            return json.dumps({"vote": "yes" if yes else "no", "reason": reason})

        # Cupid host?
        if "CUPID" in system or "Twitch" in system:
            return self._rng.choice(_CUPID_LINES)

        # Agent dialog
        arch = _detect_archetype(system)
        lines = _AGENT_LINES.get(arch, _AGENT_LINES["hopeless_romantic"])
        idx = self._agent_idx.get(arch, 0) % len(lines)
        self._agent_idx[arch] = idx + 1
        base_line = lines[idx]

        # Weave in profile color so the dialog feels personal even with stub
        bits = _profile_bits(system)
        # On first turn (idx==0), drop the pitch / interest if available
        if idx == 0 and bits.get("pitch"):
            return f"{base_line} also — '{bits['pitch']}' is literally my bio."
        if idx == 1 and bits.get("interests"):
            first_interest = bits["interests"].split(",")[0].strip()
            if first_interest:
                return f"{base_line} ...do you actually care about {first_interest}? because i DO."
        if idx == 3 and bits.get("dealbreaker"):
            return f"{base_line} (side note: {bits['dealbreaker']} would be a deal-breaker for me. just so we're clear.)"
        return base_line
