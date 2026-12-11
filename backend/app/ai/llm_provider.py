import json
import logging
from abc import ABC, abstractmethod
from typing import Any, Dict, List, Optional

import httpx

from app.core.config import get_settings

logger = logging.getLogger(__name__)


class BaseLLMProvider(ABC):
    @property
    @abstractmethod
    def is_configured(self) -> bool:
        ...

    @property
    @abstractmethod
    def provider_name(self) -> str:
        ...

    @abstractmethod
    async def generate_text(
        self,
        system_prompt: str,
        user_prompt: str,
        history: Optional[List[Dict[str, str]]] = None,
        json_mode: bool = False,
    ) -> Optional[str]:
        ...


class GeminiProvider(BaseLLMProvider):
    def __init__(self, api_key: str, model: str, timeout: int = 30):
        self.api_key = (api_key or "").strip()
        self.model = model or "gemini-2.5-flash"
        self.timeout = timeout

    @property
    def is_configured(self) -> bool:
        return bool(self.api_key)

    @property
    def provider_name(self) -> str:
        return f"gemini:{self.model}"

    async def generate_text(
        self,
        system_prompt: str,
        user_prompt: str,
        history: Optional[List[Dict[str, str]]] = None,
        json_mode: bool = False,
    ) -> Optional[str]:
        if not self.is_configured:
            return None

        url = f"https://generativelanguage.googleapis.com/v1beta/models/{self.model}:generateContent"
        contents: List[Dict[str, Any]] = []
        if history:
            for msg in history[-8:]:
                role = "model" if msg.get("role") == "assistant" else "user"
                contents.append({"role": role, "parts": [{"text": str(msg.get("content", ""))[:2000]}]})
        contents.append({"role": "user", "parts": [{"text": user_prompt}]})

        payload: Dict[str, Any] = {
            "systemInstruction": {"parts": [{"text": system_prompt}]},
            "contents": contents,
            "generationConfig": {
                "temperature": 0.2,
                "maxOutputTokens": 1800,
            },
        }
        if json_mode:
            payload["generationConfig"]["responseMimeType"] = "application/json"

        try:
            async with httpx.AsyncClient(timeout=self.timeout) as client:
                resp = await client.post(
                    url,
                    params={"key": self.api_key},
                    json=payload,
                )
                if resp.status_code == 429:
                    logger.warning("Gemini API rate limit reached (429). Falling back to deterministic engine.")
                    return None
                if resp.status_code >= 400:
                    logger.warning("Gemini API error %s: %s", resp.status_code, resp.text[:300])
                    return None
                data = resp.json()
                candidates = data.get("candidates") or []
                if not candidates:
                    return None
                parts = candidates[0].get("content", {}).get("parts") or []
                return "".join(p.get("text", "") for p in parts).strip() or None
        except httpx.TimeoutException:
            logger.warning("Gemini API request timed out after %ss.", self.timeout)
            return None
        except Exception as exc:
            logger.warning("Gemini API call failed: %s", exc)
            return None


def get_llm_provider() -> BaseLLMProvider:
    settings = get_settings()
    # Extensible factory for additional providers in the future
    return GeminiProvider(
        api_key=settings.GEMINI_API_KEY,
        model=settings.GEMINI_MODEL,
        timeout=settings.AI_TIMEOUT_SECONDS,
    )


def safe_parse_json(text: Optional[str]) -> Optional[Dict[str, Any]]:
    if not text:
        return None
    cleaned = text.strip()
    if cleaned.startswith("```"):
        lines = cleaned.splitlines()
        cleaned = "\n".join(ln for ln in lines if not ln.strip().startswith("```"))
    try:
        parsed = json.loads(cleaned)
        return parsed if isinstance(parsed, dict) else None
    except Exception:
        return None
