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
    display_name: str = "Anonymous"

    # Identity & preferences
    gender: str = "unspecified"            # man | woman | non-binary | other
    interested_in_json: str = "[]"         # ["men", "women", "non-binary"]
    age_bucket: str = "unspecified"        # "18-24" | "25-29" | "30-34" | "35-39" | "40-49" | "50+" | unspecified

    # Personality fuel for the agent
    archetype: str
    interests_json: str = "[]"             # ["cricket", "late-night drives", "true crime"]
    dealbreaker: str = ""                  # free text, optional
    pitch: str = ""                        # one-line self-pitch, optional

    # Bookkeeping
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
    display_name: str = "Anonymous"
    gender: str
    interested_in: list[str]
    age_bucket: str
    archetype: str
    interests: list[str] = []
    dealbreaker: str = ""
    pitch: str = ""


class JoinResponse(BaseModel):
    session_id: str
    escrow_account_id: str
    entry_fee_hbar: int
    memo: str


class CupidChatRequest(BaseModel):
    message: str
    account_id: str

