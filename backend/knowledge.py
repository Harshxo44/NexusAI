import csv
import math
import re
from collections import Counter
from dataclasses import dataclass
from pathlib import Path

from backend.storage import StoredDocument

DATASET_NAME = "LLM_QA_Synthetic_Dataset"
DATASET_URL = "https://www.kaggle.com/datasets/pratikdavidson/llm-qa-synthetic-dataset"
DATASET_SOURCE = f"Kaggle: {DATASET_NAME} by pratikdavidson (CC0 1.0) — {DATASET_URL}"
DATASET_PATH = Path(__file__).resolve().parent.parent / "data" / "llm_qa_synthetic_dataset.csv"

_STOP_WORDS = {
    "a", "an", "and", "are", "as", "at", "be", "by", "can", "define", "do", "does",
    "for", "from", "give", "how", "in", "is", "it", "me", "of", "on", "or", "the",
    "their", "this", "to", "use", "was", "what", "when", "where", "which", "who",
    "why", "with", "would",
}
_ALIASES = {
    "llms": {"llm"},
    "llm": {"llms", "large", "language", "model"},
    "rag": {"retrieval", "augmented", "generation"},
}
_DOCUMENT_OVERVIEW_TERMS = {"attached", "document", "file", "overview", "pdf", "summarize", "summary"}


def _terms(text: str) -> set[str]:
    tokens = {
        token
        for token in re.findall(r"[a-z0-9]+", text.lower())
        if token not in _STOP_WORDS and len(token) > 1
    }
    expanded = set(tokens)
    for token in tokens:
        expanded.update(_ALIASES.get(token, set()))
    return expanded


@dataclass(frozen=True)
class QAMatch:
    question: str
    answer: str
    score: float


class KaggleKnowledgeBase:
    def __init__(self, dataset_path: Path = DATASET_PATH) -> None:
        with dataset_path.open(encoding="utf-8-sig", newline="") as csv_file:
            self.entries = list(csv.DictReader(csv_file))
        if not self.entries or not {"Question", "Answer"}.issubset(self.entries[0]):
            raise ValueError(f"Invalid Kaggle Q&A dataset: {dataset_path}")

    def search(self, query: str, limit: int = 3) -> list[QAMatch]:
        query_terms = _terms(query)
        if not query_terms:
            return []
        matches: list[QAMatch] = []
        for entry in self.entries:
            question = entry["Question"]
            answer = entry["Answer"]
            question_terms = _terms(question)
            overlap = len(query_terms & (question_terms | _terms(answer)))
            if not overlap:
                continue
            score = overlap / len(query_terms)
            if question.lower().rstrip("?") in query.lower():
                score += 0.5
            matches.append(QAMatch(question, answer, score))
        return sorted(matches, key=lambda match: match.score, reverse=True)[:limit]


@dataclass(frozen=True)
class PDFPassage:
    filename: str
    page_number: int
    text: str
    score: float

    @property
    def citation(self) -> str:
        return f"{self.filename}, p. {self.page_number}"


def search_documents(
    query: str,
    documents: list[StoredDocument],
    limit: int = 5,
) -> list[PDFPassage]:
    query_terms = _terms(query)
    if not documents:
        return []
    passages: list[PDFPassage] = []
    for document in documents:
        for page_number, page_text in enumerate(document.pages, start=1):
            for paragraph in re.split(r"\n\s*\n", page_text):
                compact = " ".join(paragraph.split())
                if not compact:
                    continue
                pieces = [
                    compact[index : index + 1200]
                    for index in range(0, len(compact), 1000)
                ]
                for piece in pieces:
                    piece_terms = _terms(piece)
                    overlap = len(query_terms & piece_terms)
                    if overlap:
                        passages.append(
                            PDFPassage(
                                document.filename,
                                page_number,
                                piece,
                                overlap / max(1, len(query_terms)),
                            )
                        )
    if not passages and query_terms & _DOCUMENT_OVERVIEW_TERMS:
        for document in documents:
            for page_number, page_text in enumerate(document.pages, start=1):
                for paragraph in re.split(r"\n\s*\n", page_text):
                    compact = " ".join(paragraph.split())
                    if compact:
                        passages.append(
                            PDFPassage(
                                document.filename,
                                page_number,
                                compact[:1200],
                                0,
                            )
                        )
                        if len(passages) >= limit:
                            return passages
    return sorted(passages, key=lambda passage: passage.score, reverse=True)[:limit]


def summarize_documents(
    documents: list[StoredDocument],
    limit: int = 5,
) -> list[PDFPassage]:
    candidates: list[PDFPassage] = []
    for document in documents:
        for page_number, page_text in enumerate(document.pages, start=1):
            normalized = " ".join(page_text.split())
            for sentence in re.split(r"(?<=[.!?])\s+", normalized):
                sentence = sentence.strip()
                if sentence:
                    candidates.append(PDFPassage(document.filename, page_number, sentence, 0))

    if not candidates:
        return []

    term_counts = Counter(
        term
        for candidate in candidates
        for term in _terms(candidate.text)
    )
    ranked = []
    for candidate in candidates:
        terms = _terms(candidate.text)
        score = sum(term_counts[term] for term in terms) / math.sqrt(max(1, len(terms)))
        ranked.append(
            PDFPassage(
                candidate.filename,
                candidate.page_number,
                candidate.text[:500],
                score,
            )
        )
    return sorted(ranked, key=lambda passage: passage.score, reverse=True)[:limit]
