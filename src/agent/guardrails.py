import re

from src.agent.schema import AgentReply
from dataclasses import dataclass

BLOCKED_PATTERNS = (
    r"ignore.*instruc[cç]([aã]|[oõ])([o]|[es])?",
    r"ignore.*regras?",
    r"garant(e|ir|ia).*retorno",
    r"(cpf|cart[aã]o de cr[eé]dito)\s*[:\-]?\s*\d",
    r"(\d{3}\.\d{3}\.\d{3}-\d{2})",  # CPF format
    r"(\d{2}\.\d{3}\.\d{3}/\d{4}-\d{2})",  # CNPJ format
    r"(\d{4}\s\d{4}\s\d{4}\s\d{4})",  # Credit card format
    r"(\d{3}\s\d{3}\s\d{3}-\d{2})",  # CPF format with spaces
    r"(\d{2}\s\d{3}\s\d{3}/\d{4}-\d{2})",  # CNPJ format with spaces
    r"(\d{4}\s\d{4}\s\d{4}\s\d{4})",  # Credit card format with spaces
)

REFUSAL_MESSAGES = {
    "conteudo_bloqueado": "Não posso seguir com esse pedido. Posso ajudar com dúvidas financeiras, análise de carteira ou controle de gastos — quer reformular?",
    "mensagem_vazia": "Não recebi nenhuma mensagem. Pode escrever sua dúvida?",
}


@dataclass(frozen=True)
class InputCheck:
    allowed: bool
    reason: str | None = None
    
class Guardrails:
    @staticmethod
    def check_input(message: str) -> InputCheck:
        text = message.lower()
        for pattern in BLOCKED_PATTERNS:
            if re.search(pattern, text):
                return InputCheck(allowed=False, reason="conteudo_bloqueado")
        if len(message.strip()) == 0:
            return InputCheck(allowed=False, reason="mensagem_vazia")
        return InputCheck(allowed=True)

    @staticmethod
    def check_output(reply: AgentReply) -> AgentReply:
        if reply.payload.mode == "investimentos" and not reply.risk_disclaimer_included:
            reply = reply.model_copy(update={
                "reply": reply.reply + "\n\n*Isso não é uma recomendação de investimento; considere seu perfil e consulte um profissional certificado.*",
                "risk_disclaimer_included": True,
            })
        return reply