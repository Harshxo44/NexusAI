import json
import sqlite3
from dataclasses import dataclass
from pathlib import Path


@dataclass(frozen=True)
class StoredDocument:
    id: str
    session_id: str
    filename: str
    page_count: int
    pages: list[str]
    uploaded_at: str


class DocumentStore:
    def __init__(self, path: Path) -> None:
        self.path = path
        self.path.parent.mkdir(parents=True, exist_ok=True)
        with sqlite3.connect(self.path) as connection:
            connection.execute(
                """
                CREATE TABLE IF NOT EXISTS documents (
                    id TEXT PRIMARY KEY,
                    session_id TEXT NOT NULL,
                    filename TEXT NOT NULL,
                    pages_json TEXT NOT NULL,
                    page_count INTEGER NOT NULL,
                    uploaded_at TEXT NOT NULL
                )
                """
            )

    def add(
        self,
        document_id: str,
        session_id: str,
        filename: str,
        pages: list[str],
        uploaded_at: str,
    ) -> None:
        with sqlite3.connect(self.path) as connection:
            connection.execute(
                """
                INSERT INTO documents (id, session_id, filename, pages_json, page_count, uploaded_at)
                VALUES (?, ?, ?, ?, ?, ?)
                """,
                (document_id, session_id, filename, json.dumps(pages), len(pages), uploaded_at),
            )

    def list_for_session(self, session_id: str) -> list[dict[str, str | int]]:
        with sqlite3.connect(self.path) as connection:
            rows = connection.execute(
                """
                SELECT id, filename, page_count, uploaded_at
                FROM documents WHERE session_id = ? ORDER BY uploaded_at DESC
                """,
                (session_id,),
            ).fetchall()
        return [
            {"id": row[0], "filename": row[1], "page_count": row[2], "uploaded_at": row[3]}
            for row in rows
        ]

    def get_for_session(self, session_id: str, document_ids: list[str]) -> list[StoredDocument]:
        if not document_ids:
            return []
        placeholders = ",".join("?" for _ in document_ids)
        with sqlite3.connect(self.path) as connection:
            rows = connection.execute(
                f"""
                SELECT id, session_id, filename, pages_json, page_count, uploaded_at
                FROM documents
                WHERE session_id = ? AND id IN ({placeholders})
                """,
                (session_id, *document_ids),
            ).fetchall()
        return [
            StoredDocument(
                id=row[0],
                session_id=row[1],
                filename=row[2],
                pages=json.loads(row[3]),
                page_count=row[4],
                uploaded_at=row[5],
            )
            for row in rows
        ]

    def delete_for_session(self, session_id: str, document_id: str) -> bool:
        with sqlite3.connect(self.path) as connection:
            cursor = connection.execute(
                "DELETE FROM documents WHERE id = ? AND session_id = ?",
                (document_id, session_id),
            )
            return cursor.rowcount > 0
