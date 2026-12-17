"""Answer a question about Connecticut bail law using only the indexed statute text, with citations."""
import sys

import duckdb
import requests

from rag_build import INDEX_DB, OLLAMA, SOURCE_URL, embed

CHAT_MODEL = "llama3.2:3b"
TOP_K = 4

PROMPT = """You answer questions about Connecticut bail and pretrial release law.
Use ONLY the statute excerpts below. If they do not contain the answer, say
"I can't find that in the bail statutes." Keep the answer under 120 words and
cite the section numbers you used, like (Sec. 54-64a). This is not legal advice.

{context}

Question: {question}
Answer:"""


def retrieve(question: str, k: int = TOP_K) -> list:
    qvec = embed([f"search_query: {question}"])[0]
    with duckdb.connect(str(INDEX_DB), read_only=True) as con:
        dim = con.execute("select array_length(embedding) from chunks limit 1").fetchone()[0]
        return con.execute(f"""
            select section, title, text,
                   array_cosine_similarity(embedding, ?::float[{dim}]) as score
            from chunks order by score desc limit ?""", [qvec, k]).fetchall()


def answer(question: str) -> tuple:
    hits = retrieve(question)
    context = "\n\n".join(f"[Sec. {s}] {text}" for s, _, text, _ in hits)
    resp = requests.post(f"{OLLAMA}/api/generate", timeout=300, json={
        "model": CHAT_MODEL, "prompt": PROMPT.format(context=context, question=question),
        "stream": False, "options": {"temperature": 0}})
    resp.raise_for_status()
    return resp.json()["response"].strip(), hits


if __name__ == "__main__":
    q = " ".join(sys.argv[1:]) or input("Your question: ")
    text, hits = answer(q)
    print(f"\n{text}\n\nSources ({SOURCE_URL}):")
    for section, title, _, score in hits:
        print(f"  Sec. {section}  score {score:.2f}  {title[:90]}")
