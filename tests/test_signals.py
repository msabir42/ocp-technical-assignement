import json
import unittest
from unittest.mock import patch

import numpy as np
from sqlalchemy import create_engine

import main
from db.connect import Base, SessionLocal, engine
from db.models import Article, Priority
from ai.signals import generate_signals


class SignalTest(unittest.TestCase):
    def setUp(self):
        memory = create_engine("sqlite://")
        self.addCleanup(memory.dispose)
        Base.metadata.create_all(memory)
        SessionLocal.configure(bind=memory)
        self.addCleanup(SessionLocal.configure, bind=engine)

    def add_article(self, name, topic="sulfur"):
        with SessionLocal.begin() as db:
            db.add(Article(
                title=name, topic=topic, url=f"https://example.org/{name}",
                source_id=1, embedding=np.ones(384, dtype=np.float32).tobytes(),
            ))

    @patch("ai.deduplication.ask_json")
    @patch("ai.signals.ask_json")
    def test_review_and_save(self, extract, review):
        self.add_article("first")
        self.add_article("second")
        self.add_article("update")
        self.add_article("ignored", "other")
        review.side_effect = [
            json.dumps({"label": label, "reason": "Test"})
            for label in ["duplicate", "related", "uncertain"]
        ]
        extract.return_value = json.dumps({"signal": {
            "title": "Shutdown", "material": "Sulfur", "priority": "high",
            "reported_facts": "A plant closed.", "inferred_impact": "Supply could fall.",
            "priority_reason": "Immediate disruption.",
        }})
        self.assertEqual(generate_signals(), 2)
        self.assertEqual(generate_signals(), 0)
        self.assertEqual(review.call_count, 3)
        self.assertEqual(extract.call_count, 2)
        results = main.list_signals(Priority.HIGH)
        sources = [main.SignalResponse.model_validate(s).articles for s in results]
        self.assertEqual(sorted(map(len, sources)), [1, 2])
        self.assertEqual(main.list_signals(Priority.LOW), [])

    @patch("ai.signals.ask_json", return_value='{"signal": null}')
    def test_no_signal(self, extract):
        self.add_article("no-news")
        self.assertEqual(generate_signals(), 0)
        self.assertEqual(main.list_signals(), [])

    @patch("ai.signals.review_duplicates")
    @patch("ai.signals.extract_signal")
    def test_confirmed_duplicate_chain_keeps_all_sources(self, extract, review):
        from ai.signals import Signal

        for name in ("original", "local-report", "wire-copy", "regional-report"):
            self.add_article(name)
        # 1—3—4—2: neither of the first two articles is directly linked to the other.
        review.return_value = [
            {"label": "duplicate", "id_a": a, "id_b": b}
            for a, b in [(1, 3), (3, 4), (2, 4)]
        ]
        extract.return_value = Signal(
            title="Plant shutdown", material="Sulfur", priority=Priority.HIGH,
            reported_facts="The plant stopped production.", inferred_impact="Supply may tighten.",
            priority_reason="Immediate disruption.",
        )
        self.assertEqual(generate_signals(), 1)
        extract.assert_called_once()
        [saved] = main.list_signals()
        self.assertEqual({a.id for a in saved.articles}, {1, 2, 3, 4})

        self.add_article("late-copy")
        review.return_value = [{"label": "duplicate", "id_a": 1, "id_b": 5}]
        self.assertEqual(generate_signals(), 0)
        extract.assert_called_once()
        self.assertEqual(len(main.list_signals()[0].articles), 5)
