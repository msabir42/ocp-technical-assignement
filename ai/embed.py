from functools import cache

from fastembed import TextEmbedding

MODEL_NAME = "sentence-transformers/paraphrase-multilingual-MiniLM-L12-v2"
DIMENSIONS = 384


@cache
def _model():
    return TextEmbedding(model_name=MODEL_NAME)


def embed_article(text: str):
    return next(_model().embed([text]))


def embed_query(text: str):
    return next(_model().embed([text]))


def backfill_embeddings(batch_size=8):
    """Embed missing article vectors, committing each batch independently."""
    import numpy as np
    from sqlalchemy import select, update
    from sqlite_vec import serialize_float32
    from db.connect import SessionLocal
    from db.models import Article

    if batch_size < 1:
        raise ValueError("batch_size must be positive")
    last_id = written = 0
    while True:
        with SessionLocal() as db:
            rows = db.execute(
                select(Article.id, Article.title, Article.body)
                .where(Article.embedding.is_(None), Article.id > last_id)
                .order_by(Article.id).limit(batch_size)
            ).all()
        if not rows:
            return written

        passages = [f"{title}\n{body or ''}".strip() for _, title, body in rows]
        vectors = list(_model().embed(passages, batch_size=batch_size))
        with SessionLocal.begin() as db:
            for (article_id, title, body), vector in zip(rows, vectors, strict=True):
                vector = np.asarray(vector, dtype=np.float32)
                if vector.shape != (DIMENSIONS,) or not np.isfinite(vector).all() or not vector.any():
                    raise ValueError(f"Invalid embedding for article {article_id}")
                written += db.execute(
                    update(Article).where(
                        Article.id == article_id, Article.embedding.is_(None),
                        Article.title == title, Article.body == body,
                    ).values(embedding=serialize_float32(vector))
                ).rowcount
        last_id = rows[-1].id
        print(f"Saved {written} embeddings", flush=True)


if __name__ == "__main__":
    print(f"Completed. Added {backfill_embeddings()} embeddings.")
