"""CRUD for a caller-owned session. Use SessionLocal.begin() to commit or roll back."""

from sqlalchemy import select
from sqlalchemy.orm import Session
from sqlite_vec import serialize_float32

from db.models import Article, Insight, Priority, Source, SourceType


class _Repository:
    def __init__(self, model):
        self.model = model

    def get(self, db: Session, record_id: int):
        return db.get(self.model, record_id)

    def list(self, db: Session, *, offset: int = 0, limit: int = 100):
        if offset < 0 or limit < 0:
            raise ValueError("offset and limit must be nonnegative")
        query = select(self.model).order_by(self.model.id).offset(offset).limit(limit)
        return db.scalars(query).all()

    def _fields(self, db, values):
        fields = dict(values)
        if self.model is Insight and "article_ids" in fields:
            ids = set(fields.pop("article_ids"))
            articles = db.scalars(select(Article).where(Article.id.in_(ids))).all()
            if len(articles) != len(ids):
                raise ValueError("One or more articles do not exist")
            fields["articles"] = articles
        allowed = set(self.model.__table__.columns.keys()) - {"id"}
        if self.model is Insight:
            allowed.add("articles")
        unknown = fields.keys() - allowed
        if unknown:
            raise ValueError(f"Unknown fields: {sorted(unknown)}")
        if self.model is Source and "type" in fields:
            fields["type"] = SourceType(fields["type"])
        if self.model is Insight and "priority" in fields:
            fields["priority"] = Priority(fields["priority"])
        if self.model is Article:
            if "source_id" in fields and db.get(Source, fields["source_id"]) is None:
                raise ValueError("Source does not exist")
            embedding = fields.get("embedding")
            if embedding is not None and not isinstance(embedding, bytes):
                fields["embedding"] = serialize_float32(embedding)
        return fields

    def create(self, db: Session, **values):
        record = self.model(**self._fields(db, values))
        db.add(record)
        db.flush()
        return record

    def update(self, db: Session, record_id: int, **changes):
        record = self.get(db, record_id)
        if record is None:
            return None
        for name, value in self._fields(db, changes).items():
            setattr(record, name, value)
        db.flush()
        return record

    def delete(self, db: Session, record_id: int) -> bool:
        record = self.get(db, record_id)
        if record is None:
            return False
        if self.model is Source and db.scalar(
            select(Article.id).where(Article.source_id == record_id).limit(1)
        ) is not None:
            raise ValueError("Reassign or delete the source's articles first")
        db.delete(record)
        db.flush()
        return True


sources = _Repository(Source)
articles = _Repository(Article)
insights = _Repository(Insight)
