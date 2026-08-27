"""
Embedding backend abstraction.

With USE_REAL_MODEL = True, this uses real sentence-transformers.
With USE_REAL_MODEL = False, it falls back to TF-IDF (useful in
network-restricted environments). fit_vectorizer() is a no-op in the
real-model branch - it exists so callers can always call it safely
regardless of which backend is active.
"""

import numpy as np

USE_REAL_MODEL = True

if USE_REAL_MODEL:
    from sentence_transformers import SentenceTransformer
    _model = SentenceTransformer("all-MiniLM-L6-v2")

    def fit_vectorizer(corpus):
        pass  # no-op: sentence-transformers needs no fitting step

    def embed_texts(texts):
        vecs = _model.encode(texts, normalize_embeddings=True)
        return np.array(vecs, dtype="float32")

    EMBED_DIM = 384

else:
    from sklearn.feature_extraction.text import TfidfVectorizer
    from sklearn.preprocessing import normalize

    _vectorizer = TfidfVectorizer(max_features=512, stop_words="english")
    _fitted = False

    def fit_vectorizer(corpus):
        global _fitted
        _vectorizer.fit(corpus)
        _fitted = True

    def embed_texts(texts):
        if not _fitted:
            raise RuntimeError("Call fit_vectorizer(corpus) once before embed_texts().")
        vecs = _vectorizer.transform(texts).toarray().astype("float32")
        vecs = normalize(vecs)  # so inner product = cosine similarity, same as FAISS IndexFlatIP usage
        return vecs

    EMBED_DIM = 512
