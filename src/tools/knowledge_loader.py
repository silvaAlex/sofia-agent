import json
from pathlib import Path

from crewai.tools import tool

ROOT = Path(__file__).resolve().parents[2]
KNOWLEDGE_DIR = ROOT / "src" / "knowledge"
DATA_DIR = ROOT / "data"
CORE_DIR = ROOT / "src" / "core"


def _read(path: Path) -> str:
    if not path.exists() or not path.is_file():
        return ""
    return path.read_text(encoding="utf-8").strip()


def load_core() -> str:
    parts = [_read(CORE_DIR / "soul.md"), _read(CORE_DIR / "persona.md"), _read(CORE_DIR / "memory.md")]
    return "\n\n".join(p for p in parts if p)


def load_knowledge() -> str:
    parts = []
    for name in ("produtos.md", "politicas.md"):
        text = _read(KNOWLEDGE_DIR / name)
        if text:
            parts.append(text)
    products = _read(DATA_DIR / "produtos_financeiros.json")
    if products:
        parts.append("## Produtos (dados)\n" + products)
    return "\n\n".join(parts) if parts else "sem base de conhecimento local."


@tool("knowledge_base")
def knowledge_base(query: str) -> str:
    """Retorna a base de conhecimento local (soul/persona/politicas/produtos) para consulta."""
    base = load_knowledge()
    # shortcut: returns full base; add keyword filtering when base grows beyond prompt budget.
    return base
