"""Retrieval exam: the right statute section must be in the top 4 results.
Skipped unless the local index and Ollama are available (not in CI)."""
import pytest
import requests

from rag_build import INDEX_DB, OLLAMA

try:
    requests.get(OLLAMA, timeout=2)
    ollama_up = True
except requests.RequestException:
    ollama_up = False

pytestmark = pytest.mark.skipif(not (INDEX_DB.exists() and ollama_up),
                                reason="needs data/rag/bail_index.duckdb and a running Ollama")

CASES = [
    ("What can the judge do if a defendant breaks the conditions of release?", {"54-64f"}),
    ("Can a defendant ask the court to change their bail conditions?", {"54-69", "54-69b"}),
    ("What happens to the bond if the defendant does not show up in court?", {"54-65a", "54-66"}),
    ("What criteria does the Court Support Services Division use for pretrial release?", {"54-63b"}),
    ("Can a release order be appealed?", {"54-63g"}),
    ("What happens to a person who has not made bail?", {"54-53a", "54-53"}),
]


@pytest.mark.parametrize("question,expected", CASES)
def test_right_section_is_retrieved(question, expected):
    from rag_ask import retrieve
    sections = {row[0] for row in retrieve(question)}
    assert sections & expected, f"got {sections}"
