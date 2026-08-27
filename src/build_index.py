"""
Embeds each product (ingredients + concerns + description) and builds a
FAISS index for semantic retrieval. This is the 'grounding' layer: the
agent will only recommend products that are actually retrieved here,
never invent products.
"""

import pandas as pd
import numpy as np
import faiss
import pickle
import sys
import os

SRC_DIR = os.path.dirname(os.path.abspath(__file__))
PROJECT_ROOT = os.path.dirname(SRC_DIR)
sys.path.insert(0, SRC_DIR)
from embedder import embed_texts, fit_vectorizer, EMBED_DIM

CATALOG_PATH = os.path.join(PROJECT_ROOT, "data", "catalog.csv")
INDEX_PATH = os.path.join(PROJECT_ROOT, "data", "product_index.faiss")
META_PATH = os.path.join(PROJECT_ROOT, "data", "product_meta.pkl")

print("Loading catalog...")
df = pd.read_csv(CATALOG_PATH)

# Build a rich text representation per product for embedding.
# This is what actually gets matched against user concerns.
def build_doc_text(row):
    return (
        f"{row['name']} by {row['brand']}. Category: {row['category']}. "
        f"Key active ingredients: {row['key_actives']}. "
        f"Targets: {row['targets_concerns']}. "
        f"Suitable for: {row['suitable_skin_types']} skin. "
        f"{row['ingredient_notes']}"
    )

df["doc_text"] = df.apply(build_doc_text, axis=1)

print("Fitting embedding backend...")
corpus = df["doc_text"].tolist()
fit_vectorizer(corpus)  # no-op if USE_REAL_MODEL=True

print(f"Embedding {len(df)} products...")
embeddings = embed_texts(corpus)

dim = embeddings.shape[1]
index = faiss.IndexFlatIP(dim)  # inner product on normalized vectors = cosine similarity
index.add(embeddings)

faiss.write_index(index, INDEX_PATH)
with open(META_PATH, "wb") as f:
    pickle.dump(df.to_dict(orient="records"), f)

print(f"Done. Indexed {index.ntotal} products, dim={dim}.")
print(f"Saved index -> {INDEX_PATH}")
print(f"Saved metadata -> {META_PATH}")
