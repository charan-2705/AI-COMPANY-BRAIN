from app.services.keyword_search import BM25, reciprocal_rank_fusion, rerank


def test_rerank_prefers_complete_phrase_over_repeated_partial_terms():
    chunks = [{"text": text} for text in (
        "leave leave leave annual administration",
        "annual leave",
        "annual budget",
    )]
    semantic, lexical = [0, 1, 2], [0, 1, 2]
    assert reciprocal_rank_fusion(semantic, lexical, 3) == [0, 1, 2]
    assert rerank(semantic, lexical, "ANNUAL leave", chunks, BM25(chunks), 3) == [1, 0, 2]


def test_rerank_rewards_rare_query_terms():
    chunks = [{"text": text} for text in (
        "policy instructions", "HR42 instruction", "policy overview",
    )]
    semantic, lexical = [0, 1, 2], [0, 1, 2]
    assert rerank(semantic, lexical, "policy HR42", chunks, BM25(chunks), 3)[0] == 1


def test_rerank_preserves_semantic_and_single_token_fallback():
    chunks = [{"text": "café"}, {"text": "general"}]
    index = BM25(chunks)
    assert rerank([1, 0], [], "missing words", chunks, index, 2) == [1, 0]
    assert rerank([1, 0], [0], "CAFÉ", chunks, index, 2) == [0, 1]


def test_rerank_only_returns_unique_candidates_and_honors_limit():
    chunks = [{"text": "annual leave"} for _ in range(4)]
    index = BM25(chunks)
    assert rerank([2, 1], [1, 3], "annual leave", chunks, index, 2) == [1, 2]
    assert rerank([2, 1], [1, 3], "annual leave", chunks, index, 0) == []


def test_rerank_keeps_strong_agreement_over_lexical_only():
    chunks = [{"text": "annual policy"}, {"text": "annual leave"}]
    assert rerank([0], [1, 0], "annual leave", chunks, BM25(chunks), 2) == [0, 1]
