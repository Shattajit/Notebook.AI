from app.modules.conversations.domain.citations import resolve_markers, select_quote
from app.modules.knowledge.domain.ranking import (
    keyword_terms,
    reciprocal_rank_fusion,
    to_or_tsquery,
)


def test_rrf_rewards_items_ranked_well_by_both_lists():
    fused = reciprocal_rank_fusion([["a", "b", "c"], ["c", "a", "d"]], k=60)
    order = [item for item, _ in fused]
    assert order[0] == "a"  # rank 1 + rank 2
    assert set(order) == {"a", "b", "c", "d"}


def test_rrf_single_list_preserves_order():
    assert [i for i, _ in reciprocal_rank_fusion([["x", "y", "z"]])] == ["x", "y", "z"]


def test_rrf_handles_empty():
    assert reciprocal_rank_fusion([]) == []
    assert reciprocal_rank_fusion([[], []]) == []


def test_rrf_scores_decrease_with_rank():
    scores = [s for _, s in reciprocal_rank_fusion([["a", "b", "c"]])]
    assert scores == sorted(scores, reverse=True)


def test_keyword_terms_drop_stopwords_and_duplicates():
    assert keyword_terms("What is the capital of France? France!") == ["capital", "france"]


def test_tsquery_only_contains_safe_characters():
    query = to_or_tsquery("x'); DROP TABLE users; -- & | ! ( ) :*")
    assert query is not None
    assert all(ch.isalnum() or ch in " |" for ch in query)


def test_tsquery_none_when_nothing_meaningful():
    assert to_or_tsquery("what is it?") is None


def test_valid_markers_are_kept_and_collected_in_order():
    r = resolve_markers("Paris is large [2]. It is old [1][2].", source_count=3)
    assert r.numbers == [2, 1]
    assert "[2]" in r.text and "[1]" in r.text


def test_invalid_markers_are_removed_not_cited():
    r = resolve_markers("A claim [7]. Another [1].", source_count=2)
    assert r.numbers == [1]
    assert "[7]" not in r.text


def test_zero_and_negative_style_markers_are_invalid():
    r = resolve_markers("Bad [0] and [99].", source_count=3)
    assert r.numbers == [] and "[" not in r.text


def test_grouped_markers():
    r = resolve_markers("Shared fact [1, 3, 9].", source_count=3)
    assert r.numbers == [1, 3]
    assert "[1, 3]" in r.text


def test_answer_without_markers_has_no_citations():
    assert resolve_markers("No citations here.", 3).numbers == []


def test_sentence_association_for_quotes():
    r = resolve_markers("Water boils at 100 degrees [1]. Ice melts at zero [2].", 2)
    assert "boils" in r.sentences[1] and "melts" in r.sentences[2]


def test_marker_after_full_stop_belongs_to_previous_sentence():
    # Real model output style: "... sponge. [1]" puts the marker in a sentence of its own.
    r = resolve_markers("Clean twice a year. [1]\n\nNever use a pressure washer. [1]", 1)
    assert r.numbers == [1]
    assert "Clean twice a year" in r.sentences[1]
    assert "pressure washer" in r.sentences[1]


def test_select_quote_is_verbatim_best_overlapping_sentence():
    chunk = "The sky is blue. Water boils at 100 degrees Celsius. Cats purr."
    quote = select_quote(chunk, "Water boils at 100 degrees")
    assert quote == "Water boils at 100 degrees Celsius."
    assert quote in chunk


def test_select_quote_falls_back_and_is_capped():
    assert select_quote("Only sentence.", "") == "Only sentence."
    assert len(select_quote("x" * 2000, "x", max_chars=100)) == 100
