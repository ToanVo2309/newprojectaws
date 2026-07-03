from app.ai.base import AIService
from app.ai.gemini_ai import GeminiAIService
from app.ai.mock_ai import MockAIService
from app.ai.openai_ai import OpenAIService
from app.ai.ollama_ai import OllamaAIService
from app.core.config import settings


def get_ai_service() -> AIService:
    if settings.ai_provider == "gemini":
        return GeminiAIService()
    if settings.ai_provider == "openai":
        return OpenAIService()
    if settings.ai_provider == "ollama":
        return OllamaAIService()
    return MockAIService()
