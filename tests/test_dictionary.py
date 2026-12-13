import sqlite3
import zipfile
from uuid import uuid4

from fastapi.testclient import TestClient

import backend.main as main
from backend.dictionary import DictionaryStore
from backend.dictionary_ingest import import_wordnet_archive


def _write_wordnet_archive(path):
    files = {
        "wordnet/data.noun": "\n".join(
            [
                '00000001 03 n 02 bank 0 depository_financial_institution 0 00 | a financial institution; "the bank approved it"',
                '00000002 03 n 01 bank 0 00 | sloping land beside a body of water; "they walked along the bank"',
                '00000002 03 n 01 bank 0 00 | sloping land beside a body of water; "they walked along the bank"',
            ]
        ),
        "wordnet/data.verb": (
            '00000020 29 v 01 bank 0 00 0 | to bank an aircraft\n'
        ),
        "wordnet/data.adj": "\n".join(
            [
                '00000010 00 a 01 generous 0 1 ! 00000011 a 0101 | willing to give freely; "a generous donor"',
                '00000011 00 a 01 stingy 0 1 ! 00000010 a 0101 | unwilling to give freely; "a stingy donor"',
                '00000012 00 s 02 galore(ip) 0 galore(a) 0 00 | in great numbers; "we had galore"',
            ]
        ),
        "wordnet/data.adv": '00000030 02 r 01 quickly 0 00 | with rapid movements\n',
        "wordnet/index.sense": "\n".join(
            [
                "bank%1:14:00:: 00000001 1 20",
                "depository_financial_institution%1:14:00:: 00000001 1 0",
                "bank%1:17:00:: 00000002 2 4",
                "bank%2:38:00:: 00000020 1 0",
                "generous%3:00:00:: 00000010 1 0",
                "stingy%3:00:00:: 00000011 1 0",
                "galore(ip)%5:00:00:galore:00 00000012 1 0",
                "quickly%4:02:00:: 00000030 1 0",
            ]
        ),
        "wordnet/LICENSE": "WordNet 3.0 test license notice.",
    }
    with zipfile.ZipFile(path, "w", compression=zipfile.ZIP_DEFLATED) as archive:
        for name, content in files.items():
            archive.writestr(name, content)


def test_wordnet_ingestion_preserves_senses_examples_and_antonyms(tmp_path):
    archive_path = tmp_path / "wordnet.zip"
    database_path = tmp_path / "dictionary.sqlite3"
    _write_wordnet_archive(archive_path)

    report = import_wordnet_archive(archive_path, database_path)
    store = DictionaryStore(database_path)

    assert store.is_ready()
    assert report == {"synsets": 7, "lemmas": 9, "antonyms": 2}

    bank = store.lookup("BANK")
    assert bank is not None
    assert bank.total_senses == 3
    assert len(bank.senses) == 3
    assert bank.senses[0].part_of_speech == "noun"
    assert bank.senses[0].definition == "a financial institution"
    assert bank.senses[0].examples == ["the bank approved it"]
    assert bank.senses[0].synonyms == ["depository financial institution"]
    assert bank.senses[1].definition == "sloping land beside a body of water"
    assert any(sense.part_of_speech == "verb" for sense in bank.senses)

    generous = store.lookup("generous")
    assert generous is not None
    assert generous.senses[0].antonyms == ["stingy"]
    galore = store.lookup("galore")
    assert galore is not None
    assert galore.total_senses == 1
    assert galore.senses[0].synonyms == []
    with sqlite3.connect(database_path) as connection:
        license_text = connection.execute(
            "SELECT value FROM dictionary_metadata WHERE key = 'license_text'"
        ).fetchone()[0]
    assert "WordNet 3.0 test license notice." == license_text


def test_wordnet_import_is_repeatable_and_dictionary_api_is_offline(tmp_path, monkeypatch):
    archive_path = tmp_path / "wordnet.zip"
    database_path = tmp_path / "dictionary.sqlite3"
    _write_wordnet_archive(archive_path)
    import_wordnet_archive(archive_path, database_path)
    second_import = import_wordnet_archive(archive_path, database_path)
    monkeypatch.setattr(main, "dictionary_store", DictionaryStore(database_path))
    monkeypatch.setattr(main, "llm", None)

    with TestClient(main.app) as client:
        response = client.get("/dictionary/generous")
        missing = client.get(f"/dictionary/notaword-{uuid4().hex}")

    assert second_import == {"synsets": 7, "lemmas": 9, "antonyms": 2}
    assert response.status_code == 200
    assert response.json()["source"] == "Princeton WordNet"
    assert response.json()["senses"][0]["antonyms"] == ["stingy"]
    assert missing.status_code == 404


def test_dictionary_api_reports_when_wordnet_is_not_ingested(tmp_path, monkeypatch):
    monkeypatch.setattr(
        main,
        "dictionary_store",
        DictionaryStore(tmp_path / "empty.sqlite3"),
    )

    with TestClient(main.app) as client:
        response = client.get("/dictionary/bank")

    assert response.status_code == 503
    assert "backend.dictionary_ingest" in response.json()["detail"]
