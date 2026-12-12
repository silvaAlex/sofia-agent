from crewai import LLM

from src.config import settings


def build_llm() -> LLM:
    # shortcut: only OpenAI-compatible env; add provider switch when a second provider is needed.
    return LLM(model=settings.model_name, api_key=settings.openai_api_key)
