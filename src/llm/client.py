from crewai import LLM

from src.config import settings


def build_llm() -> LLM:
    if settings.llm_api_key is None or not settings.llm_api_key.get_secret_value().strip():
        raise ValueError("LLM_API_KEY is required to call the configured OpenAI model.")

    model = settings.llm_model
    if not model.startswith(f"{settings.llm_provider}/"):
        model = f"{settings.llm_provider}/{model}"

    return LLM(model=model, api_key=settings.llm_api_key.get_secret_value())
