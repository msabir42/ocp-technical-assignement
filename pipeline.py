"""Run the full pipeline once: collect, embed, classify, then review duplicates and generate signals."""
import argparse

from requests import RequestException

from ai.classification import classify_articles
from db.connect import Base, engine, ensure_topic_columns
from db.topics import seed_topics
from ai.embed import backfill_embeddings
from data.services import ingest_articles
from ai.signals import generate_signals


def run_pipeline(articles_per_feed=None):
    Base.metadata.create_all(engine)
    ensure_topic_columns(engine)
    seed_topics(engine)

    print("1/4 Collecting articles...", flush=True)
    for source in ingest_articles(limit_per_source=articles_per_feed):
        print(f"  {source['source']}: {source['inserted']} new, {source['duplicates']} already saved", flush=True)
        if source["error"]:
            print(f"  Feed error: {source['error']}", flush=True)

    print("2/4 Embedding articles...", flush=True)
    print(f"  Added {backfill_embeddings()} embeddings", flush=True)

    print("3/4 Classifying topics...", flush=True)
    print(f"  Topics: {dict(classify_articles())}", flush=True)

    print("4/4 Reviewing duplicates and generating signals...", flush=True)
    print(f"  Signals created: {generate_signals()}", flush=True)


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--articles-per-feed", type=int, default=None,
                        help="maximum articles read per feed (default: all)")
    args = parser.parse_args()
    if args.articles_per_feed is not None and args.articles_per_feed < 1:
        parser.error("--articles-per-feed must be at least 1")
    try:
        run_pipeline(args.articles_per_feed)
    except (RuntimeError, RequestException) as error:
        raise SystemExit(str(error))


if __name__ == "__main__":
    main()
