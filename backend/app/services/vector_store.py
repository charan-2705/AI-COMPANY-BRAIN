import faiss
import numpy as np

class VectorStore:
    def __init__(self):
        self.index = None
        self.chunks = []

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

    def search(self, query_embedding, k=3):
        query_embedding = np.array([query_embedding]).astype("float32")

        distances, indices = self.index.search(query_embedding, k)

        results = []
        for idx in indices[0]:
            if idx != -1:
                results.append(self.chunks[idx])

        return results
