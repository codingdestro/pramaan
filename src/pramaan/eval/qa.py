"""Filing QA evaluation over retrieved passages."""

import re
import sqlite3
from collections.abc import Sequence
from datetime import datetime
from pathlib import Path

from pydantic import Field, model_validator

from pramaan.agents.base import ChatInvoker
from pramaan.db.repo import get_document, route_documents
from pramaan.domain.models import Contract, DocId, Symbol
from pramaan.retrieval.retrieve import Retriever
from pramaan.util.json import parse_json_object

STOPWORDS = {
    "what",
    "was",
    "were",
    "is",
    "are",
    "the",
    "a",
    "an",
    "did",
    "do",
    "does",
    "for",
    "of",
    "in",
    "on",
    "to",
    "and",
    "or",
    "how",
    "many",
    "which",
    "who",
    "when",
    "where",
    "why",
    "company",
    "report",
    "reported",
    "figure",
    "show",
    "shows",
    "give",
    "gave",
}
REFUSALS = (
    "not provided",
    "not available",
    "not mentioned",
    "not disclosed",
    "cannot",
    "unknown",
    "no information",
    "insufficient",
)


class QaQuestion(Contract):
    id: str = Field(min_length=1)
    question: str = Field(min_length=1)
    gold_answer: str
    gold_doc: DocId | None = None
    gold_page: int | None = Field(default=None, ge=1)
    answerable: bool = True

    @model_validator(mode="after")
    def _gold_matches_answerability(self) -> "QaQuestion":
        if self.answerable and not self.gold_answer:
            raise ValueError("answerable questions need a gold answer")
        if self.answerable and self.gold_doc is None:
            raise ValueError("answerable questions need a gold doc")
        if not self.answerable and self.gold_doc is not None:
            raise ValueError("unanswerable questions cannot cite a gold doc")
        return self


class QaCitation(Contract):
    doc_id: DocId
    page: int | None = Field(default=None, ge=1)


class QaAnswer(Contract):
    answer: str = ""
    citations: tuple[QaCitation, ...] = ()
    refused: bool = False


class QaOutcome(Contract):
    question_id: str
    correct: bool
    citation_precision: float = Field(ge=0, le=1)
    citation_recall: float = Field(ge=0, le=1)
    refused: bool


class QaReport(Contract):
    accuracy: float = Field(ge=0, le=1)
    citation_precision: float = Field(ge=0, le=1)
    citation_recall: float = Field(ge=0, le=1)
    n: int = Field(ge=0)
    refused: int = Field(ge=0)
    outcomes: tuple[QaOutcome, ...] = ()


def load_questions(path: str | Path) -> tuple[QaQuestion, ...]:
    return tuple(
        QaQuestion.model_validate_json(line)
        for line in Path(path).read_text(encoding="utf-8").splitlines()
        if line.strip()
    )


def search_query(question: str) -> str:
    terms = [
        word
        for word in re.findall(r"[a-z0-9]+", question.lower())
        if word not in STOPWORDS and len(word) > 1
    ]
    if "earnings" in terms and "share" in terms:
        terms.append("eps")
    return " OR ".join(dict.fromkeys(terms)) or question.lower()


def _first_number(text: str) -> float | None:
    match = re.search(r"-?\d+(?:\.\d+)?", text.replace(",", ""))
    return None if match is None else float(match.group(0))


def _normalise(text: str) -> str:
    return re.sub(r"[^a-z0-9.]+", " ", text.lower()).strip()


def answer_matches(gold: str, answer: str) -> bool:
    gold_number = _first_number(gold)
    answer_number = _first_number(answer)
    if gold_number is not None and answer_number is not None:
        return abs(gold_number - answer_number) <= max(0.01, abs(gold_number) * 0.001)
    normalised_gold = _normalise(gold)
    normalised_answer = _normalise(answer)
    return bool(normalised_gold) and (
        normalised_gold in normalised_answer or normalised_answer in normalised_gold
    )


def parse_answer(text: str, allowed_docs: set[str]) -> QaAnswer:
    try:
        payload = parse_json_object(text)
    except ValueError:
        return QaAnswer(refused=True)
    raw_answer = payload.get("answer")
    answer = raw_answer.strip() if isinstance(raw_answer, str) else ""
    refused = not answer or any(phrase in answer.lower() for phrase in REFUSALS)
    if refused:
        return QaAnswer(refused=True)
    citations: list[QaCitation] = []
    raw_citations = payload.get("citations")
    if isinstance(raw_citations, list):
        for item in raw_citations:
            if not isinstance(item, dict):
                continue
            doc_id = str(item.get("doc_id", ""))
            if doc_id not in allowed_docs:
                continue
            page = item.get("page")
            citations.append(
                QaCitation(
                    doc_id=doc_id,
                    page=page if isinstance(page, int) and page > 0 else None,
                )
            )
    return QaAnswer(answer=answer, citations=tuple(citations))


def evaluate_qa(questions: Sequence[QaQuestion], answers: Sequence[QaAnswer]) -> QaReport:
    outcomes: list[QaOutcome] = []
    for question, answer in zip(questions, answers, strict=True):
        cited = {citation.doc_id for citation in answer.citations}
        if not question.answerable:
            correct = answer.refused
            precision = 1.0 if not cited else 0.0
            recall = 1.0
        else:
            gold = {question.gold_doc} if question.gold_doc else set()
            correct = not answer.refused and answer_matches(question.gold_answer, answer.answer)
            precision = len(cited & gold) / len(cited) if cited else 0.0
            recall = len(cited & gold) / len(gold) if gold else 1.0
        outcomes.append(
            QaOutcome(
                question_id=question.id,
                correct=correct,
                citation_precision=precision,
                citation_recall=recall,
                refused=answer.refused,
            )
        )
    n = len(outcomes)
    if n == 0:
        return QaReport(
            accuracy=0.0,
            citation_precision=0.0,
            citation_recall=0.0,
            n=0,
            refused=0,
        )
    return QaReport(
        accuracy=sum(1 for outcome in outcomes if outcome.correct) / n,
        citation_precision=sum(outcome.citation_precision for outcome in outcomes) / n,
        citation_recall=sum(outcome.citation_recall for outcome in outcomes) / n,
        n=n,
        refused=sum(1 for outcome in outcomes if outcome.refused),
        outcomes=tuple(outcomes),
    )


def _source_context(conn: sqlite3.Connection, doc_ids: Sequence[str]) -> str:
    blocks: list[str] = []
    for doc_id in doc_ids:
        document = get_document(conn, doc_id)
        title = document.title if document else doc_id
        published = document.published_at.date().isoformat() if document else "unknown"
        blocks.append(
            f"[{doc_id}] title={title!r} published={published}\n{document.text if document else ''}"
        )
    return "\n\n".join(blocks)


def _qa_prompt(question: str, context: str) -> str:
    return (
        "Answer the question using only the sources below. "
        "Return one JSON object and nothing else: "
        '{"answer":"...","citations":[{"doc_id":"doc_...","page":1}]}. '
        "If the sources do not answer it, return "
        '{"answer":"","citations":[]}. Never use outside knowledge. '
        "Keep the answer to a short number or phrase. "
        f"Sources:\n{context}\nQuestion: {question}"
    )


class RetrievalQa:
    def __init__(
        self,
        conn: sqlite3.Connection,
        model: ChatInvoker,
        symbol: Symbol,
        as_of: datetime,
        *,
        limit: int = 6,
    ) -> None:
        self._conn = conn
        self._model = model
        self._symbol = symbol
        self._as_of = as_of
        self._limit = limit
        self._retriever = Retriever(conn, per_document=3, total=40)

    def answer(self, question: QaQuestion) -> QaAnswer:
        passages = self._retriever.search(
            self._symbol, search_query(question.question), self._as_of
        )[: self._limit]
        if not passages:
            return QaAnswer(refused=True)
        context = _source_context(self._conn, [passage.doc_id for passage in passages])
        response = self._model.invoke(_qa_prompt(question.question, context))
        return parse_answer(str(response.content), {passage.doc_id for passage in passages})


class BaselineQa:
    def __init__(
        self,
        conn: sqlite3.Connection,
        model: ChatInvoker,
        symbol: Symbol,
        as_of: datetime,
    ) -> None:
        self._model = model
        documents = route_documents(conn, symbol, as_of)
        self._allowed = {document.id for document in documents}
        self._context = _source_context(conn, [document.id for document in documents])

    def answer(self, question: QaQuestion) -> QaAnswer:
        if not self._context:
            return QaAnswer(refused=True)
        response = self._model.invoke(_qa_prompt(question.question, self._context))
        return parse_answer(str(response.content), self._allowed)
