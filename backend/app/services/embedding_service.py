from functools import cache

MODEL_ID = "all-MiniLM-L6-v2"


@cache
def _model():
    # Document and query encoding both run under the catalog lock.
    from sentence_transformers import SentenceTransformer
    return SentenceTransformer(MODEL_ID)


def create_embeddings(chunks):
    """
    Convert text chunks into embedding vectors.
    """
    texts = [chunk["text"] for chunk in chunks]
    embeddings = _model().encode(texts, convert_to_numpy=True)

    return embeddings
