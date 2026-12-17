from rag_build import BAIL_SECTIONS, chunk, html_to_text, split_sections

HTML = """<html><body>
<p>Table of Contents</p>
<p>Sec. 54-64a. Release by judicial authority.</p>
<p>Sec. 54-69. Motion of parties to modify conditions of release.</p>
<p>Sec. 54-64a. Release by judicial authority. (a) When any arrested person is presented
before the Superior Court, the court shall order release on the first of the following
conditions of release found sufficient.</p>
<p>(Return to Chapter Table of Contents)</p>
<p>Sec. 54-69. Motion of parties to modify conditions of release. (a) Any party may make a
motion to the court to modify the conditions of release.</p>
</body></html>"""


def test_html_to_text_keeps_paragraph_lines():
    assert "\nSec. 54-69. Motion" in html_to_text(HTML)


def test_split_keeps_body_not_table_of_contents():
    sections = split_sections(html_to_text(HTML))
    assert set(sections) == {"54-64a", "54-69"}
    assert "first of the following" in sections["54-64a"]
    assert "Return to Chapter" not in sections["54-64a"]


def test_short_text_is_one_chunk():
    assert chunk("abc", size=10) == ["abc"]


def test_long_text_chunks_overlap_and_cover_everything():
    text = "x" * 2500
    pieces = chunk(text, size=1000, overlap=100)
    assert all(len(p) <= 1000 for p in pieces)
    assert sum(len(p) for p in pieces) - 100 * (len(pieces) - 1) >= len(text)


def test_core_bail_sections_are_in_scope():
    assert {"54-53a", "54-63b", "54-64a", "54-64f", "54-69"} <= BAIL_SECTIONS
