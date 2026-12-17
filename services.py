from requests import RequestException
from sqlalchemy import select
from sqlalchemy.dialects.sqlite import insert

from data.normalize import normalize_article
from data.sources import collect_articles, sources
from db.connect import SessionLocal
from db.models import Article, Source, SourceType


def ingest_articles() -> list[dict]:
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
                normalized.append(normalize_article(article))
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

            for article in normalized:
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

    return results
