import pytest

from app.modules.ingestion.domain.chunking import (
    Block,
    ChunkingConfig,
    chunk_blocks,
    count_tokens,
)

CFG = ChunkingConfig(max_tokens=60, overlap_tokens=10)


def words(n: int, prefix: str = "w") -> str:
    return " ".join(f"{prefix}{i}" for i in range(n))


def test_short_document_is_one_chunk():
    chunks = chunk_blocks([Block("Hello there."), Block("Second paragraph.")], CFG)
    assert len(chunks) == 1
    assert chunks[0].index == 0
    assert "Hello there." in chunks[0].content and "Second paragraph." in chunks[0].content


def test_chunks_respect_max_tokens():
    blocks = [Block(words(40, f"p{i}x")) for i in range(10)]
    chunks = chunk_blocks(blocks, CFG)
    assert len(chunks) > 1
    assert all(c.token_count <= CFG.max_tokens for c in chunks)


def test_indexes_are_sequential():
    chunks = chunk_blocks([Block(words(40, f"p{i}x")) for i in range(8)], CFG)
    assert [c.index for c in chunks] == list(range(len(chunks)))


def test_never_spans_pages():
    blocks = [Block("Page one text.", page_number=1), Block("Page two text.", page_number=2)]
    chunks = chunk_blocks(blocks, CFG)
    assert [c.page_number for c in chunks] == [1, 2]
    assert "two" not in chunks[0].content


def test_never_spans_sections_and_keeps_title():
    blocks = [
        Block("Alpha body.", section_title="Intro"),
        Block("Beta body.", section_title="Methods"),
    ]
    chunks = chunk_blocks(blocks, CFG)
    assert [c.section_title for c in chunks] == ["Intro", "Methods"]


def test_overlap_carries_tail_within_same_group():
    blocks = [Block(words(45, "a")), Block(words(45, "b"))]
    chunks = chunk_blocks(blocks, CFG)
    assert len(chunks) == 2
    assert "a44" in chunks[1].content  # tail of the previous chunk repeated


def test_no_overlap_across_pages():
    blocks = [Block(words(45, "a"), page_number=1), Block(words(45, "b"), page_number=2)]
    chunks = chunk_blocks(blocks, CFG)
    assert "a44" not in chunks[-1].content


def test_oversized_paragraph_is_split_on_sentences():
    text = " ".join(f"Sentence number {i} is here." for i in range(40))
    chunks = chunk_blocks([Block(text)], CFG)
    assert len(chunks) > 1
    assert all(c.token_count <= CFG.max_tokens for c in chunks)


def test_oversized_single_sentence_is_split_on_words():
    chunks = chunk_blocks([Block(words(300))], CFG)
    assert len(chunks) > 3
    assert all(c.token_count <= CFG.max_tokens for c in chunks)


def test_blank_blocks_are_skipped_and_empty_input_is_empty():
    assert chunk_blocks([Block("   "), Block("")], CFG) == []
    assert chunk_blocks([], CFG) == []


def test_is_deterministic():
    blocks = [Block(words(50, f"p{i}")) for i in range(6)]
    assert chunk_blocks(blocks, CFG) == chunk_blocks(blocks, CFG)


def test_no_text_is_lost():
    blocks = [Block(words(30, f"p{i}x")) for i in range(7)]
    joined = " ".join(c.content for c in chunk_blocks(blocks, CFG))
    for block in blocks:
        for word in block.text.split():
            assert word in joined


@pytest.mark.parametrize("max_tokens,overlap", [(5, 0), (50, 50), (50, -1)])
def test_invalid_config_rejected(max_tokens, overlap):
    with pytest.raises(ValueError):
        ChunkingConfig(max_tokens, overlap)


def test_count_tokens_counts_words_and_punctuation():
    assert count_tokens("Hello, world!") == 4
