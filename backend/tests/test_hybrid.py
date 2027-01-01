from app.services.keyword_search import BM25, reciprocal_rank_fusion
from app.services.vector_store import VectorStore


def test_bm25_frequency_length_and_normalization():
    index = BM25([{"text": text} for text in (
        "policy handbook", "Policy POLICY", "policy handbook " + "notes " * 20,
        "CAFÉ HR-42", "!!!",
    )])
    assert index.rank("POLICY", 10) == [1, 0, 2]
    assert index.rank("café hr-42", 2) == [3]
    assert index.rank("missing", 3) == []
    assert BM25([{"text": "!!!"}]).rank("word", 3) == []


def test_rrf_rewards_agreement_and_keeps_one_copy_per_chunk():
    assert reciprocal_rank_fusion([0, 1, 2], [3, 1, 4], 5) == [1, 3, 0, 4, 2]
    assert reciprocal_rank_fusion([5, 2], [], 3) == [5, 2]


def test_keyword_rescues_result_outside_semantic_candidates():
    store = VectorStore()
    chunks = [{"text": "general", "chunk": n} for n in range(11)]
    store.add([[n] for n in range(11)], chunks)
    assert store.search([0], query="HR-42") == chunks[:3]
    exact = {"text": "HR-42", "filename": "policies.pdf", "page": 4, "chunk": 12}
    store.add([[100]], [exact])
    assert store.search([0], query="hr-42") == [exact, *chunks[:2]]
    assert store.search([0], query="unknown") == store.search([0]) == chunks[:3]


def test_reranked_chunks_preserve_metadata_after_restore_and_delete():
    store = VectorStore()
    chunks = [
        {"text": "leave leave leave annual administration", "document_id": 1, "chunk": 1},
        {"text": "annual leave", "document_id": 2, "chunk": 2, "page": 4},
    ]
    store.add([[0], [1]], chunks)
    restored = VectorStore.restore(store.serialize(), chunks)
    for snapshot in (store, restored):
        assert snapshot.search([0], k=1, query="annual leave") == [chunks[1]]
    retained = restored.retain({1})
    assert retained.search([0], k=1, query="annual leave") == [chunks[0]]
