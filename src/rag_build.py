"""Build a small search index over Connecticut's bail statutes (General Statutes, Chapter 960).

Download the official page -> split into sections -> keep the bail/release sections ->
cut long sections into chunks -> turn each chunk into numbers (embeddings, local Ollama) ->
save everything in a DuckDB file that rag_ask.py searches.
"""
import re
from html.parser import HTMLParser
from pathlib import Path

import duckdb
import requests

SOURCE_URL = "https://www.cga.ct.gov/current/pub/chap_960.htm"
INDEX_DB = Path("data/rag/bail_index.duckdb")
LOCAL_HTML = Path("data/rag/chap_960.htm")  # saved copy of SOURCE_URL (used if present)
OLLAMA = "http://localhost:11434"
EMBED_MODEL = "nomic-embed-text"
CHUNK_CHARS = 1500
OVERLAP_CHARS = 200

# Sections about bail, release and detention before trial.
BAIL_SECTIONS = {
    "54-53", "54-53a", "54-63a", "54-63b", "54-63c", "54-63d", "54-63e", "54-63f", "54-63g",
    "54-64", "54-64a", "54-64b", "54-64c", "54-64d", "54-64e", "54-64f", "54-64g",
    "54-65", "54-65a", "54-65b", "54-65c", "54-66", "54-66a", "54-69", "54-69a", "54-69b",
}
SECTION_START = re.compile(r"(?m)^Sec\. (54-\d+[a-z]*)\. ")


class _TextOnly(HTMLParser):
    """Collect visible text, putting each paragraph on its own line."""

    def __init__(self):
        super().__init__()
        self.parts = []

    def handle_starttag(self, tag, attrs):
        if tag in ("p", "br", "div", "tr", "h1", "h2", "h3", "li"):
            self.parts.append("\n")

    def handle_data(self, data):
        self.parts.append(data)


def html_to_text(html: str) -> str:
    parser = _TextOnly()
    parser.feed(html)
    text = "".join(parser.parts)
    text = re.sub(r"[ \t\xa0]+", " ", text)
    return "\n".join(line.strip() for line in text.splitlines())


def split_sections(text: str) -> dict:
    """Return {section_number: full_text}. The table of contents also lists every section
    with just its title, so for each number we keep the longest text (the real body)."""
    starts = list(SECTION_START.finditer(text))
    sections = {}
    for i, match in enumerate(starts):
        end = starts[i + 1].start() if i + 1 < len(starts) else len(text)
        body = text[match.start():end].strip()
        body = body.split("(Return to Chapter")[0].strip()
        number = match.group(1)
        if len(body) > len(sections.get(number, "")):
            sections[number] = body
    return sections


def chunk(text: str, size: int = CHUNK_CHARS, overlap: int = OVERLAP_CHARS) -> list:
    if len(text) <= size:
        return [text]
    pieces, start = [], 0
    while start < len(text):
        pieces.append(text[start:start + size])
        start += size - overlap
    return pieces


def embed(texts: list) -> list:
    resp = requests.post(f"{OLLAMA}/api/embed", json={"model": EMBED_MODEL, "input": texts}, timeout=300)
    resp.raise_for_status()
    return resp.json()["embeddings"]


def main() -> None:
    if LOCAL_HTML.exists():
        html = LOCAL_HTML.read_text(encoding="utf-8", errors="replace")
        print(f"Using saved copy {LOCAL_HTML}")
    else:
        html = requests.get(SOURCE_URL, timeout=60).text
    sections = {k: v for k, v in split_sections(html_to_text(html)).items() if k in BAIL_SECTIONS}
    rows = []
    for number, body in sorted(sections.items()):
        title = body.split(". (")[0][:200]
        for i, piece in enumerate(chunk(body)):
            rows.append((number, title, i, piece))
    vectors = embed([f"search_document: {r[3]}" for r in rows])
    dim = len(vectors[0])

    INDEX_DB.parent.mkdir(parents=True, exist_ok=True)
    with duckdb.connect(str(INDEX_DB)) as con:
        con.execute(f"""create or replace table chunks (
            section varchar, title varchar, chunk_no int, text varchar, embedding float[{dim}])""")
        con.executemany("insert into chunks values (?, ?, ?, ?, ?)",
                        [(*r, v) for r, v in zip(rows, vectors)])
    print(f"Indexed {len(sections)} sections as {len(rows)} chunks ({dim}-number embeddings) -> {INDEX_DB}")


if __name__ == "__main__":
    main()
