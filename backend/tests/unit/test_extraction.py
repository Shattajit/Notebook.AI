import pytest

from app.modules.ingestion.domain.extraction import (
    ExtractionError,
    extract,
    normalize_text,
)
from tests.fakes import make_docx, make_pdf


def test_normalize_removes_control_chars_and_collapses_spaces():
    assert normalize_text("a\x00b    c\x07") == "ab c"


def test_txt_paragraphs():
    doc = extract(b"First para\nstill first.\n\nSecond para.", "txt", max_pdf_pages=10)
    assert [b.text for b in doc.blocks] == ["First para still first.", "Second para."]
    assert doc.page_count is None


def test_markdown_headings_become_sections():
    md = b"# Title\n\nIntro text.\n\n## Methods\n\nWe did things.\n"
    blocks = extract(md, "md", max_pdf_pages=10).blocks
    by_text = {b.text: b.section_title for b in blocks}
    assert by_text["Intro text."] == "Title"
    assert by_text["We did things."] == "Methods"


def test_txt_does_not_treat_hash_as_heading():
    blocks = extract(b"# not a heading", "txt", max_pdf_pages=10).blocks
    assert blocks[0].section_title is None


def test_empty_text_is_rejected_with_safe_message():
    with pytest.raises(ExtractionError, match="no text"):
        extract(b"   \n\n  ", "txt", max_pdf_pages=10)


def test_pdf_pages_are_numbered():
    pdf = make_pdf(["Alpha content here", "Beta content here"])
    doc = extract(pdf, "pdf", max_pdf_pages=10)
    assert doc.page_count == 2
    assert {b.page_number for b in doc.blocks} == {1, 2}
    assert any("Beta" in b.text and b.page_number == 2 for b in doc.blocks)


def test_pdf_page_limit():
    with pytest.raises(ExtractionError, match="too many pages"):
        extract(make_pdf(["a b", "c d", "e f"]), "pdf", max_pdf_pages=2)


def test_pdf_without_text_mentions_ocr():
    with pytest.raises(ExtractionError, match="OCR"):
        extract(make_pdf([""]), "pdf", max_pdf_pages=10)


def test_corrupt_pdf_gives_safe_error():
    with pytest.raises(ExtractionError, match="could not be read"):
        extract(b"%PDF-1.4 garbage that is not a pdf", "pdf", max_pdf_pages=10)


def test_docx_headings_and_paragraphs():
    data = make_docx([("Overview", "Heading 1"), ("Body paragraph.", None)])
    blocks = extract(data, "docx", max_pdf_pages=10).blocks
    assert blocks[-1].text == "Body paragraph."
    assert blocks[-1].section_title == "Overview"


def test_corrupt_docx_gives_safe_error():
    with pytest.raises(ExtractionError):
        extract(b"PK\x03\x04 not really", "docx", max_pdf_pages=10)
