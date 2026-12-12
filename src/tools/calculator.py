from crewai.tools import tool

ALLOWED = set("0123456789+-*/().% ")


def calculate(expression: str) -> str:
    if not expression or len(expression) > 120 or "**" in expression:
        return "erro: expressao invalida"
    if any(ch not in ALLOWED for ch in expression):
        return "erro: expressao invalida"
    try:
        # no builtins/names; only numeric operators. Safe for untrusted numeric input.
        value = eval(expression, {"__builtins__": {}}, {})
    except Exception:
        return "erro: nao foi possivel calcular"
    if isinstance(value, float) and value.is_integer():
        return str(int(value))
    return str(value)


@tool("calculator")
def calculator(expression: str) -> str:
    """Calcula expressao matematica simples (+ - * / () . % e espacos). Ex: '1500 * 0.15'."""
    return calculate(expression)
