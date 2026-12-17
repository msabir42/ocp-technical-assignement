import unittest
from datetime import datetime, timedelta, timezone
from unittest.mock import patch

from requests import Timeout
from sqlalchemy import create_engine, select

from db.connect import Base, SessionLocal, engine
from db.models import Article
from data.services import ingest_articles


class IngestTest(unittest.TestCase):
    def test_failed_feed_and_repeated_article(self):
        memory = create_engine("sqlite://")
        self.addCleanup(memory.dispose)
        Base.metadata.create_all(memory)
        SessionLocal.configure(bind=memory)
        self.addCleanup(SessionLocal.configure, bind=engine)
        sources = [
            {"name": name, "url": f"https://example.org/{name}", "type": "rss"}
            for name in ("offline", "available")
        ]
        article = {
            "title": "  Gas   stocks ",
            "url": "https://example.org/gas?utm_source=rss#latest",
            "body": "<p>Inventories rose.</p>",
            "published_at": datetime(2026, 12, 1, 15, tzinfo=timezone(timedelta(hours=2))),
        }
        with patch("data.services.sources", sources), patch("data.services.collect_articles", side_effect=[
            Timeout("timed out"), [article, {"title": "Missing link"}],
            Timeout("timed out"), [dict(article, url="https://example.org/gas")],
        ]):
            failed, first = ingest_articles()
            _, repeat = ingest_articles()
        self.assertEqual(failed["error"], "timed out")
        self.assertEqual((first["inserted"], first["invalid"], repeat["duplicates"]), (1, 1, 1))
        with SessionLocal() as db:
            saved = db.scalars(select(Article)).one()
            self.assertEqual((saved.title, saved.body, saved.url),
                             ("Gas stocks", "Inventories rose.", "https://example.org/gas"))
            self.assertEqual(saved.published_at, datetime(2026, 12, 1, 13))
