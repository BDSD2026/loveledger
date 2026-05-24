"""Show orchestrator: runs a pair through N rounds, then votes + settles."""
import json
from dataclasses import dataclass
from typing import Awaitable, Callable, Optional, Protocol
from backend.personas import build_agent_system_prompt, CUPID_HOST
from backend.voting import VOTE_PROMPT_INSTRUCTIONS, parse_vote


class _PlayerLike(Protocol):
    hedera_account_id: str
    archetype: str
    display_name: str
    gender: str
    interested_in_json: str
    age_bucket: str
    interests_json: str
    dealbreaker: str
    pitch: str


@dataclass
class PairResult:
    pair_id: int
    matched: bool
    vote_a: str
    vote_b: str
    nft_serial: Optional[int]
    refund_tx_a: Optional[str]
    refund_tx_b: Optional[str]


EventCallback = Callable[[dict], Awaitable[None]]


class ShowRunner:
    def __init__(
        self,
        llm,
        hedera,
        hcs_topic_id: str,
        nft_collection_id: str,
        refund_hbar: float = 5.0,
    ):
        self.llm = llm
        self.hedera = hedera
        self.topic = hcs_topic_id
        self.collection = nft_collection_id
        self.refund_hbar = refund_hbar

    async def _agent_turn(self, system_prompt: str, transcript: list[str]) -> str:
        messages = [{"role": "system", "content": system_prompt}]
        for line in transcript:
            messages.append({"role": "user", "content": line})
        try:
            return await self.llm.complete(messages, temperature=0.95, max_tokens=120)
        except Exception as e:
            print(f"[show] _agent_turn LLM failed: {e!r}; using fallback line")
            return "...(thinking)..."

    async def _vote(self, system_prompt: str, transcript: list[str]):
        messages = [{"role": "system", "content": system_prompt}]
        for line in transcript:
            messages.append({"role": "user", "content": line})
        messages.append({"role": "user", "content": VOTE_PROMPT_INSTRUCTIONS})
        try:
            raw = await self.llm.complete(messages, temperature=0.2, max_tokens=80)
        except Exception as e:
            print(f"[show] _vote LLM failed: {e!r}; defaulting to no")
            raw = '{"vote":"no","reason":"(llm timeout)"}'
        return parse_vote(raw)

    async def _cupid(self, recent_lines: list[str]) -> str:
        messages = [
            {"role": "system", "content": CUPID_HOST},
            {"role": "user", "content": "Latest exchange:\n" + "\n".join(recent_lines)},
        ]
        try:
            return await self.llm.complete(messages, temperature=1.0, max_tokens=80)
        except Exception as e:
            print(f"[show] _cupid LLM failed: {e!r}; using fallback hype line")
            return "OOOH SPICY EXCHANGE NO CAP"

    async def run_pair(
        self,
        *,
        show_id: int,
        pair_id: int,
        a: _PlayerLike,
        b: _PlayerLike,
        rounds: int,
        on_event: EventCallback,
    ) -> PairResult:
        def _build(p):
            return build_agent_system_prompt(
                p.archetype,
                display_name=getattr(p, "display_name", "Anonymous"),
                gender=getattr(p, "gender", "unspecified"),
                interested_in=json.loads(getattr(p, "interested_in_json", "[]") or "[]"),
                age_bucket=getattr(p, "age_bucket", "unspecified"),
                interests=json.loads(getattr(p, "interests_json", "[]") or "[]"),
                dealbreaker=getattr(p, "dealbreaker", "") or "",
                pitch=getattr(p, "pitch", "") or "",
            )

        sys_a = _build(a)
        sys_b = _build(b)

        await on_event({
            "type": "pair_intro",
            "pair_id": pair_id,
            "a": {
                "display_name": getattr(a, "display_name", "Player A"),
                "archetype": a.archetype,
                "gender": getattr(a, "gender", "unspecified"),
                "age_bucket": getattr(a, "age_bucket", "unspecified"),
                "pitch": getattr(a, "pitch", "") or "",
            },
            "b": {
                "display_name": getattr(b, "display_name", "Player B"),
                "archetype": b.archetype,
                "gender": getattr(b, "gender", "unspecified"),
                "age_bucket": getattr(b, "age_bucket", "unspecified"),
                "pitch": getattr(b, "pitch", "") or "",
            },
        })

        transcript_a = ["The bar opens. Make your opening line."]
        transcript_b: list[str] = []
        all_lines: list[str] = []

        for r in range(rounds):
            line_a = await self._agent_turn(sys_a, transcript_a)
            transcript_b.append(line_a)
            all_lines.append(f"A: {line_a}")
            await self.hedera.submit_hcs_message_async(
                self.topic,
                json.dumps({"pair": pair_id, "speaker": "a", "round": r + 1, "text": line_a}),
            )
            await on_event({"type": "line", "pair_id": pair_id, "speaker": "a", "text": line_a, "round": r + 1})

            line_b = await self._agent_turn(sys_b, transcript_b)
            transcript_a.append(line_b)
            all_lines.append(f"B: {line_b}")
            await self.hedera.submit_hcs_message_async(
                self.topic,
                json.dumps({"pair": pair_id, "speaker": "b", "round": r + 1, "text": line_b}),
            )
            await on_event({"type": "line", "pair_id": pair_id, "speaker": "b", "text": line_b, "round": r + 1})

            cupid_line = await self._cupid(all_lines[-2:])
            await on_event({"type": "cupid", "pair_id": pair_id, "text": cupid_line, "round": r + 1})

        va = await self._vote(sys_a, transcript_a)
        await on_event({"type": "vote", "pair_id": pair_id, "speaker": "a", "vote": va.vote, "reason": va.reason})
        vb = await self._vote(sys_b, transcript_b)
        await on_event({"type": "vote", "pair_id": pair_id, "speaker": "b", "vote": vb.vote, "reason": vb.reason})
        matched = va.vote == "yes" and vb.vote == "yes"

        nft_serial = None
        refund_a = None
        refund_b = None
        if matched:
            nft_serial = await self.hedera.mint_couple_nft_async(
                self.collection,
                {"pair": pair_id, "a": a.hedera_account_id, "b": b.hedera_account_id},
            )
            refund_a = await self.hedera.send_hbar_async(a.hedera_account_id, self.refund_hbar, f"LL refund pair {pair_id}")
            refund_b = await self.hedera.send_hbar_async(b.hedera_account_id, self.refund_hbar, f"LL refund pair {pair_id}")

        await on_event({
            "type": "settle",
            "pair_id": pair_id,
            "matched": matched,
            "vote_a": va.vote,
            "vote_b": vb.vote,
            "nft_serial": nft_serial,
            "refund_a": refund_a,
            "refund_b": refund_b,
        })

        return PairResult(
            pair_id=pair_id,
            matched=matched,
            vote_a=va.vote,
            vote_b=vb.vote,
            nft_serial=nft_serial,
            refund_tx_a=refund_a,
            refund_tx_b=refund_b,
        )
