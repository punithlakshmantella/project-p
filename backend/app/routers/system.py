"""Health check, WebSocket real-time endpoint, and local mock S3 signed proxy."""

from fastapi import APIRouter, HTTPException, Query, Request, WebSocket, WebSocketDisconnect
from fastapi.responses import Response

from app.security import decode_access_token

router = APIRouter(tags=["system"])


@router.get("/health")
def health(websocket_ready: bool = True) -> dict[str, object]:
    return {"status": "ok", "websocket": websocket_ready}


@router.get("/mock-s3")
def mock_s3_proxy(
    request: Request,
    key: str = Query(...),
    exp: int = Query(...),
    sig: str = Query(...),
) -> Response:
    """Serve in-process moto S3 objects via short-lived HMAC-signed URLs in local mock mode."""
    if not getattr(request.app.state, "use_local_s3_proxy", False):
        raise HTTPException(status_code=404, detail="Not found")
    storage = request.app.state.storage_service
    if not storage.verify_proxy_token(key, exp, sig):
        raise HTTPException(status_code=403, detail="Expired or invalid media signature")
    data, content_type = storage.get_object_bytes(key)
    return Response(content=data, media_type=content_type)


@router.websocket("/ws")
async def websocket_endpoint(websocket: WebSocket, token: str = Query(...)) -> None:
    app = websocket.app
    settings = app.state.settings
    try:
        payload = decode_access_token(token, settings)
    except HTTPException:
        await websocket.close(code=4401)
        return

    user = app.state.users_repo.get_by_id(str(payload["sub"]))
    if not user:
        await websocket.close(code=4401)
        return

    ws_manager = app.state.ws_manager
    conn = await ws_manager.connect(websocket, user_id=user["user_id"], role=user["role"])
    try:
        await websocket.send_json({"type": "connected", "user_id": user["user_id"]})
        while True:
            msg = await websocket.receive_text()
            if msg == "ping":
                await websocket.send_json({"type": "pong"})
    except WebSocketDisconnect:
        await ws_manager.disconnect(conn)
    except Exception:
        await ws_manager.disconnect(conn)
