from datetime import UTC, datetime
from hashlib import sha256

from langchain_core.messages import AIMessage

from pramaan.data.providers.filings import FilingSnapshotProvider
from pramaan.db.repo import connect, init_db, upsert_document, upsert_passage
from pramaan.domain.ids import document_id, passage_id
from pramaan.domain.models import Document, Passage
from pramaan.eval.qa import (
    BaselineQa,
    QaAnswer,
    QaCitation,
    QaQuestion,
    RetrievalQa,
    answer_matches,
    evaluate_qa,
    load_questions,
    parse_answer,
    search_query,
)

NOW = datetime(2026, 12, 9, 12, 0, tzinfo=UTC)
SYMBOL = "DEMO.NS"


class FakeModel:
    def __init__(self, text: str) -> None:
        self._text = text

    def invoke(self, input: str) -> AIMessage:
        return AIMessage(content=self._text)


def a_question(*, answerable: bool = True, doc: str = "doc_0123456789abcdef"):
    return QaQuestion(
        id="q1",
        question="What was revenue?",
        gold_answer="1200" if answerable else "",
        gold_doc=doc if answerable else None,
        gold_page=1 if answerable else None,
        answerable=answerable,
    )


def a_doc() -> Document:
    text = "Revenue was 1200 crore."
    digest = sha256(text.encode("utf-8")).hexdigest()
    return Document(
        id=document_id("snapshot", "https://example.test/q2", digest),
        tier="exchange_filing",
        source="snapshot",
        url="https://example.test/q2",
        title="Demo Q2 results",
        symbols=(SYMBOL,),
        published_at=NOW,
        fetched_at=NOW,
        content_hash=digest,
        mime="text/plain",
        text=text,
    )


def test_qa_suite_has_40_questions():
    questions = load_questions("eval/filing_qa/questions.jsonl")

    assert len(questions) == 40
    assert len({question.id for question in questions}) == 40
    assert all(question.gold_doc is not None for question in questions if question.answerable)
    assert all(question.gold_doc is None for question in questions if not question.answerable)


def test_gold_refs_exist_in_the_snapshot():
    documents = []
    for path in (
        "data/snapshots/demo/filings.jsonl",
        "data/snapshots/demo/tables.jsonl",
    ):
        documents.extend(FilingSnapshotProvider(path).fetch(SYMBOL, NOW).documents)
    doc_ids = {document.id for document in documents}
    questions = load_questions("eval/filing_qa/questions.jsonl")

    assert all(question.gold_doc in doc_ids for question in questions if question.answerable)


def test_answer_matches_numbers_and_phrases():
    assert answer_matches("1200", "1,200 crore")
    assert answer_matches("12", "12 percent")
    assert not answer_matches("1200", "1070")
    assert answer_matches("yes", "Yes.")


def test_parse_answer_drops_unknown_citations():
    answer = parse_answer(
        '{"answer":"1200","citations":[{"doc_id":"doc_0123456789abcdef"},'
        '{"doc_id":"doc_ffffffffffffffff"}]}',
        {"doc_0123456789abcdef"},
    )

    assert answer.answer == "1200"
    assert [citation.doc_id for citation in answer.citations] == ["doc_0123456789abcdef"]


def test_parse_answer_treats_not_provided_as_refused():
    answer = parse_answer('{"answer":"Not provided","citations":[]}', set())

    assert answer.refused is True


def test_evaluate_qa_scores_answers_and_citations():
    questions = (a_question(), a_question(answerable=False))
    answers = (
        QaAnswer(
            answer="1200",
            citations=(QaCitation(doc_id="doc_0123456789abcdef", page=1),),
        ),
        QaAnswer(refused=True),
    )

    report = evaluate_qa(questions, answers)

    assert report.n == 2
    assert report.accuracy == 1
    assert report.citation_precision == 1
    assert report.citation_recall == 1
    assert report.refused == 1


def test_retrieval_qa_answers_from_a_passage(tmp_path):
    conn = connect(tmp_path / "qa.db")
    init_db(conn)
    document = a_doc()
    passage = Passage(
        id=passage_id(document.id, 0, len(document.text)),
        doc_id=document.id,
        char_start=0,
        char_end=len(document.text),
        text=document.text,
    )
    upsert_document(conn, document)
    upsert_passage(conn, passage)
    model = FakeModel(f'{{"answer":"1200","citations":[{{"doc_id":"{document.id}"}}]}}')

    answer = RetrievalQa(conn, model, SYMBOL, NOW).answer(a_question())

    assert answer.answer == "1200"
    assert answer.citations[0].doc_id == document.id


def test_baseline_qa_uses_all_documents(tmp_path):
    conn = connect(tmp_path / "qa.db")
    init_db(conn)
    document = a_doc()
    upsert_document(conn, document)
    model = FakeModel(f'{{"answer":"1200","citations":[{{"doc_id":"{document.id}"}}]}}')

    answer = BaselineQa(conn, model, SYMBOL, NOW).answer(a_question())

    assert answer.answer == "1200"
    assert answer.citations[0].doc_id == document.id


def test_search_query_keeps_content_words():
    assert search_query("What was revenue in the Q2 results?") == "revenue OR q2 OR results"


def test_search_query_expands_earnings_per_share():
    assert search_query("What is the earnings per share?") == "earnings OR per OR share OR eps"
