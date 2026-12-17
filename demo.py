"""Run the live interview demo with a fresh local database."""
import argparse
import os
from pathlib import Path
from shutil import copyfile
from tempfile import TemporaryDirectory

import uvicorn


def run_live(port, articles_per_feed):
    from dotenv import load_dotenv

    load_dotenv(Path(__file__).with_name(".env"))
    if not os.getenv("DEEPSEEK_API"):
        raise SystemExit("Set DEEPSEEK_API in .env before starting the live demo.")
    os.environ.setdefault("DEEPSEEK_BASE_URL", "https://77.216.219.159/v1")
    os.environ.setdefault("DEEPSEEK_MODEL", "deepseek/v4.1-flash-fast")

    with TemporaryDirectory(prefix="marketswell-live-") as folder:
        os.environ["MARKETSWELL_DB"] = str(Path(folder) / "demo.sqlite3")

        from ai.classification import classify_articles
        from db.connect import Base, engine
        from ai.embed import backfill_embeddings
        from main import app
        from data.services import ingest_articles
        from ai.signals import generate_signals

        Base.metadata.create_all(engine)
        print("Fetching current articles from the configured feeds...", flush=True)
        report = ingest_articles(limit_per_source=articles_per_feed)
        for source in report:
            print(f"{source['source']}: {source['inserted']} new articles", flush=True)
            if source["error"]:
                print(f"  Feed error: {source['error']}", flush=True)
        if not any(source["inserted"] for source in report):
            raise SystemExit("No articles were fetched. Check the feed errors and try again.")

        print("Embedding and classifying the articles...", flush=True)
        backfill_embeddings()
        print("Topics:", dict(classify_articles()), flush=True)
        print(f"Generating signals with {os.environ['DEEPSEEK_MODEL']}...", flush=True)
        print("Signals created:", generate_signals(), flush=True)
        app.state.run_pipeline = False
        uvicorn.run(app, host="127.0.0.1", port=port)


def run_snapshot(port, prepare):
    folder = Path(__file__).resolve().parent / "demo"
    database = folder / "marketswell.sqlite3"
    if not database.exists():
        copyfile(folder / "snapshot.sqlite3", database)
    os.environ["MARKETSWELL_DB"] = str(database)
    if prepare:
        print(database)
        return

    from main import app

    app.state.demo_snapshot = True
    app.state.run_pipeline = False
    uvicorn.run(app, host="127.0.0.1", port=port)


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--snapshot", action="store_true", help="open the saved offline sample")
    parser.add_argument("--prepare", action="store_true", help="prepare the offline sample and exit")
    parser.add_argument("--port", type=int, default=8001)
    parser.add_argument("--articles-per-feed", type=int, default=1,
                        help="maximum current articles per feed for the live run (default: 1)")
    args = parser.parse_args()
    if args.articles_per_feed < 1:
        parser.error("--articles-per-feed must be at least 1")
    if args.snapshot or args.prepare:
        run_snapshot(args.port, args.prepare)
    else:
        run_live(args.port, args.articles_per_feed)


if __name__ == "__main__":
    main()
