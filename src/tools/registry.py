from src.tools.calculator import calculator
from src.tools.history_store import load_history
from src.tools.knowledge_loader import knowledge_base

def get_tools(mode: str) -> list:
    tools = [calculator, knowledge_base]

    if mode == "investimento":
      tools.append(load_history)

    return tools
