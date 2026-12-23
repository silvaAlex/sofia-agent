from __future__ import annotations

from collections import Counter, defaultdict
from dataclasses import dataclass
import json
import math
from pathlib import Path
import re
import unicodedata
from typing import Any, Literal

IntentName = Literal["educador", "investimentos", "gastos"]
ClassificationStatus = Literal["confident", "ambiguous", "low_confidence"]
ResolvedMode = Literal["educador", "investimentos", "gastos", "esclarecimento"]

INTENT_ORDER: tuple[IntentName, ...] = ("educador", "investimentos", "gastos")

INTENT_CATALOG: dict[IntentName, dict[str, str]] = {
    "educador": {
        "label": "Educação Financeira",
        "description": "Explicar conceitos, produtos, indicadores e dúvidas teóricas sem recomendação personalizada.",
    },
    "investimentos": {
        "label": "Investimentos",
        "description": "Analisar carteira, alocação, perfil de investidor, aportes e opções de investimento.",
    },
    "gastos": {
        "label": "Controle de Gastos",
        "description": "Organizar orçamento, analisar despesas, fatura de cartão, extrato e fluxo de caixa.",
    },
}

DEFAULT_DATASET_PATH = Path(__file__).resolve().parents[2] / "data" / "intent_examples.json"

MIN_CONFIDENCE_THRESHOLD = 0.24
MULTI_INTENT_THRESHOLD = 0.22
AMBIGUITY_MARGIN_THRESHOLD = 0.16

_STOPWORDS = frozenset(
    {
        "a",
        "ao",
        "aos",
        "as",
        "com",
        "como",
        "da",
        "das",
        "de",
        "do",
        "dos",
        "e",
        "em",
        "eu",
        "me",
        "meu",
        "meus",
        "minha",
        "minhas",
        "na",
        "nas",
        "no",
        "nos",
        "o",
        "os",
        "ou",
        "para",
        "por",
        "pra",
        "qual",
        "que",
        "se",
        "sem",
        "sobre",
        "um",
        "uma",
    }
)

_DISCOURSE_CUES: dict[IntentName, tuple[tuple[str, float], ...]] = {
    "educador": (
        (r"\bcomo funciona\b", 0.42),
        (r"\bo que e\b", 0.42),
        (r"\bo que sao\b", 0.42),
        (r"\bo que significa\b", 0.40),
        (r"\bqual a diferenca\b", 0.42),
        (r"\bqual e a diferenca\b", 0.42),
        (r"\bme explique\b", 0.40),
        (r"\bpode explicar\b", 0.36),
        (r"\bexplica\b", 0.30),
        (r"\bquero entender\b", 0.40),
        (r"\bme ajude a entender\b", 0.38),
        (r"\bnao entendi\b", 0.34),
        (r"\bconceito\b", 0.32),
        (r"\bcomo se calcula\b", 0.36),
        (r"\be os riscos\b", 0.38),
        (r"\bquais sao os riscos\b", 0.34),
        (r"\bduvida conceitual\b", 0.36),
    ),
    "investimentos": (
        (r"\bquero investir\b", 0.42),
        (r"\bcomecar a investir\b", 0.38),
        (r"\bonde investir\b", 0.40),
        (r"\bonde aplicar\b", 0.40),
        (r"\bpara aplicar\b", 0.32),
        (r"\bminha carteira\b", 0.40),
        (r"\bmeus investimentos\b", 0.40),
        (r"\bmontar uma carteira\b", 0.42),
        (r"\bmontar carteira\b", 0.42),
        (r"\brebalancear\b", 0.38),
        (r"\bperfil (conservador|moderado|arrojado|agressivo|de investidor)\b", 0.36),
        (r"\bfazer um (?:novo )?aporte\b", 0.40),
        (r"\baportar\b", 0.36),
        (r"\baporte(s)?\b", 0.34),
        (r"\balocacao\b", 0.36),
        (r"\btese de investimento\b", 0.40),
        (r"\brisco e retorno\b", 0.30),
        (r"\brentabilidade\b", 0.28),
        (r"\brenda fixa\b", 0.26),
        (r"\bcarteira\b", 0.32),
        (r"\binvestir\b", 0.26),
        (r"\binvestimento(s)?\b", 0.26),
        (r"\bfiis?\b", 0.24),
        (r"\bacoes\b", 0.22),
    ),
    "gastos": (
        (r"\bmeus gastos\b", 0.44),
        (r"\bminhas despesas\b", 0.44),
        (r"\bmeu orcamento\b", 0.42),
        (r"\bcontrole de gastos\b", 0.42),
        (r"\bcontrolar minhas despesas\b", 0.42),
        (r"\borganizar meus gastos\b", 0.42),
        (r"\breduzir minhas despesas\b", 0.40),
        (r"\bgastei muito\b", 0.42),
        (r"\bestou gastando\b", 0.40),
        (r"\bgastando mais\b", 0.40),
        (r"\bfatura\b", 0.38),
        (r"\bextrato\b", 0.38),
        (r"\bfluxo de caixa\b", 0.38),
        (r"\bdespesas\b", 0.34),
        (r"\bdespesa\b", 0.32),
        (r"\bgastos\b", 0.34),
        (r"\bgasto\b", 0.28),
        (r"\bgastei\b", 0.36),
        (r"\borcamento\b", 0.34),
        (r"\bcontas da casa\b", 0.34),
    ),
}

_NEGATION_PREFIX_PATTERNS = (
    r"\bnao quero\b",
    r"\bnao e (?:sobre|uma?)\b",
    r"\bnao estou falando de\b",
    r"\bnao preciso de\b",
    r"\bnao quero saber de\b",
    r"\bsem falar de\b",
    r"\besquece\b",
    r"\besqueca\b",
    r"\bdeixa para la\b",
    r"\bem vez de\b",
)

_CORRECTION_PATTERNS = (
    r"\bna verdade\b",
    r"\bquis dizer\b",
    r"\bcorrigindo\b",
    r"\bprefiro\b",
    r"\bso quero\b",
    r"\bapenas\b",
)

_DIRECT_INTENT_ALIASES: dict[str, IntentName] = {
    "educador": "educador",
    "educacao": "educador",
    "educacao financeira": "educador",
    "aprender": "educador",
    "conceito": "educador",
    "duvida": "educador",
    "investimentos": "investimentos",
    "investimento": "investimentos",
    "investir": "investimentos",
    "carteira": "investimentos",
    "aplicar": "investimentos",
    "gastos": "gastos",
    "gasto": "gastos",
    "despesas": "gastos",
    "orcamento": "gastos",
    "controle de gastos": "gastos",
}


@dataclass(frozen=True)
class IntentClassification:
    intent: IntentName | None
    mode: ResolvedMode
    status: ClassificationStatus
    confidence: float
    scores: dict[IntentName, float]
    candidate_intents: tuple[IntentName, ...] = ()
    negated_intents: tuple[IntentName, ...] = ()
    reason: str = ""


@dataclass(frozen=True)
class IntentMetrics:
    precision: float
    recall: float
    f1: float
    support: int


@dataclass(frozen=True)
class DatasetEvaluationReport:
    dataset_version: str
    accuracy: float
    macro_f1: float
    per_intent: dict[IntentName, IntentMetrics]
    negation_passed: int
    negation_total: int
    ambiguity_passed: int
    ambiguity_total: int
    multi_intent_passed: int
    multi_intent_total: int


def normalize_text(text: str | None) -> str:
    if not text:
        return ""
    decomposed = unicodedata.normalize("NFKD", text.lower())
    without_accents = "".join(ch for ch in decomposed if not unicodedata.combining(ch))
    cleaned = re.sub(r"[^a-z0-9\s]", " ", without_accents)
    return re.sub(r"\s+", " ", cleaned).strip()


def _extract_features(normalized_text: str) -> Counter[str]:
    if not normalized_text:
        return Counter()
    tokens = normalized_text.split()
    content_tokens = [t for t in tokens if t not in _STOPWORDS]
    features: Counter[str] = Counter()

    for tok in content_tokens:
        features[f"w:{tok}"] += 1.0
        if len(tok) >= 4:
            for i in range(len(tok) - 2):
                features[f"c3:{tok[i:i + 3]}"] += 0.35

    for i in range(len(tokens) - 1):
        features[f"b:{tokens[i]}_{tokens[i + 1]}"] += 1.2

    return features


def _split_clauses(raw_text: str | None) -> list[str]:
    if not raw_text:
        return []
    decomposed = unicodedata.normalize("NFKD", raw_text.lower())
    without_accents = "".join(ch for ch in decomposed if not unicodedata.combining(ch))
    raw_clauses = re.split(
        r"[,;.]|\b(?:mas|porem|contudo|entretanto|no entanto)\b",
        without_accents,
    )
    clauses: list[str] = []
    for clause in raw_clauses:
        normalized_clause = normalize_text(clause)
        if normalized_clause:
            clauses.append(normalized_clause)
    return clauses


def _detect_clause_negation(clause: str) -> bool:
    return any(re.search(pattern, clause) for pattern in _NEGATION_PREFIX_PATTERNS)


def _score_discourse_cues(clause: str) -> dict[IntentName, float]:
    scores: dict[IntentName, float] = {intent: 0.0 for intent in INTENT_ORDER}
    for intent, cues in _DISCOURSE_CUES.items():
        for pattern, weight in cues:
            if re.search(pattern, clause):
                scores[intent] = max(scores[intent], weight)
    return scores


class IntentClassifier:
    """Deterministic, LLM-independent intent classifier with fallback and clarification support."""

    def __init__(
        self,
        dataset_path: Path | str | None = None,
        examples_by_intent: dict[IntentName, list[str]] | None = None,
        dataset_version: str = "1.0.0",
    ):
        if examples_by_intent is not None:
            self.dataset_version = dataset_version
            self._examples = {
                intent: list(examples_by_intent.get(intent, ()))
                for intent in INTENT_ORDER
            }
        else:
            path = Path(dataset_path) if dataset_path is not None else DEFAULT_DATASET_PATH
            data = json.loads(path.read_text(encoding="utf-8"))
            self.dataset_version = str(data.get("version", "1.0.0"))
            raw_intents = data.get("intents", {})
            self._examples = {
                intent: list(raw_intents.get(intent, ()))
                for intent in INTENT_ORDER
            }

        self._idf: dict[str, float] = {}
        self._example_vectors: list[tuple[IntentName, dict[str, float], float]] = []
        self._fit()

    def _fit(self) -> None:
        doc_freq: Counter[str] = Counter()
        raw_docs: list[tuple[IntentName, Counter[str]]] = []

        for intent in INTENT_ORDER:
            for example in self._examples[intent]:
                norm = normalize_text(example)
                feats = _extract_features(norm)
                raw_docs.append((intent, feats))
                for feat in feats:
                    doc_freq[feat] += 1

        total_docs = max(len(raw_docs), 1)
        self._idf = {
            feat: math.log((1.0 + total_docs) / (1.0 + df)) + 1.0
            for feat, df in doc_freq.items()
        }

        self._example_vectors = []
        for intent, feats in raw_docs:
            vec = {f: w * self._idf.get(f, 1.0) for f, w in feats.items()}
            norm = math.sqrt(sum(v * v for v in vec.values()))
            self._example_vectors.append((intent, vec, norm))

    def _similarity_scores(self, text: str) -> dict[IntentName, float]:
        feats = _extract_features(text)
        if not feats:
            return {intent: 0.0 for intent in INTENT_ORDER}

        query_vec = {f: w * self._idf.get(f, 1.0) for f, w in feats.items()}
        query_norm = math.sqrt(sum(v * v for v in query_vec.values()))
        if query_norm == 0.0:
            return {intent: 0.0 for intent in INTENT_ORDER}

        per_intent_sims: dict[IntentName, list[float]] = defaultdict(list)
        for intent, doc_vec, doc_norm in self._example_vectors:
            if doc_norm == 0.0:
                continue
            dot = sum(
                q_val * doc_vec[feat]
                for feat, q_val in query_vec.items()
                if feat in doc_vec
            )
            if dot > 0.0:
                per_intent_sims[intent].append(dot / (query_norm * doc_norm))

        scores: dict[IntentName, float] = {}
        for intent in INTENT_ORDER:
            sims = sorted(per_intent_sims.get(intent, ()), reverse=True)
            top_k = sims[:3]
            scores[intent] = sum(top_k) / len(top_k) if top_k else 0.0
        return scores

    def classify(
        self,
        message: str | None,
        pending_clarification: bool = False,
        candidate_options: tuple[IntentName, ...] | list[IntentName] | None = None,
    ) -> IntentClassification:
        norm = normalize_text(message)
        zero_scores: dict[IntentName, float] = {intent: 0.0 for intent in INTENT_ORDER}

        if not norm:
            return IntentClassification(
                intent=None,
                mode="esclarecimento",
                status="low_confidence",
                confidence=0.0,
                scores=zero_scores,
                candidate_intents=INTENT_ORDER,
                reason="empty_message",
            )

        # Direct clarification / explicit mode selection
        direct = _DIRECT_INTENT_ALIASES.get(norm)
        if direct is not None:
            scores = {intent: (1.0 if intent == direct else 0.0) for intent in INTENT_ORDER}
            return IntentClassification(
                intent=direct,
                mode=direct,
                status="confident",
                confidence=1.0,
                scores=scores,
                reason="direct_intent_selection",
            )

        if pending_clarification:
            options = tuple(candidate_options) if candidate_options else INTENT_ORDER
            if norm in {"1", "2", "3"}:
                idx = int(norm) - 1
                if 0 <= idx < len(options):
                    chosen = options[idx]
                    scores = {intent: (1.0 if intent == chosen else 0.0) for intent in INTENT_ORDER}
                    return IntentClassification(
                        intent=chosen,
                        mode=chosen,
                        status="confident",
                        confidence=1.0,
                        scores=scores,
                        reason="numeric_clarification_selection",
                    )

        # Clause-level analysis for negation and multi-intent detection
        clauses = _split_clauses(message)
        negated_intents: set[IntentName] = set()
        positive_clauses: list[str] = []
        has_correction = any(re.search(p, norm) for p in _CORRECTION_PATTERNS)

        clause_discourse_max: dict[IntentName, float] = {intent: 0.0 for intent in INTENT_ORDER}
        for clause in clauses:
            cues = _score_discourse_cues(clause)
            if _detect_clause_negation(clause):
                # Mark intents explicitly mentioned in negated clause as excluded
                for intent, cue_score in cues.items():
                    if cue_score >= 0.22:
                        negated_intents.add(intent)
                # Also check direct alias tokens in negated clause
                for alias, alias_intent in _DIRECT_INTENT_ALIASES.items():
                    if re.search(rf"\b{re.escape(alias)}\b", clause):
                        negated_intents.add(alias_intent)
            else:
                positive_clauses.append(clause)
                for intent, cue_score in cues.items():
                    clause_discourse_max[intent] = max(clause_discourse_max[intent], cue_score)

        positive_text = " ".join(positive_clauses).strip() or norm
        sim_scores = self._similarity_scores(positive_text)

        combined: dict[IntentName, float] = {}
        for intent in INTENT_ORDER:
            if intent in negated_intents:
                combined[intent] = 0.0
                continue
            sim = sim_scores[intent]
            cue = clause_discourse_max[intent]
            score = min(1.0, 0.62 * sim + 0.72 * cue)
            if has_correction and cue > 0.0:
                score = min(1.0, score + 0.12)
            combined[intent] = round(score, 4)

        ranked = sorted(combined.items(), key=lambda item: item[1], reverse=True)
        top_intent, top_score = ranked[0]
        second_intent, second_score = ranked[1]
        margin = top_score - second_score

        if top_score < MIN_CONFIDENCE_THRESHOLD:
            return IntentClassification(
                intent=None,
                mode="esclarecimento",
                status="low_confidence",
                confidence=top_score,
                scores=combined,
                candidate_intents=INTENT_ORDER,
                negated_intents=tuple(sorted(negated_intents)),
                reason="insufficient_confidence",
            )

        if (
            second_score >= MULTI_INTENT_THRESHOLD
            and margin < AMBIGUITY_MARGIN_THRESHOLD
            and not has_correction
        ):
            candidates = tuple(
                intent for intent, score in ranked if score >= MULTI_INTENT_THRESHOLD
            )
            return IntentClassification(
                intent=None,
                mode="esclarecimento",
                status="ambiguous",
                confidence=top_score,
                scores=combined,
                candidate_intents=candidates,
                negated_intents=tuple(sorted(negated_intents)),
                reason="multiple_competing_intents",
            )

        return IntentClassification(
            intent=top_intent,
            mode=top_intent,
            status="confident",
            confidence=top_score,
            scores=combined,
            candidate_intents=(top_intent,),
            negated_intents=tuple(sorted(negated_intents)),
            reason="clear_intent",
        )


def build_clarification_reply(classification: IntentClassification) -> str:
    options = classification.candidate_intents or INTENT_ORDER
    labels = [
        f"{idx}. **{INTENT_CATALOG[intent]['label']}** (`{intent}`): {INTENT_CATALOG[intent]['description']}"
        for idx, intent in enumerate(options, start=1)
    ]
    options_text = "\n".join(labels)

    if classification.status == "ambiguous" and len(options) >= 2:
        intro = (
            "Percebi mais de uma intenção possível na sua mensagem e não quero direcionar para o modo errado."
        )
    else:
        intro = (
            "Não tenho certeza suficiente sobre como você prefere que eu ajude agora."
        )

    return (
        f"{intro}\n\n"
        f"Você pode esclarecer ou escolher uma das opções abaixo (pelo número ou nome):\n"
        f"{options_text}"
    )


def evaluate_dataset(dataset_path: Path | str | None = None) -> DatasetEvaluationReport:
    path = Path(dataset_path) if dataset_path is not None else DEFAULT_DATASET_PATH
    data = json.loads(path.read_text(encoding="utf-8"))
    version = str(data.get("version", "1.0.0"))
    raw_intents: dict[IntentName, list[str]] = {
        intent: list(data["intents"][intent]) for intent in INTENT_ORDER
    }

    # Leave-one-out evaluation per labeled example
    confusion: dict[IntentName, Counter[str]] = {
        intent: Counter() for intent in INTENT_ORDER
    }
    total = 0
    correct = 0

    for true_intent in INTENT_ORDER:
        examples = raw_intents[true_intent]
        for idx, text in enumerate(examples):
            reduced = {
                intent: (
                    [ex for j, ex in enumerate(raw_intents[intent]) if j != idx]
                    if intent == true_intent
                    else list(raw_intents[intent])
                )
                for intent in INTENT_ORDER
            }
            clf = IntentClassifier(examples_by_intent=reduced, dataset_version=version)
            result = clf.classify(text)
            predicted = result.mode
            confusion[true_intent][predicted] += 1
            total += 1
            if predicted == true_intent:
                correct += 1

    per_intent_metrics: dict[IntentName, IntentMetrics] = {}
    for intent in INTENT_ORDER:
        tp = confusion[intent][intent]
        fp = sum(confusion[other][intent] for other in INTENT_ORDER if other != intent)
        fn = sum(
            count for pred, count in confusion[intent].items() if pred != intent
        )
        precision = tp / (tp + fp) if (tp + fp) > 0 else 0.0
        recall = tp / (tp + fn) if (tp + fn) > 0 else 0.0
        f1 = (
            (2 * precision * recall / (precision + recall))
            if (precision + recall) > 0
            else 0.0
        )
        per_intent_metrics[intent] = IntentMetrics(
            precision=round(precision, 4),
            recall=round(recall, 4),
            f1=round(f1, 4),
            support=len(raw_intents[intent]),
        )

    macro_f1 = sum(m.f1 for m in per_intent_metrics.values()) / len(INTENT_ORDER)
    accuracy = correct / total if total > 0 else 0.0

    # Full classifier for edge cases
    full_clf = IntentClassifier(dataset_path=path)
    edge_cases: dict[str, Any] = data.get("edge_cases", {})

    negation_cases = edge_cases.get("negation", [])
    negation_passed = sum(
        1
        for case in negation_cases
        if (res := full_clf.classify(case["text"])).mode == case["expected_intent"]
        and case["excluded_intent"] in res.negated_intents
    )

    ambiguity_cases = edge_cases.get("ambiguity", [])
    ambiguity_passed = sum(
        1
        for case in ambiguity_cases
        if (res := full_clf.classify(case["text"])).mode == case["expected_mode"]
        and res.status == case["expected_status"]
    )

    multi_cases = edge_cases.get("multi_intent", [])
    multi_passed = sum(
        1
        for case in multi_cases
        if (res := full_clf.classify(case["text"])).mode == case["expected_mode"]
        and res.status == case["expected_status"]
        and set(case["expected_intents"]).issubset(set(res.candidate_intents))
    )

    return DatasetEvaluationReport(
        dataset_version=version,
        accuracy=round(accuracy, 4),
        macro_f1=round(macro_f1, 4),
        per_intent=per_intent_metrics,
        negation_passed=negation_passed,
        negation_total=len(negation_cases),
        ambiguity_passed=ambiguity_passed,
        ambiguity_total=len(ambiguity_cases),
        multi_intent_passed=multi_passed,
        multi_intent_total=len(multi_cases),
    )
