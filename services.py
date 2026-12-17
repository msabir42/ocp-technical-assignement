from requests import RequestException
from sqlalchemy import or_, select, update
from sqlalchemy.dialects.sqlite import insert

from data.htmls import article_body
from data.normalize import normalize_article
from data.sources import collect_articles, sources
from db.connect import SessionLocal
from db.models import Article, Source, SourceType


def ingest_articles(*, limit_per_source: int | None = None) -> list[dict]:
    """Collect and store articles, with a separate result for each source."""
    results = []
    for source in sources:
        result = {
            "source": source["name"],
            "collected": 0,
            "inserted": 0,
            "duplicates": 0,
            "invalid": 0,
            "error": None,
        }
        results.append(result)
        try:
            raw_articles = collect_articles(source)
        except (RequestException, OSError, ValueError, KeyError) as error:
            result["error"] = str(error)
            continue

        result["collected"] = len(raw_articles)
        normalized = []
        for article in raw_articles:
            try:
                item = normalize_article(article)
                if source["name"] == "World Fertilizer" and item["body"]:
                    item["body"] = "Summary: " + item["body"]
                normalized.append(item)
            except ValueError:
                result["invalid"] += 1

        with SessionLocal.begin() as db:
            db.execute(
                insert(Source)
                .values(name=source["name"], url=source["url"], type=SourceType(source["type"]))
                .on_conflict_do_nothing(index_elements=[Source.url])
            )
            source_id = db.execute(
                select(Source.id).where(Source.url == source["url"])
            ).scalar_one()

            for article in normalized[:limit_per_source]:
                article_id = db.scalar(
                    insert(Article)
                    .values(**article, source_id=source_id)
                    .on_conflict_do_nothing(index_elements=[Article.url])
                    .returning(Article.id)
                )
                if article_id is None:
                    result["duplicates"] += 1
                else:
                    result["inserted"] += 1

    for result in results:
        if result["source"] == "World Fertilizer":
            enrich_world_fertilizer(result)
    return results


def enrich_world_fertilizer(result):
    pending = or_(Article.body.is_(None), Article.body == "", Article.body.startswith("Summary: "))
    with SessionLocal() as db:
        rows = db.execute(
            select(Article.id, Article.url).join(Source)
            .where(Source.name == "World Fertilizer", pending)
        ).all()

    result["bodies_updated"] = 0
    result["body_failures"] = []
    for article_id, url in rows:
        try:
            body = article_body(url)
            if not body:
                raise ValueError("No article paragraphs found")
        except (RequestException, OSError, ValueError) as exc:
            result["body_failures"].append({"url": url, "error": str(exc)})
            continue
        with SessionLocal.begin() as db:
            result["bodies_updated"] += db.execute(
                update(Article).where(Article.id == article_id, pending)
                .values(body=body, embedding=None, topic=None, topic_score=None)
                .execution_options(synchronize_session=False)
            ).rowcount
