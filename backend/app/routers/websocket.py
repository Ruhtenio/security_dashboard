import asyncio
import json
import logging
from fastapi import APIRouter, WebSocket, WebSocketDisconnect
import redis.asyncio as aioredis

from app.config import settings
from app.redis_client import EVENTS_CHANNEL

router = APIRouter(tags=["WebSocket"])
logger = logging.getLogger(__name__)

# Conjunto de clientes WebSocket activos
active_connections: set[WebSocket] = set()


@router.websocket("/ws/events")
async def websocket_events(websocket: WebSocket):
    """
    WebSocket de eventos de seguridad en tiempo real.
    Se suscribe al canal Redis pub/sub y retransmite cada ataque al cliente.
    """
    await websocket.accept()
    active_connections.add(websocket)
    logger.info(f"[WS] Cliente conectado. Total: {len(active_connections)}")

    # Crear cliente Redis dedicado para pub/sub (no comparte con el cliente principal)
    pubsub_client = aioredis.Redis(
        host=settings.REDIS_HOST,
        port=settings.REDIS_PORT,
        db=settings.REDIS_DB,
        password=settings.REDIS_PASSWORD,
        decode_responses=True,
    )
    pubsub = pubsub_client.pubsub()
    await pubsub.subscribe(EVENTS_CHANNEL)

    try:
        async for message in pubsub.listen():
            if message["type"] == "message":
                data = message["data"]
                try:
                    await websocket.send_text(data)
                except WebSocketDisconnect:
                    break
                except Exception as e:
                    logger.error(f"[WS] Error al enviar mensaje: {e}")
                    break
    except WebSocketDisconnect:
        logger.info("[WS] Cliente desconectado normalmente.")
    except Exception as e:
        logger.error(f"[WS] Error inesperado: {e}")
    finally:
        active_connections.discard(websocket)
        await pubsub.unsubscribe(EVENTS_CHANNEL)
        await pubsub_client.aclose()
        logger.info(f"[WS] Conexión cerrada. Total restantes: {len(active_connections)}")
