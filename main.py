import os
from contextlib import asynccontextmanager
from datetime import datetime, timezone
from threading import Thread

from sqlalchemy import func, select
from fastapi import FastAPI, HTTPException, Query
from fastapi.responses import JSONResponse
from pydantic import BaseModel, ConfigDict, field_serializer
from ai.signals import Signal

from db.connect import Base, SessionLocal, engine, ensure_topic_columns
from db.crud import articles, sources
from db.models import Article, Insight, Priority, SourceType, Topic
from db.topics import seed_topics
from sqlalchemy.orm import selectinload
from pipeline import run_pipeline
from data.services import ingest_articles
from web.dashboard import setup_dashboard


def startup_pipeline():
    try:
        run_pipeline(int(os.getenv("ARTICLES_PER_FEED") or 5))
        print("Pipeline finished. Refresh the dashboard.", flush=True)
    except Exception as error:
        # A feed or API failure must not affect the running server.
        print(f"Pipeline stopped: {error}", flush=True)


@asynccontextmanager
async def lifespan(app: FastAPI):
    Base.metadata.create_all(engine)
    ensure_topic_columns(engine)
    seed_topics(engine)
    if app.state.run_pipeline:
        Thread(target=startup_pipeline, daemon=True).start()
    yield


app = FastAPI(title="MarketSwell", lifespan=lifespan)
app.state.run_pipeline = True


class SourceResponse(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: int
    name: str
    url: str
    type: SourceType


class ArticleResponse(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: int
    title: str
    url: str
    body: str | None
    published_at: datetime | None
    source_id: int
    topic: str | None
    topic_score: float | None

    @field_serializer("published_at")
    def serialize_published_at(self, value: datetime | None) -> datetime | None:
        if value is None:
            return None
        return value.replace(tzinfo=timezone.utc) if value.tzinfo is None else value


class TopicResponse(BaseModel):
    slug: str
    name: str
    article_count: int


@app.get("/topics", response_model=list[TopicResponse])
def list_topics():
    query = (
        select(Topic.slug, Topic.name, func.count(Article.id).label("article_count"))
        .outerjoin(Article, Article.topic == Topic.slug)
        .group_by(Topic.slug, Topic.name)
        .order_by(Topic.name)
    )
    with SessionLocal() as db:
        return db.execute(query).mappings().all()


@app.get("/sources", response_model=list[SourceResponse])
def list_sources():
    with SessionLocal() as db:
        return sources.list(db)


@app.get("/articles", response_model=list[ArticleResponse])
def list_articles(
    offset: int = Query(0, ge=0),
    limit: int = Query(50, ge=1, le=100),
    topic: str | None = None,
    relevant_only: bool = False,
):
    query = select(Article).order_by(Article.id)
    if topic:
        query = query.where(Article.topic == topic)
    if relevant_only:
        query = query.where(Article.topic != "other")
    with SessionLocal() as db:
        return db.scalars(query.offset(offset).limit(limit)).all()


@app.get("/articles/{article_id}", response_model=ArticleResponse)
def get_article(article_id: int):
    with SessionLocal() as db:
        article = articles.get(db, article_id)
        if article is None:
            raise HTTPException(status_code=404, detail="Article not found")
        return article


@app.post("/ingest", responses={502: {"description": "All sources failed"}})
def ingest():
    results = ingest_articles()
    report = {"sources": results}
    if all(result["error"] is not None for result in results):
        return JSONResponse(status_code=502, content=report)
    return report


class SignalSource(BaseModel):
    model_config = ConfigDict(from_attributes=True)
    id: int
    title: str
    url: str


class SignalResponse(Signal):
    top_topic_score: float | None
    model_config = ConfigDict(from_attributes=True)
    id: int
    articles: list[SignalSource]


@app.get("/signals", response_model=list[SignalResponse])
def list_signals(priority: Priority | None = None):
    query = select(Insight).options(selectinload(Insight.articles))
    if priority:
        query = query.where(Insight.priority == priority)
    with SessionLocal() as db:
        urgency_rank = {Priority.HIGH: 0, Priority.MEDIUM: 1, Priority.LOW: 2}
        rows = db.scalars(query.order_by(Insight.id.desc())).all()

        def rank(signal):
            score = signal.top_topic_score
            return urgency_rank[signal.priority], score is None, -(score or 0)

        return sorted(rows, key=rank)


setup_dashboard(app, list_topics, list_signals)
