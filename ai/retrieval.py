import numpy as np
from sqlalchemy import select

from db.connect import SessionLocal
from db.models import Article
from ai.embed import embed_query


def cosine_similarity(a, b):
    return float(np.dot(a, b) / (np.linalg.norm(a) * np.linalg.norm(b)))


def retrieve_articles(query: str, top_k: int = 5):
    if not query.strip() or top_k <= 0:
        return []

    query_vector = embed_query(query)
    results = []

    with SessionLocal() as db:
        articles = db.scalars(select(Article).where(Article.embedding.is_not(None)))
        for article in articles:
            vector = np.frombuffer(article.embedding, dtype=np.float32)
            results.append({
                "id": article.id,
                "title": article.title,
                "body": article.body,
                "url": article.url,
                "score": cosine_similarity(query_vector, vector),
            })

    results.sort(key=lambda item: item["score"], reverse=True)
    return results[:top_k]


def find_duplicates(threshold: float = 0.95, relevant_only=False):
    """Return possible duplicates for review, starting with the closest pairs."""
    query = select(Article.id, Article.title, Article.embedding).where(Article.embedding.is_not(None))
    if relevant_only:
        query = query.where(Article.topic != "other")

    with SessionLocal() as db:
        articles = db.execute(query.order_by(Article.id)).all()

    if len(articles) < 2:
        return []

    vectors = np.stack([np.frombuffer(a.embedding, dtype=np.float32) for a in articles])
    vectors /= np.linalg.norm(vectors, axis=1, keepdims=True)
    scores = vectors @ vectors.T

    # Only compare each pair once and skip self-matches.
    pairs = []
    for i, j in zip(*np.where(np.triu(scores >= threshold, k=1))):
        pairs.append({
            "id_a": articles[i].id,
            "title_a": articles[i].title,
            "id_b": articles[j].id,
            "title_b": articles[j].title,
            "score": float(scores[i, j]),
        })

    return sorted(pairs, key=lambda pair: pair["score"], reverse=True)
