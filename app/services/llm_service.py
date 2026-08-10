import asyncio
from typing import AsyncGenerator, List, Dict
from openai import AsyncOpenAI
from app.core.config import settings


class LLMService:
    """
    LLM (OpenAI / vLLM / Mock) ile asenkron token akışı (Streaming) sağlayan servis.
    """

    def _get_client(self):
        if settings.LLM_PROVIDER in ["openai", "vllm", "groq"]:
            return AsyncOpenAI(
                api_key=settings.OPENAI_API_KEY,
                base_url=settings.OPENAI_BASE_URL,
            )
        return None

    async def stream_response(
        self, messages: List[Dict[str, str]]
    ) -> AsyncGenerator[str, None]:
        """
        Gelen mesaj geçmişine göre LLM'den yanıtı token token (chunk) asenkron olarak üretir (yield eder).
        """
        provider = settings.LLM_PROVIDER.lower()
        if provider in ["openai", "vllm", "groq"] and settings.OPENAI_API_KEY != "sk-mock-key":
            async for token in self._stream_openai(messages):
                yield token
        else:
            async for token in self._stream_mock(messages):
                yield token

    async def _stream_openai(
        self, messages: List[Dict[str, str]]
    ) -> AsyncGenerator[str, None]:
        """OpenAI / vLLM / Groq API üzerinden async token streaming."""
        try:
            client = self._get_client()
            if not client:
                yield "[Hata: LLM Client başlatılamadı]"
                return

            stream = await client.chat.completions.create(
                model=settings.LLM_MODEL,
                messages=messages,
                stream=True,
            )
            async for chunk in stream:
                content = chunk.choices[0].delta.content
                if content:
                    yield content
        except Exception as e:
            yield f"\n[LLM Hatası: {str(e)}]"

    async def _stream_mock(
        self, messages: List[Dict[str, str]]
    ) -> AsyncGenerator[str, None]:
        """
        Geliştirme ve test aşaması için sıfır maliyetli, kelime bazlı gerçek zamanlı token simülatörü.
        """
        last_user_msg = messages[-1]["content"] if messages else "Merhaba"
        
        simulated_response = (
            f"🤖 [Asenkron LLM Yanıtı]: '{last_user_msg}' sorunuzu aldım! "
            f"FastAPI ve WebSocket mimarisi ile her kelime doğrudan Event Loop üzerinden "
            f"istemcinize non-blocking olarak aktarılmaktadır. "
            f"Bu sayede büyük dil modellerinin (LLM) ürettiği yanıtlar kullanıcıya "
            f"canlı yazma efekti ile anında ulaştırılır. 🚀"
        )

        words = simulated_response.split(" ")
        for i, word in enumerate(words):
            # Asenkron non-blocking gecikme (gerçek token akış hızını simüle eder)
            await asyncio.sleep(0.06)
            token = word + (" " if i < len(words) - 1 else "")
            yield token


llm_service = LLMService()
