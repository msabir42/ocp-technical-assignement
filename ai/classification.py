from collections import Counter

import numpy as np

from sqlalchemy import select, update

from db.connect import SessionLocal, engine, ensure_topic_columns
from db.models import Article, Topic
from db.topics import seed_topics
from ai.embed import embed_query


def topic_scores(embeddings, topics):
    articles = np.stack(embeddings)
    queries = np.stack([embed_query(topic.query) for topic in topics])
    articles /= np.linalg.norm(articles, axis=1, keepdims=True)
    queries /= np.linalg.norm(queries, axis=1, keepdims=True)
    return articles @ queries.T


def classify_articles(threshold=0.25):
    ensure_topic_columns(engine)
    seed_topics(engine)
    with SessionLocal() as db:
        topics = db.scalars(select(Topic).where(Topic.query.is_not(None)).order_by(Topic.slug)).all()
        rows = db.execute(
            select(Article.id, Article.embedding).where(Article.embedding.is_not(None))
        ).all()

    counts = Counter()
    if not rows:
        return counts

    embeddings = [np.frombuffer(row.embedding, dtype=np.float32) for row in rows]
    scores = topic_scores(embeddings, topics)
    with SessionLocal.begin() as db:
        for row, similarities in zip(rows, scores):
            best = similarities.argmax()
            score = float(similarities[best])
            topic = topics[best].slug if score >= threshold else "other"
            db.execute(
                update(Article).where(Article.id == row.id)
                .values(topic=topic, topic_score=score)
            )
            counts[topic] += 1
    return counts


if __name__ == "__main__":
    print(dict(classify_articles()))
