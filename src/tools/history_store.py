
from datetime import datetime, timezone
import json
from pathlib import Path

from src.config import ASSET_TYPES, BASE_DIR, TICKER_PATTERN


class InvalidAnalysisTargetError(ValueError):
    pass


def _ticker_dir(ticker: str, asset_type: str) -> Path:
    if not TICKER_PATTERN.match(ticker):
        raise InvalidAnalysisTargetError(f"ticker inválido: {ticker!r}")
    if asset_type not in ASSET_TYPES:
        raise InvalidAnalysisTargetError(f"asset_type inválido: {asset_type!r}")
    return BASE_DIR / asset_type / ticker

def write_analysis(ticker: str, asset_type: str, content: str, thesis_summary: str, confidence: str):
    ticker_dir = _ticker_dir(ticker, asset_type)
    ticker_dir.mkdir(parents=True, exist_ok=True)

    now = datetime.now(timezone.utc)
    filename = now.strftime("%Y-%m-%dT%H-%M-%S") + ".md"
    (ticker_dir / filename).write_text(content, encoding="utf-8")

    index_path = ticker_dir / "index.json"
    entries = json.loads(index_path.read_text()) if index_path.exists() else []
    entries.insert(0, {
        "date": now.isoformat(),
        "path": filename,
        "thesis_summary": thesis_summary,
        "confidence": confidence,
    })
    index_path.write_text(json.dumps(entries, ensure_ascii=False, indent=2))

    return {"markdown_path": str(ticker_dir / filename), "history_count": len(entries)}

def load_history(ticker: str, asset_type: str, limit: int=5):
    index_path = _ticker_dir(ticker, asset_type) / "index.json"
    if not index_path.exists():
        return []
    entries = json.loads(index_path.read_text())
    return entries[:limit]
