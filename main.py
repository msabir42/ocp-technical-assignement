from contextlib import asynccontextmanager
from datetime import datetime, timezone

from fastapi import FastAPI, HTTPException, Query
from fastapi.responses import JSONResponse
from pydantic import BaseModel, ConfigDict, field_serializer

from db.connect import Base, SessionLocal, engine
from db.crud import articles, sources
from db.models import SourceType
from services import ingest_articles


@asynccontextmanager
async def lifespan(app: FastAPI):
    Base.metadata.create_all(engine)
    yield


app = FastAPI(title="MarketSwell", lifespan=lifespan)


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

    @field_serializer("published_at")
    def serialize_published_at(self, value: datetime | None) -> datetime | None:
        if value is None:
            return None
        return value.replace(tzinfo=timezone.utc) if value.tzinfo is None else value


@app.get("/sources", response_model=list[SourceResponse])
def list_sources():
    with SessionLocal() as db:
        return sources.list(db)


@app.get("/articles", response_model=list[ArticleResponse])
def list_articles(offset: int = Query(0, ge=0), limit: int = Query(50, ge=1, le=100)):
    with SessionLocal() as db:
        return articles.list(db, offset=offset, limit=limit)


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


ids = []


@app.get("/id")
async def get_all_ids():
    return {"ids": ids}


@app.get("/id/{id}")
async def get_id(id: int):
    if id in ids:
        return {"message": "id found"}
    raise HTTPException(status_code=404, detail="id not found")


@app.post("/id/{id}", status_code=201)
async def post_id(id: int):
    if id in ids:
        raise HTTPException(status_code=409, detail="ID already exists")
    ids.append(id)
    return {"message": "id added"}
