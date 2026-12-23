from functools import lru_cache

from src.agent.intent import (
    IntentClassification,
    IntentClassifier,
    IntentName,
    build_clarification_reply,
)


@lru_cache(maxsize=1)
def get_intent_classifier() -> IntentClassifier:
    return IntentClassifier()


def classify_intent(
    message: str | None,
    pending_clarification: bool = False,
    candidate_options: tuple[IntentName, ...] | list[IntentName] | None = None,
) -> IntentClassification:
    return get_intent_classifier().classify(
        message,
        pending_clarification=pending_clarification,
        candidate_options=candidate_options,
    )


def detect_mode(message: str | None) -> str:
    if not message or not message.strip():
        return "educador"
    return classify_intent(message).mode


__all__ = [
    "IntentClassification",
    "IntentClassifier",
    "build_clarification_reply",
    "classify_intent",
    "detect_mode",
    "get_intent_classifier",
]
