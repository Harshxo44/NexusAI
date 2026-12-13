from uuid import uuid4

from fastapi.testclient import TestClient

import backend.main as main
from backend.storage import DocumentStore


def _text_pdf() -> bytes:
    content_stream = b"BT /F1 12 Tf 20 100 Td (Service hours are 9 am to 5 pm on weekdays.) Tj ET"
    objects = [
        b"<< /Type /Catalog /Pages 2 0 R >>",
        b"<< /Type /Pages /Kids [3 0 R] /Count 1 >>",
        b"<< /Type /Page /Parent 2 0 R /MediaBox [0 0 300 300] /Resources << /Font << /F1 4 0 R >> >> /Contents 5 0 R >>",
        b"<< /Type /Font /Subtype /Type1 /BaseFont /Helvetica >>",
        b"<< /Length " + str(len(content_stream)).encode() + b" >>\nstream\n"
        + content_stream
        + b"\nendstream",
    ]
    pdf = bytearray(b"%PDF-1.4\n")
    offsets = [0]
    for index, obj in enumerate(objects, start=1):
        offsets.append(len(pdf))
        pdf.extend(f"{index} 0 obj\n".encode() + obj + b"\nendobj\n")
    xref_offset = len(pdf)
    pdf.extend(f"xref\n0 {len(offsets)}\n0000000000 65535 f \n".encode())
    for offset in offsets[1:]:
        pdf.extend(f"{offset:010d} 00000 n \n".encode())
    pdf.extend(
        f"trailer\n<< /Size {len(offsets)} /Root 1 0 R >>\nstartxref\n{xref_offset}\n%%EOF\n".encode()
    )
    return bytes(pdf)


def test_pdf_upload_is_searchable_only_in_its_chat(tmp_path, monkeypatch):
    monkeypatch.setattr(main, "document_store", DocumentStore(tmp_path / "test.sqlite3"))
    session_id = str(uuid4())
    other_session_id = str(uuid4())

    with TestClient(main.app) as client:
        upload = client.post(
            "/documents",
            data={"session_id": session_id},
            files={"file": ("service-guide.pdf", _text_pdf(), "application/pdf")},
        )
        assert upload.status_code == 201
        document_id = upload.json()["id"]

        result = client.post(
            "/chat",
            json={
                "provider": "local",
                "session_id": session_id,
                "document_ids": [document_id],
                "messages": [{"role": "user", "content": "What are the service hours?"}],
            },
        )
        assert result.status_code == 200
        assert "9 am to 5 pm" in result.json()["content"]
        assert result.json()["sources"] == ["service-guide.pdf, p. 1"]

        other_documents = client.get(
            "/documents",
            params={"session_id": other_session_id},
        )
        assert other_documents.json()["documents"] == []

        cross_session_chat = client.post(
            "/chat",
            json={
                "provider": "local",
                "session_id": other_session_id,
                "document_ids": [document_id],
                "messages": [{"role": "user", "content": "What are the service hours?"}],
            },
        )
        assert cross_session_chat.status_code == 404

        deleted = client.delete(
            f"/documents/{document_id}",
            params={"session_id": session_id},
        )
        assert deleted.status_code == 204


def test_local_kaggle_provider_answers_without_an_api_call():
    with TestClient(main.app) as client:
        response = client.post(
            "/chat",
            json={
                "provider": "local",
                "messages": [{"role": "user", "content": "What is tokenization in NLP?"}],
            },
        )
    assert response.status_code == 200
    assert response.json()["provider"] == "local"
    assert "Tokenization" in response.json()["content"]
    assert "Kaggle" in response.json()["sources"][0]


def test_local_provider_extracts_summary_for_pdf_request(tmp_path, monkeypatch):
    monkeypatch.setattr(main, "document_store", DocumentStore(tmp_path / "test.sqlite3"))
    session_id = str(uuid4())

    with TestClient(main.app) as client:
        upload = client.post(
            "/documents",
            data={"session_id": session_id},
            files={"file": ("service-guide.pdf", _text_pdf(), "application/pdf")},
        )
        document_id = upload.json()["id"]
        response = client.post(
            "/chat",
            json={
                "provider": "local",
                "session_id": session_id,
                "document_ids": [document_id],
                "messages": [{"role": "user", "content": "Summarize this PDF"}],
            },
        )

    assert response.status_code == 200
    assert response.json()["content"].startswith("- ")
    assert "9 am to 5 pm" in response.json()["content"]
    assert response.json()["sources"] == ["service-guide.pdf, p. 1"]


def test_local_provider_reports_when_no_source_matches():
    with TestClient(main.app) as client:
        response = client.post(
            "/chat",
            json={
                "provider": "local",
                "messages": [{"role": "user", "content": "What is the capital of France?"}],
            },
        )
    assert response.status_code == 404


def test_pdf_upload_rejects_non_pdf_content():
    with TestClient(main.app) as client:
        response = client.post(
            "/documents",
            data={"session_id": str(uuid4())},
            files={"file": ("not-a-pdf.pdf", b"not a pdf", "application/pdf")},
        )
    assert response.status_code == 415


def test_pdf_upload_accepts_header_within_first_1024_bytes():
    with TestClient(main.app) as client:
        response = client.post(
            "/documents",
            data={"session_id": str(uuid4())},
            files={"file": ("service-guide.pdf", b"\xef\xbb\xbf" + _text_pdf(), "application/pdf")},
        )
    assert response.status_code == 201
