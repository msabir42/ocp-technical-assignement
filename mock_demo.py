"""Exercise the signal pipeline with fictional articles in an in-memory database."""
import json
import os
import subprocess
import sys
from pathlib import Path
from tempfile import TemporaryDirectory
from unittest.mock import patch

import numpy as np
from sqlalchemy import create_engine

import main
from db.connect import Base, SessionLocal, engine
from db.models import Article, Source, SourceType
from ai.signals import generate_signals


def ask_codex(prompt, data):
    with TemporaryDirectory() as folder:
        output = Path(folder) / "reply.json"
        subprocess.run(
            ["codex", "exec", "--ephemeral", "--sandbox", "read-only",
             "--skip-git-repo-check", "-o", str(output), "-"],
            input=f"{prompt}\nReturn raw JSON only. Do not use tools.\n{data}",
            env={k: v for k, v in os.environ.items() if k not in ("OPENAI_API_KEY", "CODEX_API_KEY", "DEEPSEEK_API")},
            cwd=folder, text=True, check=True, timeout=120,
            stdout=subprocess.DEVNULL,
        )
        return output.read_text()


def replay(prompt, data):
    news = json.loads(data)
    if isinstance(news, list):
        if news[0]["body"] == news[1]["body"]:
            return '{"label":"duplicate","reason":"Same plant and shutdown."}'
        return '{"label":"related","reason":"Reopening is a separate update."}'

    closed = "closed" in news["body"]
    return json.dumps({"signal": {
        "title": news["title"],
        "material": "Sulfur",
        "reported_facts": news["body"],
        "inferred_impact": "Supply could tighten." if closed else "Availability could improve.",
        "priority": "high" if closed else "medium",
        "priority_reason": "Production stopped." if closed else "Monitor delivery recovery.",
    }})


def seed_articles():
    shutdown = "Example Sulfur closed its plant on May 1 for repairs."
    stories = [
        ("Plant shutdown", shutdown),
        ("Sulfur production halted", shutdown),
        ("Production resumes", "Example Sulfur reopened its plant on May 4."),
    ]
    with SessionLocal.begin() as db:
        source = Source(name="Demo", url="https://example.org", type=SourceType.RSS)
        for i, (title, body) in enumerate(stories):
            # Force all three pairs through duplicate review.
            db.add(Article(title=title, body=body, source=source, topic="sulfur",
                           url=f"https://example.org/{i}", embedding=np.ones(384, dtype="f").tobytes()))


def run(reply):
    demo = create_engine("sqlite://")
    Base.metadata.create_all(demo)
    SessionLocal.configure(bind=demo)
    try:
        seed_articles()
        with patch("ai.deduplication.ask_json", reply), patch("ai.signals.ask_json", reply):
            generate_signals()
        for signal in main.list_signals():
            print(main.SignalResponse.model_validate(signal).model_dump_json(indent=2))
    finally:
        SessionLocal.configure(bind=engine)
        demo.dispose()


if __name__ == "__main__":
    run(ask_codex if "--codex" in sys.argv else replay)
