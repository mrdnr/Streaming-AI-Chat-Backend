import asyncio
import json
from typing import Dict, Set, Optional
from fastapi import WebSocket


class ConnectionManager:
    """
    WebSocket bağlantılarını yöneten, oturumları (session) takip eden
    ve istemcilere gerçek zamanlı veri akışı sağlayan yönetici sınıfı.
    """

    def __init__(self):
        # session_id -> Set of active WebSocket connections
        self.active_connections: Dict[str, Set[WebSocket]] = {}
        # session_id -> running asyncio.Task (aktif LLM token streaming görevi)
        self.running_tasks: Dict[str, asyncio.Task] = {}

    async def connect(self, session_id: str, websocket: WebSocket):
        """Yeni bir WebSocket bağlantısını kabul eder ve havuza kaydeder."""
        await websocket.accept()
        if session_id not in self.active_connections:
            self.active_connections[session_id] = set()
        self.active_connections[session_id].add(websocket)
        print(f"🔌 [WebSocket] Bağlantı kabul edildi: session_id={session_id} (Aktif: {len(self.active_connections[session_id])})")

    def disconnect(self, session_id: str, websocket: WebSocket):
        """Bağlantı koptuğunda WebSocket'i havuzdan temizler ve çalışan işi iptal eder."""
        if session_id in self.active_connections:
            self.active_connections[session_id].discard(websocket)
            if not self.active_connections[session_id]:
                del self.active_connections[session_id]
        
        # Eğer bu session için devam eden bir LLM akışı varsa anında durdur
        self.cancel_streaming_task(session_id)
        print(f"🔌 [WebSocket] Bağlantı sonlandırıldı: session_id={session_id}")

    async def send_json(self, websocket: WebSocket, data: dict):
        """Belirli bir sokete JSON frame gönderir."""
        try:
            await websocket.send_text(json.dumps(data, ensure_ascii=False))
        except Exception as e:
            print(f"⚠️ [WebSocket] Mesaj gönderim hatası: {e}")

    async def send_to_session(self, session_id: str, data: dict):
        """Bir session_id'ye ait tüm bağlı istemcilere mesaj gönderir."""
        if session_id in self.active_connections:
            connections = list(self.active_connections[session_id])
            for connection in connections:
                await self.send_json(connection, data)

    def register_streaming_task(self, session_id: str, task: asyncio.Task):
        """Aktif LLM streaming task'ını kaydeder (kullanıcı 'Durdur' derse iptal edebilmek için)."""
        self.cancel_streaming_task(session_id)
        self.running_tasks[session_id] = task

    def cancel_streaming_task(self, session_id: str):
        """Belirtilen oturumun devam eden LLM token akışını iptal eder."""
        if session_id in self.running_tasks:
            task = self.running_tasks.pop(session_id)
            if not task.done():
                task.cancel()
                print(f"🛑 [Stream] {session_id} için LLM token akışı iptal edildi.")


ws_manager = ConnectionManager()
