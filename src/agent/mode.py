import re

INVEST_KEYWORDS = ("investimento", "investir", "investidor", "carteira", "aplicar", "aporte", "rentabilidade", "acao", "ações", "acoes", "fii", "tesouro", "cdb", "renda fixa", "renda variavel", "risco", "perfil")
SPEND_KEYWORDS = ("gasto", "gastos", "gastei", "despesa", "orcamento", "orçamento", "extrato", "fatura", "categoria", "mes", "mês")


def _has_keyword(text: str, keywords: tuple[str, ...]) -> bool:
    return any(re.search(r"(?<!\w)" + re.escape(k) + r"(?!\w)", text) for k in keywords)


def detect_mode(message: str) -> str:
    text = (message or "").lower()
    if _has_keyword(text, SPEND_KEYWORDS):
        return "gastos"
    if _has_keyword(text, INVEST_KEYWORDS):
        return "investimentos"
    return "educador"
