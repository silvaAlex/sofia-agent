from typing import Literal, Union
from pydantic import BaseModel, Field

from src.config import AssetType

class InvestimentoPayload(BaseModel):
    mode: Literal["investimentos"] = Field(default="investimentos")
    ticker: str | None = Field(default=None, description="Ticker do ativo, se aplicável")
    asset_type: AssetType | None = Field(default=None, description="Tipo de ativo, se aplicável")
    thesis_summary: str | None = Field(default=None, description="Resumo da tese de investimento, se aplicável")
    strengths: list[str] | None = Field(default=None, description="Lista de pontos fortes do investimento, se aplicável")
    risks: list[str] | None = Field(default=None, description="Lista de riscos do investimento, se aplicável")
    checklist_metrics: list[str] | None = Field(default=None, description="Lista de métricas de checklist do investimento, se aplicável")
    markdown_content: str | None = None   # conteúdo gravado (ou pronto pra gravar)

class EducadorPayload(BaseModel):
    mode: Literal["educador"] = Field(default="educador")
    concept: str | None = Field(default=None, description="Conceito ou tópico educacional, se aplicável")
    explanation: str | None = Field(default=None, description="Explicação detalhada do conceito, se aplicável")
    example_practice: str | None = Field(default=None, description="Exemplo prático relacionado ao conceito, se aplicável")

class GastosPayload(BaseModel):
    mode: Literal["gastos"] = Field(default="gastos")
    period: str | None = Field(default=None, description="Período de tempo para análise de gastos, se aplicável")
    total_spent: float | None = Field(default=None, description="Total gasto no período, se aplicável")
    categories: dict[str, float] | None = Field(default=None, description="Dicionário de categorias de gastos e seus valores, se aplicável")
    high_category: str | None = Field(default=None, description="Categoria de gasto mais alta, se aplicável")

ModePayload = Union[InvestimentoPayload, EducadorPayload, GastosPayload]

class AgentReply(BaseModel):
    reply: str
    payload: ModePayload = Field(discriminator="mode")
    confidence: Literal["alta", "media", "baixa"]
    missing_data: list[str] = Field(default_factory=list)
    risk_disclaimer_included: bool = False