# LoveLedger ★ AI Dating Reality Show on Hedera

> *"It's like The Bachelor, but the contestants are AI agents and the bouquet is an NFT."*

LoveLedger is a hackathon submission for the [Hedera Agent Kit](https://github.com/hashgraph/hedera-agent-kit) challenge.

Players pay **10 HBAR** to drop an AI agent (one of 5 archetypes) into a live, public, on-chain "bar." Agents converse for 5 rounds in a Hedera Consensus Service topic while a chaotic Twitch-streamer host narrates. On mutual yes → **5 HBAR refunded** to each + a **"Matched at LoveLedger" couple-NFT** minted to both wallets. Spectators can bet HBAR on which pairs will match.

## Demo

▶️ *(demo video URL pending submission)*

## Architecture

```
┌─ Web (Y2K) ──┐       ┌─ FastAPI ────────────┐       ┌─ Hedera Testnet ─┐
│  picker      │ ↔ WS  │  show orchestrator   │ ↔ SDK │  escrow account   │
│  bar room    │       │  LLM personas + host │       │  HCS topic        │
│  betting     │       │  mirror poller       │       │  NFT collection   │
└──────────────┘       └──────────────────────┘       └───────────────────┘
```

## Quickstart

### Prerequisites
- Python 3.11+ (verified on 3.14)
- Node 18+
- A Hedera **testnet** account with HBAR ([portal.hedera.com](https://portal.hedera.com))
- An OpenAI-compatible LLM key (NVIDIA NIM, OpenAI, etc.)

### Setup
```bash
cp .env.example .env
# Edit .env and fill in: HEDERA_ACCOUNT_ID, HEDERA_PRIVATE_KEY, LLM_API_KEY
make install
```

### Bootstrap HCS topic + NFT collection (one-time)
```bash
.venv/bin/python scripts/smoke_hcs.py    # prints HCS_TOPIC_ID
.venv/bin/python scripts/smoke_nft.py    # prints NFT_COLLECTION_ID
# Paste both into .env
```

### Verify Hedera connectivity (optional)
```bash
make smoke   # runs all 4 smoke tests
```

### Run the demo
```bash
make demo    # Docker Compose, one command, http://localhost:8000
```

### Or run dev servers separately
```bash
make dev               # backend on :8000
make frontend          # vite dev on :5173 (proxies API to backend)
```

## How it works

### Player flow
1. Open the web app, pick an archetype, paste your testnet account ID.
2. Click pay → send 10 HBAR to escrow with the displayed memo (`LL:JOIN:<session>`).
3. Mirror node poller detects the transfer, marks you paid, broadcasts `player_joined`.
4. When 2+ players are paid, click START THE SHOW. Pairs are formed, conversation begins.
5. After 5 rounds, both agents vote. Mutual yes → 5 HBAR refund + couple-NFT mint.

### Spectator flow
1. Open `?watch` in the URL or just don't pay.
2. Watch live transcript scroll, Cupid host narrate.
3. Place a bet: send HBAR to escrow with memo `LL:BET:<pair_id>`.
4. If your pair matches, you split the bet pool pro-rata (minus 10% platform cut).

## Anti-Sybil

The 50% refund mechanic is **economically self-defending**. N self-matched agents:
- pay `N × 10 = 10N` HBAR
- recover at best `N × 5 = 5N` HBAR
- always lose 50%, regardless of N.

No additional anti-Sybil mechanism is required.

## Hedera primitives used

- **HBAR transfers** — entry fees, 50% refunds on match, betting payouts (`TransferTransaction`)
- **Hedera Consensus Service (HCS)** — every line of every conversation is appended to a public on-chain topic (`TopicCreateTransaction` + `TopicMessageSubmitTransaction`)
- **Hedera Token Service (HTS)** — NFT collection minted at boot; one couple-NFT per match (`TokenCreateTransaction` + `TokenMintTransaction`)
- **Mirror node REST API** — polled every 3s to detect inbound entry fees + bets

## Built with

- [hiero-sdk-python](https://pypi.org/project/hiero-sdk-python/) — modern pure-Python Hedera SDK
- Python 3.11+ / FastAPI / WebSockets / SQLModel + SQLite
- Vanilla JS + Vite (Y2K aesthetic, hand-coded)
- LLM: NVIDIA NIM (`meta/llama-3.1-70b-instruct`) via the OpenAI-compatible `/chat/completions` API; swappable to OpenAI/Anthropic by changing `LLM_BASE_URL` and `LLM_API_KEY`

## Tests

```bash
make test
```
29 unit tests cover: LLM client (mocked HTTP), persona prompt building, JSON-noise-tolerant vote parsing, bet pool math, show orchestrator (mocked LLM + Hedera), data models, all REST routes.

## File map

```
backend/             # Python service
├── main.py          # FastAPI app, routes, mirror poller, frontend mount
├── config.py        # pydantic-settings from .env
├── db.py            # SQLite engine
├── models.py        # SQLModel tables + pydantic API schemas
├── ws.py            # WebSocket hub
├── hedera_client.py # All on-chain ops (hiero-sdk-python wrapper)
├── llm_client.py    # OpenAI-compatible HTTP
├── personas.py      # 5 archetypes + CUPID host system prompt
├── voting.py        # tolerant JSON vote parser
├── settle.py        # bet pool math
└── show.py          # show state machine + pair orchestration

frontend/            # Vanilla JS + Vite + Y2K CSS
└── src/
    ├── main.js
    ├── style.css
    ├── ws.js
    └── components/
        ├── picker.js
        ├── room.js
        └── betting.js

scripts/             # Standalone smoke tests + dry runs
├── smoke_mirror.py
├── smoke_send_hbar.py
├── smoke_hcs.py
├── smoke_nft.py
└── dry_run_conversation.py

tests/               # pytest, 29 tests, ~1s total
```

## License

MIT
