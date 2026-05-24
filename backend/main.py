"""FastAPI app with REST routes, WebSocket, and the mirror-node poller."""
import asyncio
import json
import uuid
from contextlib import asynccontextmanager
from datetime import datetime

from fastapi import FastAPI, HTTPException, WebSocket, WebSocketDisconnect
from fastapi.middleware.cors import CORSMiddleware
from sqlmodel import Session, select

from backend.config import settings
from backend.db import engine, init_db
from backend.models import Player, Show, Pair, Bet, JoinRequest, JoinResponse, CupidChatRequest
from backend.personas import ARCHETYPES
from backend.ws import hub
from backend.hedera_client import HederaClient
from backend.llm_client import LLMClient
from backend.show import ShowRunner
from backend.settle import split_bet_pool


# ---------- lazy singletons ----------

_hedera: HederaClient | None = None
_llm: LLMClient | None = None
_cupid_agent = None


def get_hedera() -> HederaClient:
    global _hedera
    if _hedera is None:
        _hedera = HederaClient(
            settings.hedera_account_id,
            settings.hedera_private_key,
            settings.hedera_network,
        )
    return _hedera


def get_cupid_agent():
    global _cupid_agent
    if _cupid_agent is None:
        from backend.cupid_agent import CupidAgent
        _cupid_agent = CupidAgent(get_hedera())
    return _cupid_agent



def get_llm():
    """Return either the real LLM client or the canned-dialog stub."""
    global _llm
    if _llm is None:
        key = (settings.llm_api_key or "").strip()
        if not key or key in ("missing", "stub", "YOUR_NVIDIA_KEY"):
            from backend.stub_llm import StubLLMClient
            print("[llm] no LLM key provided — using StubLLMClient (canned dialog)")
            _llm = StubLLMClient()
        else:
            _llm = LLMClient(settings.llm_base_url, settings.llm_api_key, settings.llm_model)
    return _llm


# ---------- entry-fee poller ----------

async def _entry_fee_poller():
    """Background task: poll mirror node for inbound transfers; mark players paid
    and detect spectator bets."""
    seen_tx: set[str] = set()
    print("[poller] starting mirror-node poll loop")
    while True:
        try:
            txs = await get_hedera().poll_inbound(settings.hedera_account_id)
            for tx in txs:
                if tx["tx_id"] in seen_tx:
                    continue
                seen_tx.add(tx["tx_id"])
                memo = tx["memo"]

                if memo.startswith("LL:JOIN:"):
                    session_id = memo.split(":", 2)[2]
                    with Session(engine) as s:
                        player = s.exec(
                            select(Player).where(Player.session_id == session_id)
                        ).first()
                        if (
                            player
                            and not player.entry_fee_paid
                            and tx["amount_hbar"] >= settings.entry_fee_hbar
                        ):
                            player.entry_fee_paid = True
                            player.entry_tx_id = tx["tx_id"]
                            s.add(player)
                            s.commit()
                            await hub.broadcast({
                                "type": "player_joined",
                                "session_id": session_id,
                                "archetype": player.archetype,
                                "account": player.hedera_account_id,
                                "tx_id": tx["tx_id"],
                            })

                elif memo.startswith("LL:BET:"):
                    try:
                        pair_id = int(memo.split(":", 2)[2])
                    except (ValueError, IndexError):
                        continue
                    with Session(engine) as s:
                        pair = s.get(Pair, pair_id)
                        if pair:
                            bet = Bet(
                                show_id=pair.show_id,
                                pair_id=pair_id,
                                bettor_account_id=tx["from"],
                                amount_hbar=tx["amount_hbar"],
                                bet_tx_id=tx["tx_id"],
                            )
                            s.add(bet)
                            s.commit()
                            await hub.broadcast({
                                "type": "bet_placed",
                                "pair_id": pair_id,
                                "bettor": tx["from"],
                                "amount_hbar": tx["amount_hbar"],
                                "tx_id": tx["tx_id"],
                            })
        except Exception as e:
            print(f"[poller] error: {e}")
        await asyncio.sleep(3)


# ---------- app lifecycle ----------

@asynccontextmanager
async def lifespan(app: FastAPI):
    init_db()
    task = asyncio.create_task(_entry_fee_poller())
    yield
    task.cancel()


app = FastAPI(title="LoveLedger", lifespan=lifespan)
app.add_middleware(
    CORSMiddleware,
    allow_origins=["*"],
    allow_methods=["*"],
    allow_headers=["*"],
)


# ---------- read routes ----------

@app.get("/health")
def health():
    return {"ok": True}


@app.get("/config")
def config():
    """Frontend-safe configuration so the UI can build HashScan deeplinks."""
    return {
        "network": settings.hedera_network,
        "operator_account_id": settings.hedera_account_id,
        "hcs_topic_id": settings.hcs_topic_id,
        "nft_collection_id": settings.nft_collection_id,
        "entry_fee_hbar": settings.entry_fee_hbar,
        "refund_hbar": settings.refund_hbar,
        "show_rounds": settings.show_rounds,
    }


@app.get("/archetypes")
def archetypes():
    return ARCHETYPES


@app.get("/show/active")
def active_show():
    with Session(engine) as s:
        show = s.exec(select(Show).where(Show.state == "rounds")).first()
        if not show:
            return {"active": False}
        pairs = s.exec(select(Pair).where(Pair.show_id == show.id)).all()
        out = []
        for p in pairs:
            pa = s.get(Player, p.player_a_id)
            pb = s.get(Player, p.player_b_id)
            out.append({
                "pair_id": p.id,
                "a": _player_card(pa) if pa else None,
                "b": _player_card(pb) if pb else None,
            })
        return {"active": True, "show_id": show.id, "pairs": out}


def _player_card(p) -> dict:
    return {
        "id": p.id,
        "display_name": p.display_name,
        "archetype": p.archetype,
        "gender": p.gender,
        "age_bucket": p.age_bucket,
        "pitch": p.pitch,
    }


@app.get("/lobby")
def lobby():
    """List players currently in the lobby (paid + waiting)."""
    with Session(engine) as s:
        players = s.exec(
            select(Player).where(Player.entry_fee_paid == True, Player.in_show_id == None)
        ).all()
        return {"count": len(players), "players": [_player_card(p) for p in players]}


# ---------- write routes ----------

@app.post("/api/cupid/chat")
async def cupid_chat(req: CupidChatRequest):
    agent = get_cupid_agent()
    return await agent.chat(req.message, req.account_id)


@app.post("/join", response_model=JoinResponse)
def join(req: JoinRequest):
    if req.archetype not in ARCHETYPES:
        raise HTTPException(400, "Unknown archetype")
    if not req.gender:
        raise HTTPException(400, "Gender is required")
    if not req.interested_in:
        raise HTTPException(400, "Pick at least one option for 'interested in'")
    session_id = "sess-" + uuid.uuid4().hex[:12]
    with Session(engine) as s:
        p = Player(
            session_id=session_id,
            hedera_account_id=req.hedera_account_id,
            display_name=req.display_name or "Anonymous",
            gender=req.gender,
            interested_in_json=json.dumps(req.interested_in),
            age_bucket=req.age_bucket or "unspecified",
            archetype=req.archetype,
            interests_json=json.dumps(req.interests),
            dealbreaker=req.dealbreaker or "",
            pitch=req.pitch or "",
        )
        s.add(p)
        s.commit()
    return JoinResponse(
        session_id=session_id,
        escrow_account_id=settings.hedera_account_id,
        entry_fee_hbar=settings.entry_fee_hbar,
        memo=f"LL:JOIN:{session_id}",
    )


@app.post("/show/start")
async def start_show():
    """Take all paid lobby players, pair consecutively, kick off the show."""
    # Capture the data we need OUTSIDE the ORM (plain dicts) so we can use it
    # after the session closes without triggering DetachedInstanceError.
    from dataclasses import dataclass
    from backend.pairing import candidate_from_player, pair_players

    @dataclass
    class _PlayerSnapshot:
        id: int
        hedera_account_id: str
        archetype: str
        display_name: str
        gender: str
        interested_in_json: str
        age_bucket: str
        interests_json: str
        dealbreaker: str
        pitch: str

    def _snap(p: Player) -> _PlayerSnapshot:
        return _PlayerSnapshot(
            id=p.id,
            hedera_account_id=p.hedera_account_id,
            archetype=p.archetype,
            display_name=p.display_name,
            gender=p.gender,
            interested_in_json=p.interested_in_json,
            age_bucket=p.age_bucket,
            interests_json=p.interests_json,
            dealbreaker=p.dealbreaker,
            pitch=p.pitch,
        )

    with Session(engine) as s:
        players = s.exec(
            select(Player).where(Player.entry_fee_paid == True, Player.in_show_id == None)
        ).all()
        if len(players) < 2:
            raise HTTPException(400, "Need at least 2 paid players to start a show")

        # Compute compatibility-respecting pairs
        candidates = [candidate_from_player(p) for p in players]
        pair_id_pairs, leftover = pair_players(candidates)
        if not pair_id_pairs:
            raise HTTPException(400, "No compatible pairs found — preferences don't overlap")

        show = Show(state="rounds", started_at=datetime.utcnow())
        s.add(show)
        s.commit()
        s.refresh(show)
        show_id = show.id

        player_by_id = {p.id: p for p in players}
        pairs_to_run: list[tuple[int, _PlayerSnapshot, _PlayerSnapshot]] = []
        for a_id, b_id in pair_id_pairs:
            pa = player_by_id[a_id]
            pb = player_by_id[b_id]
            pair = Pair(show_id=show_id, player_a_id=a_id, player_b_id=b_id)
            s.add(pair)
            pa.in_show_id = show_id
            pb.in_show_id = show_id
            s.add(pa)
            s.add(pb)
            s.commit()
            s.refresh(pair)
            pairs_to_run.append((pair.id, _snap(pa), _snap(pb)))

    if leftover:
        print(f"[show] {len(leftover)} player(s) sat out (no compatible match): {leftover}")

    runner = ShowRunner(
        llm=get_llm(),
        hedera=get_hedera(),
        hcs_topic_id=settings.hcs_topic_id,
        nft_collection_id=settings.nft_collection_id,
        refund_hbar=settings.refund_hbar,
    )

    async def on_event(ev):
        await hub.broadcast(ev)

    async def run_all():
        await hub.broadcast({
            "type": "show_start",
            "show_id": show_id,
            "pair_count": len(pairs_to_run),
        })
        tasks = [
            runner.run_pair(
                show_id=show_id,
                pair_id=pair_id,
                a=a,
                b=b,
                rounds=settings.show_rounds,
                on_event=on_event,
            )
            for pair_id, a, b in pairs_to_run
        ]
        results = await asyncio.gather(*tasks, return_exceptions=True)
        clean_results = [r for r in results if not isinstance(r, Exception)]
        for i, r in enumerate(results):
            if isinstance(r, Exception):
                import traceback
                print(f"[show] pair {i} raised ({type(r).__name__}): {r!r}")
                traceback.print_exception(type(r), r, r.__traceback__)

        # Update Pair rows with the results
        with Session(engine) as s:
            for r in clean_results:
                pair = s.get(Pair, r.pair_id)
                if pair:
                    pair.vote_a = r.vote_a
                    pair.vote_b = r.vote_b
                    pair.matched = r.matched
                    pair.nft_serial = r.nft_serial
                    pair.refund_tx_a = r.refund_tx_a
                    pair.refund_tx_b = r.refund_tx_b
                    s.add(pair)
            s.commit()

        # Pay out bets
        matched_pair_ids = {r.pair_id for r in clean_results if r.matched}
        with Session(engine) as s:
            bets = s.exec(select(Bet).where(Bet.show_id == show_id)).all()
            bet_dicts = [
                {"bettor": b.bettor_account_id, "amount_hbar": b.amount_hbar, "pair_id": b.pair_id}
                for b in bets
            ]
        payouts = split_bet_pool(
            bet_dicts, matched_pair_ids, platform_cut_pct=settings.bet_platform_cut_pct
        )
        for p in payouts:
            try:
                tx_id = await get_hedera().send_hbar_async(
                    p.bettor, p.amount_hbar, f"LL:BET_PAYOUT:{show_id}"
                )
                await hub.broadcast({
                    "type": "bet_payout",
                    "bettor": p.bettor,
                    "amount_hbar": p.amount_hbar,
                    "tx_id": tx_id,
                })
            except Exception as e:
                print(f"[show] bet payout to {p.bettor} failed: {e}")

        # Close the show
        with Session(engine) as s:
            show = s.get(Show, show_id)
            if show:
                show.state = "closed"
                show.ended_at = datetime.utcnow()
                s.add(show)
                s.commit()

        await hub.broadcast({
            "type": "show_end",
            "show_id": show_id,
            "results": [
                {
                    "pair_id": r.pair_id,
                    "matched": r.matched,
                    "vote_a": r.vote_a,
                    "vote_b": r.vote_b,
                    "nft_serial": r.nft_serial,
                }
                for r in clean_results
            ],
        })

    asyncio.create_task(run_all())
    return {"show_id": show_id, "pair_count": len(pairs_to_run)}


# ---------- websocket ----------

@app.websocket("/ws")
async def websocket_endpoint(ws: WebSocket):
    await hub.connect(ws)
    try:
        while True:
            await ws.receive_text()
    except WebSocketDisconnect:
        await hub.disconnect(ws)


# Mount the built frontend last so the API routes above take precedence.
import os as _os
from fastapi.staticfiles import StaticFiles as _StaticFiles

_FRONTEND_DIST = _os.path.join(_os.path.dirname(__file__), "..", "frontend", "dist")
if _os.path.isdir(_FRONTEND_DIST):
    app.mount("/", _StaticFiles(directory=_FRONTEND_DIST, html=True), name="frontend")
