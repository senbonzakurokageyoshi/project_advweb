"""WebSocket connection manager and one-time ticket store."""

import asyncio
import logging
import secrets
from collections import defaultdict
from datetime import datetime, timedelta, timezone

from fastapi import WebSocket

log = logging.getLogger("api")

TICKET_TTL = 30          # seconds
MAX_PER_USER = 5

_tickets: dict[str, tuple[int, datetime]] = {}
_connections: dict[int, list[WebSocket]] = defaultdict(list)
_lock = asyncio.Lock()


def create_ticket(user_id: int) -> str:
    ticket = secrets.token_urlsafe(32)
    _tickets[ticket] = (user_id, datetime.now(timezone.utc) + timedelta(seconds=TICKET_TTL))
    return ticket


def consume_ticket(ticket: str) -> int | None:
    entry = _tickets.pop(ticket, None)
    if entry is None:
        return None
    user_id, expires = entry
    if datetime.now(timezone.utc) > expires:
        return None
    return user_id


async def add_connection(user_id: int, ws: WebSocket) -> bool:
    async with _lock:
        conns = _connections[user_id]
        if len(conns) >= MAX_PER_USER:
            return False
        conns.append(ws)
        return True


async def remove_connection(user_id: int, ws: WebSocket) -> None:
    async with _lock:
        try:
            _connections[user_id].remove(ws)
        except ValueError:
            pass


async def broadcast(event: dict) -> None:
    async with _lock:
        all_ws = [ws for conns in _connections.values() for ws in conns]
    for ws in all_ws:
        try:
            await ws.send_json(event)
        except Exception:
            pass
