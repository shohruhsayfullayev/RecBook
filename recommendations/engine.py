"""Pure ranking functions. Each document is (author, genres, keywords, description)."""

from functools import lru_cache
import numpy as np
from sklearn.feature_extraction.text import TfidfVectorizer
from sklearn.metrics.pairwise import cosine_similarity
from scipy.sparse import csr_matrix


def token(label):
    return "_".join(label.casefold().split())


def document(author, genres, keywords, description):
    return " ".join(
        [f"author_{token(author)}"] * 3
        + [f"genre_{token(g)}" for g in genres] * 4
        + [keywords] * 2
        + [description]
    )


@lru_cache(maxsize=2)
def index(documents):
    vectorizer = TfidfVectorizer(stop_words="english")
    matrix = vectorizer.fit_transform(documents)
    return vectorizer, matrix


def profile_scores(documents, genres, weights):
    vectorizer, matrix = index(documents)
    preferred = vectorizer.transform([" ".join(f"genre_{token(g)}" for g in genres)])
    weights = np.array(weights, dtype=float)
    if weights.any():
        preferred = (
            preferred + csr_matrix(weights / max(1, np.abs(weights).sum())) @ matrix
        )
    if not preferred.count_nonzero():
        return None
    return cosine_similarity(preferred, matrix)[0]


def similar_scores(documents, position):
    matrix = index(documents)[1]
    return cosine_similarity(matrix[position], matrix)[0]
