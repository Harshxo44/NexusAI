import json
import re
import sqlite3
from pathlib import Path

from pydantic import BaseModel

WORDNET_SOURCE = "Princeton WordNet"
WORDNET_LICENSE = "WordNet 3.0 License"
WORDNET_SOURCE_URL = "https://wordnet.princeton.edu/"
WORDNET_LICENSE_URL = "https://wordnet.princeton.edu/license-and-commercial-use"

_POS_LABELS = {
    "n": "noun",
    "v": "verb",
    "a": "adjective",
    "s": "adjective satellite",
    "r": "adverb",
}
_WORDNET_ADJECTIVE_MARKER = re.compile(r"\((?:a|p|ip)\)$")


class DictionarySense(BaseModel):
    part_of_speech: str
    definition: str
    examples: list[str]
    synonyms: list[str]
    antonyms: list[str]


class DictionaryLookup(BaseModel):
    word: str
    source: str
    source_version: str
    source_url: str
    license: str
    license_url: str
    total_senses: int
    senses: list[DictionarySense]


def normalize_word(word: str) -> str:
    without_marker = _WORDNET_ADJECTIVE_MARKER.sub("", word.casefold())
    return re.sub(r"[\W_]+", "_", without_marker, flags=re.UNICODE).strip("_")


def display_lemma(lemma: str) -> str:
    return _WORDNET_ADJECTIVE_MARKER.sub("", lemma).replace("_", " ")


class DictionaryStore:
    def __init__(self, path: Path) -> None:
        self.path = path

    def is_ready(self) -> bool:
        if not self.path.is_file():
            return False
        with sqlite3.connect(self.path) as connection:
            tables = {
                row[0]
                for row in connection.execute(
                    "SELECT name FROM sqlite_master WHERE type = 'table'"
                )
            }
            if not {"dictionary_metadata", "dictionary_synsets", "dictionary_lemmas"}.issubset(tables):
                return False
            metadata = dict(
                connection.execute("SELECT key, value FROM dictionary_metadata").fetchall()
            )
        return metadata.get("source_version") == "3.0"

    def lookup(self, word: str, limit: int = 50) -> DictionaryLookup | None:
        word_key = normalize_word(word)
        if not word_key:
            return None

        with sqlite3.connect(self.path) as connection:
            metadata = dict(
                connection.execute("SELECT key, value FROM dictionary_metadata").fetchall()
            )
            total_senses = connection.execute(
                "SELECT COUNT(DISTINCT synset_key) FROM dictionary_lemmas WHERE lemma_key = ?",
                (word_key,),
            ).fetchone()[0]
            rows = connection.execute(
                """
                SELECT s.synset_key, s.pos, s.definition, s.examples_json
                FROM dictionary_synsets AS s
                WHERE s.synset_key IN (
                    SELECT synset_key FROM dictionary_lemmas WHERE lemma_key = ?
                )
                ORDER BY CASE s.pos
                    WHEN 'n' THEN 1 WHEN 'v' THEN 2 WHEN 'a' THEN 3
                    WHEN 's' THEN 4 WHEN 'r' THEN 5 ELSE 6
                END,
                (SELECT MIN(sense_order) FROM dictionary_lemmas
                 WHERE synset_key = s.synset_key AND lemma_key = ?),
                (SELECT MAX(tag_count) FROM dictionary_lemmas
                 WHERE synset_key = s.synset_key AND lemma_key = ?) DESC,
                s.synset_key
                LIMIT ?
                """,
                (word_key, word_key, word_key, limit),
            ).fetchall()
            if not rows:
                return None

            senses: list[DictionarySense] = []
            for synset_key, pos, definition, examples_json in rows:
                synonyms = [
                    display_lemma(row[0])
                    for row in connection.execute(
                        """
                        SELECT DISTINCT lemma FROM dictionary_lemmas
                        WHERE synset_key = ? AND lemma_key != ?
                        ORDER BY lemma
                        """,
                        (synset_key, word_key),
                    )
                ]
                antonyms = [
                    display_lemma(row[0])
                    for row in connection.execute(
                        """
                        SELECT DISTINCT target.lemma
                        FROM dictionary_antonyms AS antonym
                        JOIN dictionary_lemmas AS target ON target.id = antonym.target_lemma_id
                        JOIN dictionary_lemmas AS source ON source.id = antonym.source_lemma_id
                        WHERE source.synset_key = ? AND source.lemma_key = ?
                        ORDER BY target.lemma
                        """,
                        (synset_key, word_key),
                    )
                ]
                senses.append(
                    DictionarySense(
                        part_of_speech=_POS_LABELS.get(pos, pos),
                        definition=definition,
                        examples=json.loads(examples_json),
                        synonyms=synonyms,
                        antonyms=antonyms,
                    )
                )

        return DictionaryLookup(
            word=word.strip(),
            source=WORDNET_SOURCE,
            source_version=metadata["source_version"],
            source_url=WORDNET_SOURCE_URL,
            license=WORDNET_LICENSE,
            license_url=WORDNET_LICENSE_URL,
            total_senses=total_senses,
            senses=senses,
        )
