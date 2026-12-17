from functools import cache

from fastembed import TextEmbedding


@cache
def _model():
    return TextEmbedding(model_name="intfloat/multilingual-e5-large")


def embed_article(text: str):
    return next(_model().embed([f"passage: {text}"]))


def embed_query(text: str):
    return next(_model().embed([f"query: {text}"]))

