import json
from typing import Annotated, Any, Literal

from pydantic import (
    BaseModel,
    ConfigDict,
    Field,
    StringConstraints,
    field_validator,
    model_validator,
)

API_VERSION = "v1"
MAX_MESSAGE_LENGTH = 4000
MAX_SESSION_ID_LENGTH = 128
SESSION_ID_PATTERN = r"^[A-Za-z0-9][A-Za-z0-9._:-]{0,127}$"
MAX_PROFILE_KEYS = 20
MAX_PROFILE_BYTES = 4096

ChatMode = Literal["educador", "investimentos", "gastos", "esclarecimento", "bloqueado"]

MessageText = Annotated[
    str,
    StringConstraints(
        strip_whitespace=True,
        min_length=1,
        max_length=MAX_MESSAGE_LENGTH,
    ),
]

SessionId = Annotated[
    str,
    StringConstraints(
        strip_whitespace=True,
        min_length=1,
        max_length=MAX_SESSION_ID_LENGTH,
        pattern=SESSION_ID_PATTERN,
    ),
]


class ChatRequest(BaseModel):
    model_config = ConfigDict(extra="forbid")

    message: MessageText = Field(
        ...,
        description="Mensagem enviada pelo usuário para o agente (1 a 4000 caracteres após remoção de espaços nas extremidades).",
    )
    session_id: SessionId | None = Field(
        default=None,
        description="Identificador opcional da sessão para manter histórico persistente (até 128 caracteres alfanuméricos, '.', '_', ':' ou '-').",
    )
    user_id: SessionId | None = Field(
        default=None,
        description="Identificador opcional do usuário para associar a sessão; não autentica nem autoriza o usuário.",
    )
    profile: dict[str, Any] | None = Field(
        default=None,
        description="Perfil opcional do usuário usado apenas nesta requisição (máximo de 20 chaves e 4096 bytes serializados).",
    )

    @model_validator(mode="after")
    def require_session_for_user(self) -> "ChatRequest":
        if self.user_id is not None and self.session_id is None:
            raise ValueError("user_id requires session_id")
        return self

    @field_validator("profile")
    @classmethod
    def validate_profile_limits(cls, value: dict[str, Any] | None) -> dict[str, Any] | None:
        if value is None:
            return None
        if len(value) > MAX_PROFILE_KEYS:
            raise ValueError(f"profile must contain at most {MAX_PROFILE_KEYS} keys")
        try:
            encoded = json.dumps(value, ensure_ascii=False).encode("utf-8")
        except (TypeError, ValueError) as exc:
            raise ValueError("profile must be JSON-serializable") from exc
        if len(encoded) > MAX_PROFILE_BYTES:
            raise ValueError(f"profile must not exceed {MAX_PROFILE_BYTES} bytes")
        return value


class HealthResponse(BaseModel):
    status: Literal["ok"] = Field(
        ...,
        description="Estado de disponibilidade do serviço.",
    )


class ChatResponse(BaseModel):
    reply: str = Field(
        ...,
        min_length=1,
        description="Resposta textual da Sofia para o usuário.",
    )
    mode: ChatMode = Field(
        ...,
        description="Modo de atendimento selecionado para a interação.",
    )
    agent: str = Field(
        ...,
        min_length=1,
        description="Identificador ou papel do agente que produziu a resposta.",
    )
    markdown_path: str | None = Field(
        default=None,
        description="Caminho do arquivo Markdown gerado quando aplicável.",
    )
    clarification_options: list[str] | None = Field(
        default=None,
        description="Opções de intenção sugeridas quando o modo é 'esclarecimento'.",
    )
    intent_confidence: float | None = Field(
        default=None,
        ge=0.0,
        le=1.0,
        description="Pontuação determinística de confiança da classificação de intenção.",
    )


class ErrorDetailItem(BaseModel):
    field: str | None = Field(
        default=None,
        description="Campo associado ao erro de validação, quando aplicável.",
    )
    message: str = Field(
        ...,
        description="Descrição legível e segura do erro.",
    )
    type: str | None = Field(
        default=None,
        description="Tipo técnico do erro de validação.",
    )


class ErrorBody(BaseModel):
    code: str = Field(
        ...,
        description="Código estável do erro para tratamento programático.",
    )
    message: str = Field(
        ...,
        description="Mensagem resumida e segura do erro.",
    )
    details: list[ErrorDetailItem] | None = Field(
        default=None,
        description="Lista opcional de detalhes por campo em erros de validação.",
    )


class ErrorResponse(BaseModel):
    detail: str = Field(
        ...,
        description="Resumo do erro (mantido para compatibilidade com clientes HTTP/FastAPI).",
    )
    error: ErrorBody = Field(
        ...,
        description="Envelope estruturado e estável de erro.",
    )
