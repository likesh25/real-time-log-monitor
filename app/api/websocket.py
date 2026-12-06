"""WebSocket endpoint for real-time dashboard updates."""

from __future__ import annotations

import logging

from fastapi import APIRouter, WebSocket, WebSocketDisconnect

from app.time_utils import iso_z, utcnow

router = APIRouter()
logger = logging.getLogger(__name__)


@router.websocket("/ws/live")
async def live_feed(websocket: WebSocket) -> None:
    manager = websocket.app.state.realtime
    await manager.connect(websocket)
    try:
        await websocket.send_json(
            {
                "type": "connected",
                "data": {"timestamp": iso_z(utcnow())},
            }
        )
        while True:
            message = await websocket.receive_text()
            if message == "ping":
                await websocket.send_json(
                    {"type": "pong", "data": {"timestamp": iso_z(utcnow())}}
                )
    except WebSocketDisconnect:
        pass
    except Exception:  # pragma: no cover - defensive
        logger.exception("WebSocket connection failed")
    finally:
        manager.disconnect(websocket)
