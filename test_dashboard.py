import unittest

from sqlalchemy import create_engine
from starlette.requests import Request

from db.connect import Base, SessionLocal, engine
from db.models import Article, Insight, Priority, Source, SourceType
from db.topics import seed_topics
from main import app


class DashboardTest(unittest.TestCase):
    def setUp(self):
        memory = create_engine("sqlite://")
        self.addCleanup(memory.dispose)
        Base.metadata.create_all(memory)
        seed_topics(memory)
        SessionLocal.configure(bind=memory)
        self.addCleanup(SessionLocal.configure, bind=engine)

    def render(self):
        route = next(route for route in app.routes if route.path == "/")
        return route.endpoint(Request({"type": "http", "headers": []})).body.decode()

    def test_empty_database(self):
        self.assertIn("No dated articles yet", self.render())

    def test_saved_signal(self):
        with SessionLocal.begin() as db:
            article = Article(
                title="Report <test>", topic="sulfur", url="https://example.org/report",
                source=Source(name="Test", url="https://example.org", type=SourceType.RSS),
            )
            db.add(Insight(
                title="Production halt", material="Sulfur", priority=Priority.HIGH,
                reported_facts="Plant closed", inferred_impact="Supply could fall",
                priority_reason="Immediate disruption", articles=[article],
            ))
        html = self.render()
        self.assertIn("Report &lt;test&gt;", html)
        self.assertIn('data-priority="high" data-topics="sulfur"', html)
        self.assertIn("Supply could fall", html)
        self.assertIn("https://example.org/report", html)

    def test_signal_priority_then_topic_score(self):
        with SessionLocal.begin() as db:
            source = Source(name="Test", url="https://example.org", type=SourceType.RSS)
            for title, priority, scores in [
                ("Strongest", Priority.HIGH, [0.1, 0.85]),
                ("Second", Priority.HIGH, [0.6]),
                ("Unscored", Priority.HIGH, [None]),
                ("Monitor", Priority.MEDIUM, [0.99]),
            ]:
                db.add(Insight(
                    title=title, material="Sulfur", priority=priority,
                    reported_facts="Report", inferred_impact="Impact", priority_reason="Reason",
                    articles=[Article(title=title, source=source, topic_score=score,
                                      url=f"https://example.org/{title}/{i}")
                              for i, score in enumerate(scores)],
                ))
        html = self.render()
        signals = html.split('id="signals"')[1]
        positions = [signals.index(title) for title in ("Strongest", "Second", "Unscored", "Monitor")]
        self.assertEqual(positions, sorted(positions))
        self.assertIn('<h2 id="lead-title">Strongest</h2>', html)
        self.assertIn("<td>0.85</td>", signals)
        self.assertLess(html.index('data-score="0.99"'), html.index('data-score="0.85"'))
