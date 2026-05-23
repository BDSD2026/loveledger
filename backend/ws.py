"""WebSocket hub: broadcasts events to all connected clients."""
import asyncio
import json
from typing import Set
from fastapi import WebSocket


class Hub:
    def __init__(self):
        self.connections: Set[WebSocket] = set()
        self._lock = asyncio.Lock()

    async def connect(self, ws: WebSocket):
        await ws.accept()
        async with self._lock:
            self.connections.add(ws)

    async def disconnect(self, ws: WebSocket):
        async with self._lock:
            self.connections.discard(ws)

    async def broadcast(self, event: dict):
        data = json.dumps(event, default=str)
        dead = []
        async with self._lock:
            for ws in list(self.connections):
                try:
                    await ws.send_text(data)
                except Exception:
                    dead.append(ws)
            for ws in dead:
                self.connections.discard(ws)


hub = Hub()
