"""SQLite engine + session helpers."""
import os
from sqlmodel import SQLModel, create_engine, Session

_DB_PATH = os.environ.get("LOVELEDGER_DB", "loveledger.db")
DB_URL = f"sqlite:///{_DB_PATH}"

engine = create_engine(DB_URL, echo=False, connect_args={"check_same_thread": False})


def init_db():
    # Import the models so SQLModel.metadata sees them
    from backend import models  # noqa: F401
    SQLModel.metadata.create_all(engine)


def get_session():
    with Session(engine) as session:
        yield session
