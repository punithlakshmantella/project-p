"""WebSocket hub pushing live notifications to owners and refresh events to owner + staff."""

import asyncio
import logging
from dataclasses import dataclass
from typing import Any

from fastapi import WebSocket

logger = logging.getLogger("app.ws")


@dataclass(eq=False)
class _Connection:
    websocket: WebSocket
    user_id: str
    role: str


class WebSocketManager:
    def __init__(self) -> None:
        self._connections: set[_Connection] = set()
        self._lock = asyncio.Lock()

    async def connect(self, websocket: WebSocket, user_id: str, role: str) -> _Connection:
        await websocket.accept()
        conn = _Connection(websocket=websocket, user_id=user_id, role=role)
        async with self._lock:
            self._connections.add(conn)
        return conn

    async def disconnect(self, conn: _Connection) -> None:
        async with self._lock:
            self._connections.discard(conn)

    async def _send_safe(self, conn: _Connection, payload: dict[str, Any]) -> bool:
        try:
            await conn.websocket.send_json(payload)
            return True
        except Exception:
            await self.disconnect(conn)
            return False

    async def push_notification(self, user_id: str, notification: dict[str, Any]) -> None:
        async with self._lock:
            targets = [c for c in self._connections if c.user_id == user_id]
        for conn in targets:
            await self._send_safe(conn, {"type": "notification", "data": notification})

    async def broadcast_refresh(self, owner_user_id: str, reason: str = "update") -> None:
        async with self._lock:
            targets = [
                c
                for c in self._connections
                if c.user_id == owner_user_id or c.role in {"moderator", "admin"}
            ]
        for conn in targets:
            await self._send_safe(conn, {"type": "refresh", "reason": reason})
