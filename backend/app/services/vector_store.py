import faiss
import numpy as np
from app.services.keyword_search import BM25, rerank


class VectorStore:
    def __init__(self):
        self.index = None
        self.chunks = []
        self._keywords = None

    def retain(self, document_ids):
        """Copy before mutation so a rollback leaves the published store intact."""
        result = VectorStore()
        result.chunks = [c for c in self.chunks if c["document_id"] in document_ids]
        if result.chunks:
            result.index = faiss.clone_index(self.index)
            removed = [i for i, c in enumerate(self.chunks) if c["document_id"] not in document_ids]
            if removed:
                result.index.remove_ids(np.asarray(removed, dtype=np.int64))
        return result

    def add(self, embeddings, chunks):
        embeddings = np.asarray(embeddings, dtype="float32")
        if self.index is None:
            self.index = faiss.IndexFlatL2(embeddings.shape[1])
        self.index.add(embeddings)
        self.chunks.extend(chunks)
        self._keywords = None

    def serialize(self):
        return faiss.serialize_index(self.index).tobytes()

    @classmethod
    def restore(cls, data, chunks):
        store = cls()
        store.index = faiss.deserialize_index(np.frombuffer(data, dtype=np.uint8))
        if not isinstance(store.index, faiss.IndexFlatL2) or store.index.ntotal != len(chunks):
            raise ValueError("Invalid FAISS snapshot")
        store.chunks = chunks
        return store

    def search(self, query_embedding, k=3, *, query=""):
        if self.index is None or k <= 0:
            return []
        depth = min(len(self.chunks), max(10, k))
        _, indices = self.index.search(np.asarray([query_embedding], dtype="float32"), depth)
        semantic = [int(row) for row in indices[0] if row >= 0]
        if not query.strip():
            return [self.chunks[row] for row in semantic[:k]]

        # Retained and restored snapshots start without postings. Build once
        # under the existing catalog lock using the new compacted row order.
        if self._keywords is None:
            self._keywords = BM25(self.chunks)
        lexical = self._keywords.rank(query, depth)
        ranking = rerank(semantic, lexical, query, self.chunks, self._keywords, k)
        return [self.chunks[row] for row in ranking]
