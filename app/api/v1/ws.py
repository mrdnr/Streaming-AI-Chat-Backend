import asyncio
import json
from typing import Optional
from fastapi import APIRouter, WebSocket, WebSocketDisconnect, Query
from app.services.ws_manager import ws_manager
from app.services.llm_service import llm_service
from app.services.conversation_service import conversation_service
from app.core.database import AsyncSessionLocal
from app.core.security import decode_access_token
from app.schemas.chat import WSClientMessage

router = APIRouter()


async def process_chat_streaming(session_id: str, websocket: WebSocket, prompt: str, user_id: Optional[str] = None):
    """
    1. Kullanıcı mesajını PostgreSQL'e kaydeder.
    2. Geçmiş mesajları yükler (Context Window / Hafıza).
    3. LLM'den gelen her token'ı canlı olarak istemciye iletir.
    4. Yanıt bittiğinde asistan mesajını kalıcı olarak PostgreSQL'e kaydeder.
    """
    try:
        async with AsyncSessionLocal() as db:
            # 1. Konuşmayı oluştur/bul ve kullanıcı mesajını kaydet
            await conversation_service.get_or_create_conversation(db, conversation_id=session_id, user_id=user_id)
            await conversation_service.save_message(db, conversation_id=session_id, role="user", content=prompt)

            # 2. Hafızadan son konuşma geçmişini çek
            history_context = await conversation_service.get_conversation_context(db, conversation_id=session_id, limit=15)

        # Başlangıç Frame'i
        await ws_manager.send_json(websocket, {
            "type": "start",
            "role": "assistant",
            "content": "",
        })

        full_response = []

        # 3. Asenkron Token Akışı
        async for token in llm_service.stream_response(history_context):
            full_response.append(token)
            await ws_manager.send_json(websocket, {
                "type": "token",
                "content": token,
            })

        completed_text = "".join(full_response)

        # 4. Asistanın ürettiği tam metni PostgreSQL'e kaydet
        if completed_text.strip():
            async with AsyncSessionLocal() as db:
                await conversation_service.save_message(
                    db, conversation_id=session_id, role="assistant", content=completed_text
                )

        # Bitiş Frame'i
        await ws_manager.send_json(websocket, {
            "type": "end",
            "role": "assistant",
            "full_content": completed_text,
        })

    except asyncio.CancelledError:
        print(f"🛑 [Stream] {session_id} akışı iptal edildi.")
        await ws_manager.send_json(websocket, {
            "type": "status",
            "content": "Üretim durduruldu.",
        })
    except Exception as e:
        print(f"❌ [Stream Error] {e}")
        await ws_manager.send_json(websocket, {
            "type": "error",
            "content": f"Streaming hatası: {str(e)}",
        })


@router.websocket("/ws/chat/{session_id}")
async def websocket_chat_endpoint(
    websocket: WebSocket,
    session_id: str,
    token: Optional[str] = Query(None),
):
    """
    Gerçek zamanlı iki yönlü (Full-Duplex) sohbet soketi.
    Opsiyonel JWT token doğrulaması ve PostgreSQL Chat Memory entegrasyonu içerir.
    """
    user_id = None
    if token:
        payload = decode_access_token(token)
        if payload and "sub" in payload:
            user_id = payload["sub"]

    await ws_manager.connect(session_id, websocket)

    await ws_manager.send_json(websocket, {
        "type": "status",
        "content": f"Bağlantı kuruldu (Oturum: {session_id}, Kullanıcı: {user_id or 'Anonim'})",
    })

    try:
        while True:
            raw_data = await websocket.receive_text()
            try:
                data = json.loads(raw_data)
                msg = WSClientMessage(**data)
            except Exception as err:
                await ws_manager.send_json(websocket, {
                    "type": "error",
                    "content": f"Geçersiz mesaj formatı: {str(err)}",
                })
                continue

            if msg.type == "ping":
                await ws_manager.send_json(websocket, {"type": "pong"})

            elif msg.type == "stop":
                ws_manager.cancel_streaming_task(session_id)

            elif msg.type == "chat":
                if not msg.prompt or not msg.prompt.strip():
                    await ws_manager.send_json(websocket, {
                        "type": "error",
                        "content": "Boş mesaj gönderilemez.",
                    })
                    continue

                task = asyncio.create_task(
                    process_chat_streaming(session_id, websocket, msg.prompt, user_id=user_id)
                )
                ws_manager.register_streaming_task(session_id, task)

    except WebSocketDisconnect:
        ws_manager.disconnect(session_id, websocket)
    except Exception as e:
        print(f"⚠️ [WebSocket Error] {e}")
        ws_manager.disconnect(session_id, websocket)
