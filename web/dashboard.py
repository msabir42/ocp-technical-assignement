from collections import Counter
from datetime import timedelta
from pathlib import Path

from fastapi import Request
from fastapi.staticfiles import StaticFiles
from fastapi.templating import Jinja2Templates
from sqlalchemy import select
from sqlalchemy.orm import joinedload, defer

from db.connect import SessionLocal
from db.models import Article
from ai.retrieval import retrieve_articles

ROOT = Path(__file__).parent
templates = Jinja2Templates(directory=ROOT / "templates")


def activity(articles):
    dates = Counter(a.published_at.date() for a in articles if a.published_at)
    if not dates:
        return []
    days = [max(dates) - timedelta(days=i) for i in reversed(range(14))]
    return [{"date": day.strftime("%b %d"), "count": dates[day]} for day in days]


def setup_dashboard(app, list_topics, list_signals):
    app.mount("/static", StaticFiles(directory=ROOT / "static"), name="static")

    @app.get("/search")
    def search(q: str):
        return retrieve_articles(q, top_k=20)

    @app.get("/", include_in_schema=False)
    def dashboard(request: Request):
        with SessionLocal() as db:
            articles = db.scalars(
                select(Article).options(joinedload(Article.source), defer(Article.embedding))
                .order_by(Article.topic_score.desc().nulls_last(), Article.published_at.desc(), Article.id.desc())
            ).all()
        topics = sorted(list_topics(), key=lambda t: -t["article_count"])
        return templates.TemplateResponse(request=request, name="dashboard.html", context={
            "articles": articles,
            "demo_snapshot": getattr(app.state, "demo_snapshot", False),
            "signals": list_signals(),
            "topics": topics,
            "names": {t["slug"]: t["name"] for t in topics},
            "sources": sorted({a.source.name for a in articles if a.source}),
            "relevant": sum(a.topic not in (None, "other") for a in articles),
            "activity": activity(articles),
        })
