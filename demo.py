"""Open the collected interview sample in its own local database."""
import argparse
import os
from pathlib import Path
from shutil import copyfile

import uvicorn


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--prepare", action="store_true", help="prepare the database and exit")
    parser.add_argument("--port", type=int, default=8001)
    args = parser.parse_args()
    folder = Path(__file__).resolve().parent / "demo"
    database = folder / "marketswell.sqlite3"
    if not database.exists():
        copyfile(folder / "snapshot.sqlite3", database)
    os.environ["MARKETSWELL_DB"] = str(database)
    if args.prepare:
        print(database)
        return

    from main import app

    app.state.demo_snapshot = True
    uvicorn.run(app, host="127.0.0.1", port=args.port)


if __name__ == "__main__":
    main()
