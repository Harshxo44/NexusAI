from backend.knowledge import KaggleKnowledgeBase, search_documents
from backend.storage import StoredDocument


def test_kaggle_knowledge_finds_a_basic_llm_answer():
    matches = KaggleKnowledgeBase().search("What is tokenization in NLP?")
    assert matches
    assert "Tokenization" in matches[0].answer
    assert matches[0].score >= 0.3


def test_pdf_retrieval_returns_matching_page_citation():
    document = StoredDocument(
        id="doc-1",
        session_id="session-1",
        filename="service-guide.pdf",
        page_count=2,
        pages=["General introduction.", "Service hours are 9 am to 5 pm on weekdays."],
        uploaded_at="2026-01-01T00:00:00+00:00",
    )
    passages = search_documents("What are the service hours?", [document])
    assert passages
    assert passages[0].citation == "service-guide.pdf, p. 2"
