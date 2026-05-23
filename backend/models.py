"""SQLModel tables + pydantic request/response shapes."""
from datetime import datetime
from typing import Optional
from sqlmodel import Field, SQLModel
from pydantic import BaseModel


# ---------- tables ----------

class Player(SQLModel, table=True):
    id: Optional[int] = Field(default=None, primary_key=True)
    session_id: str = Field(index=True, unique=True)
    hedera_account_id: str
    archetype: str
    quirks_json: str = "[]"
    entry_fee_paid: bool = False
    entry_tx_id: Optional[str] = None
    in_show_id: Optional[int] = Field(default=None, foreign_key="show.id")
    created_at: datetime = Field(default_factory=datetime.utcnow)


class Show(SQLModel, table=True):
    id: Optional[int] = Field(default=None, primary_key=True)
    state: str = "lobby"  # lobby|rounds|closed
    started_at: Optional[datetime] = None
    ended_at: Optional[datetime] = None


class Pair(SQLModel, table=True):
    id: Optional[int] = Field(default=None, primary_key=True)
    show_id: int = Field(foreign_key="show.id")
    player_a_id: int = Field(foreign_key="player.id")
    player_b_id: int = Field(foreign_key="player.id")
    vote_a: Optional[str] = None
    vote_b: Optional[str] = None
    matched: bool = False
    refund_tx_a: Optional[str] = None
    refund_tx_b: Optional[str] = None
    nft_serial: Optional[int] = None


class Bet(SQLModel, table=True):
    id: Optional[int] = Field(default=None, primary_key=True)
    show_id: int = Field(foreign_key="show.id")
    pair_id: int = Field(foreign_key="pair.id")
    bettor_account_id: str
    amount_hbar: float
    bet_tx_id: str
    payout_tx_id: Optional[str] = None


# ---------- API schemas ----------

class JoinRequest(BaseModel):
    hedera_account_id: str
    archetype: str
    quirks: list[str] = []


class JoinResponse(BaseModel):
    session_id: str
    escrow_account_id: str
    entry_fee_hbar: int
    memo: str
