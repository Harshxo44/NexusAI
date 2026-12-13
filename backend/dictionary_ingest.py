import hashlib
import io
import json
import re
import sqlite3
import urllib.request
import zipfile
from datetime import datetime, timezone
from pathlib import Path
from typing import TextIO

from backend.dictionary import normalize_word

WORDNET_VERSION = "3.0"
WORDNET_URL = "https://raw.githubusercontent.com/nltk/nltk_data/gh-pages/packages/corpora/wordnet.zip"
WORDNET_SHA256 = "cbda5ea6eef7f36a97a43d4a75f85e07fccbb4f23657d27b4ccbc93e2646ab59"
WORDNET_ARCHIVE_BYTES = 10_775_600
WORDNET_ROOT = Path(__file__).resolve().parent.parent / ".nexusai"
WORDNET_ARCHIVE_PATH = WORDNET_ROOT / "datasets" / "wordnet.zip"
DATABASE_PATH = WORDNET_ROOT / "nexusai.sqlite3"
_DATA_FILES = ("data.noun", "data.verb", "data.adj", "data.adv")
_SENSE_POSITIONS = {"1": "n", "2": "v", "3": "a", "4": "r", "5": "s"}


def _sha256_file(path: Path) -> str:
    digest = hashlib.sha256()
    with path.open("rb") as source:
        for chunk in iter(lambda: source.read(1024 * 1024), b""):
            digest.update(chunk)
    return digest.hexdigest()


def ensure_wordnet_archive(path: Path = WORDNET_ARCHIVE_PATH) -> Path:
    if path.is_file():
        if path.stat().st_size != WORDNET_ARCHIVE_BYTES or _sha256_file(path) != WORDNET_SHA256:
            raise ValueError(f"Existing WordNet archive failed verification: {path}")
        return path

    path.parent.mkdir(parents=True, exist_ok=True)
    temporary_path = path.with_suffix(path.suffix + ".part")
    digest = hashlib.sha256()
    byte_count = 0
    request = urllib.request.Request(
        WORDNET_URL,
        headers={"User-Agent": "NexusAI WordNet importer"},
    )
    try:
        with urllib.request.urlopen(request, timeout=60) as response:
            with temporary_path.open("wb") as target:
                while chunk := response.read(1024 * 1024):
                    byte_count += len(chunk)
                    if byte_count > WORDNET_ARCHIVE_BYTES:
                        raise ValueError("WordNet download exceeded the verified archive size.")
                    digest.update(chunk)
                    target.write(chunk)
        if byte_count != WORDNET_ARCHIVE_BYTES or digest.hexdigest() != WORDNET_SHA256:
            raise ValueError("WordNet download did not match the verified size and SHA-256.")
        temporary_path.replace(path)
    finally:
        if temporary_path.exists():
            temporary_path.unlink()
    return path


def _archive_member(archive: zipfile.ZipFile, basename: str) -> str:
    matches = [
        name for name in archive.namelist()
        if Path(name).name.casefold() == basename.casefold()
    ]
    if len(matches) != 1:
        raise ValueError(f"Expected one {basename} file in the WordNet archive.")
    return matches[0]


def _parse_data_line(
    line: str,
    member: str,
    line_number: int,
) -> tuple[str, str, str, list[str], list[tuple[int, str, int]], list[str]]:
    record, separator, gloss = line.partition("|")
    fields = record.split()
    if not separator or len(fields) < 5:
        raise ValueError(f"Malformed WordNet record at {member}:{line_number}.")

    offset, _lex_file, pos = fields[:3]
    word_count = int(fields[3], 16)
    cursor = 4
    lemmas: list[str] = []
    for _ in range(word_count):
        if cursor + 1 >= len(fields):
            raise ValueError(f"Malformed lemma list at {member}:{line_number}.")
        lemmas.append(fields[cursor])
        cursor += 2

    if cursor >= len(fields):
        raise ValueError(f"Missing pointer count at {member}:{line_number}.")
    pointer_count = int(fields[cursor])
    cursor += 1
    antonym_links: list[tuple[int, str, int]] = []
    for _ in range(pointer_count):
        if cursor + 3 >= len(fields):
            raise ValueError(f"Malformed pointer list at {member}:{line_number}.")
        symbol, target_offset, target_pos, source_target = fields[cursor : cursor + 4]
        if symbol == "!" and len(source_target) == 4:
            source_index = int(source_target[:2], 16)
            target_index = int(source_target[2:], 16)
            if source_index and target_index:
                antonym_links.append(
                    (source_index, f"{target_pos}:{target_offset}", target_index)
                )
        cursor += 4

    examples = re.findall(r'"((?:[^"\\]|\\.)*)"', gloss)
    definition = re.sub(r';\s*".*$', "", gloss).strip()
    if not lemmas or not definition:
        raise ValueError(f"WordNet record is missing a lemma or definition at {member}:{line_number}.")
    return f"{pos}:{offset}", pos, definition, lemmas, antonym_links, examples


def _parse_sense_index_line(line: str, member: str, line_number: int) -> tuple[str, str, int, int]:
    fields = line.split()
    if len(fields) != 4 or "%" not in fields[0]:
        raise ValueError(f"Malformed WordNet sense index at {member}:{line_number}.")
    lemma, sense_key = fields[0].split("%", 1)
    pos_code = sense_key.split(":", 1)[0]
    pos = _SENSE_POSITIONS.get(pos_code)
    if pos is None:
        raise ValueError(f"Unknown part of speech in {member}:{line_number}.")
    sense_order, tag_count = int(fields[2]), int(fields[3])
    return f"{pos}:{fields[1]}", normalize_word(lemma), sense_order, tag_count


def _read_wordnet_member(archive: zipfile.ZipFile, member: str) -> TextIO:
    return io.TextIOWrapper(archive.open(member), encoding="utf-8")


def import_wordnet_archive(archive_path: Path, database_path: Path) -> dict[str, int]:
    database_path.parent.mkdir(parents=True, exist_ok=True)
    archive_hash = _sha256_file(archive_path)
    with zipfile.ZipFile(archive_path) as archive, sqlite3.connect(database_path) as connection:
        member_names = {Path(name).name for name in archive.namelist()}
        missing = set(_DATA_FILES) - member_names
        if missing:
            raise ValueError(f"WordNet archive is missing data files: {', '.join(sorted(missing))}")
        license_member = _archive_member(archive, "LICENSE")
        license_text = archive.read(license_member).decode("utf-8")
        connection.execute("PRAGMA foreign_keys = ON")
        connection.executescript(
            """
            BEGIN IMMEDIATE;
            DROP TABLE IF EXISTS dictionary_antonyms;
            DROP TABLE IF EXISTS dictionary_antonym_links;
            DROP TABLE IF EXISTS dictionary_lemmas;
            DROP TABLE IF EXISTS dictionary_synsets;
            DROP TABLE IF EXISTS dictionary_metadata;
            CREATE TABLE dictionary_synsets (
                synset_key TEXT PRIMARY KEY,
                pos TEXT NOT NULL,
                definition TEXT NOT NULL,
                examples_json TEXT NOT NULL
            );
            CREATE TABLE dictionary_lemmas (
                id INTEGER PRIMARY KEY,
                synset_key TEXT NOT NULL REFERENCES dictionary_synsets(synset_key),
                word_index INTEGER NOT NULL,
                lemma TEXT NOT NULL,
                lemma_key TEXT NOT NULL,
                sense_order INTEGER NOT NULL DEFAULT 2147483647,
                tag_count INTEGER NOT NULL DEFAULT 0,
                UNIQUE(synset_key, word_index)
            );
            CREATE TABLE dictionary_antonym_links (
                source_synset_key TEXT NOT NULL,
                source_word_index INTEGER NOT NULL,
                target_synset_key TEXT NOT NULL,
                target_word_index INTEGER NOT NULL
            );
            CREATE TABLE dictionary_antonyms (
                source_lemma_id INTEGER NOT NULL REFERENCES dictionary_lemmas(id),
                target_lemma_id INTEGER NOT NULL REFERENCES dictionary_lemmas(id),
                PRIMARY KEY(source_lemma_id, target_lemma_id)
            );
            CREATE TABLE dictionary_metadata (
                key TEXT PRIMARY KEY,
                value TEXT NOT NULL
            );
            """
        )

        for filename in _DATA_FILES:
            member = _archive_member(archive, filename)
            found_record = False
            with _read_wordnet_member(archive, member) as source:
                for line_number, line in enumerate(source, start=1):
                    if not line.strip() or line.lstrip().startswith("#"):
                        continue
                    # The corpus repeats its license preamble before the lexical records.
                    if not found_record and "|" not in line:
                        continue
                    found_record = True
                    synset_key, pos, definition, lemmas, antonym_links, examples = _parse_data_line(
                        line.rstrip("\n"), member, line_number
                    )
                    connection.execute(
                        """
                        INSERT OR IGNORE INTO dictionary_synsets
                            (synset_key, pos, definition, examples_json)
                        VALUES (?, ?, ?, ?)
                        """,
                        (synset_key, pos, definition, json.dumps(examples, ensure_ascii=False)),
                    )
                    connection.executemany(
                        """
                        INSERT OR IGNORE INTO dictionary_lemmas
                            (synset_key, word_index, lemma, lemma_key)
                        VALUES (?, ?, ?, ?)
                        """,
                        [
                            (synset_key, index, lemma, normalize_word(lemma))
                            for index, lemma in enumerate(lemmas, start=1)
                        ],
                    )
                    connection.executemany(
                        """
                        INSERT INTO dictionary_antonym_links
                            (source_synset_key, source_word_index, target_synset_key, target_word_index)
                        VALUES (?, ?, ?, ?)
                        """,
                        [
                            (synset_key, source_index, target_synset, target_index)
                            for source_index, target_synset, target_index in antonym_links
                        ],
                    )
            if not found_record:
                raise ValueError(f"No WordNet data records were found in {member}.")

        sense_index_member = _archive_member(archive, "index.sense")
        sense_index_rows = 0
        found_sense_index = False
        with _read_wordnet_member(archive, sense_index_member) as source:
            for line_number, line in enumerate(source, start=1):
                if not line.strip() or line.lstrip().startswith("#"):
                    continue
                if not found_sense_index and "%" not in line:
                    continue
                found_sense_index = True
                synset_key, lemma_key, sense_order, tag_count = _parse_sense_index_line(
                    line, sense_index_member, line_number
                )
                connection.execute(
                    """
                    UPDATE dictionary_lemmas
                    SET sense_order = ?, tag_count = ?
                    WHERE synset_key = ? AND lemma_key = ?
                    """,
                    (sense_order, tag_count, synset_key, lemma_key),
                )
                sense_index_rows += 1
        if not found_sense_index:
            raise ValueError(f"No WordNet sense index records were found in {sense_index_member}.")

        connection.execute(
            """
            INSERT OR IGNORE INTO dictionary_antonyms (source_lemma_id, target_lemma_id)
            SELECT source.id, target.id
            FROM dictionary_antonym_links AS link
            JOIN dictionary_lemmas AS source
                ON source.synset_key = link.source_synset_key
                AND source.word_index = link.source_word_index
            JOIN dictionary_lemmas AS target
                ON target.synset_key = link.target_synset_key
                AND target.word_index = link.target_word_index
            """
        )
        connection.execute("DROP TABLE dictionary_antonym_links")
        connection.execute("CREATE INDEX dictionary_lemma_key_idx ON dictionary_lemmas(lemma_key)")
        connection.execute("CREATE INDEX dictionary_lemma_synset_idx ON dictionary_lemmas(synset_key)")
        connection.execute(
            "CREATE INDEX dictionary_lemma_order_idx ON dictionary_lemmas(lemma_key, sense_order)"
        )
        synset_count = connection.execute(
            "SELECT COUNT(*) FROM dictionary_synsets"
        ).fetchone()[0]
        lemma_count = connection.execute(
            "SELECT COUNT(*) FROM dictionary_lemmas"
        ).fetchone()[0]
        antonym_count = connection.execute("SELECT COUNT(*) FROM dictionary_antonyms").fetchone()[0]
        metadata = {
            "source_name": "Princeton WordNet",
            "source_version": WORDNET_VERSION,
            "source_url": "https://wordnet.princeton.edu/",
            "distribution_url": WORDNET_URL,
            "license_name": "WordNet 3.0 License",
            "license_text": license_text,
            "archive_sha256": archive_hash,
            "imported_at": datetime.now(timezone.utc).isoformat(),
            "synset_count": str(synset_count),
            "lemma_count": str(lemma_count),
            "antonym_count": str(antonym_count),
            "sense_index_rows": str(sense_index_rows),
        }
        connection.executemany(
            "INSERT INTO dictionary_metadata (key, value) VALUES (?, ?)",
            metadata.items(),
        )
        return {
            "synsets": synset_count,
            "lemmas": lemma_count,
            "antonyms": antonym_count,
        }


def main() -> None:
    archive_path = ensure_wordnet_archive()
    report = import_wordnet_archive(archive_path, DATABASE_PATH)
    print(
        f"Imported WordNet {WORDNET_VERSION}: {report['synsets']:,} synsets, "
        f"{report['lemmas']:,} lemma entries, {report['antonyms']:,} antonym links "
        f"into {DATABASE_PATH}."
    )


if __name__ == "__main__":
    main()
