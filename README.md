# MarketSwell

MarketSwell turns fertilizer and energy news into a ranked list of market events for procurement analysts. Each signal shows what was reported, how it could affect a buyer, why it has its priority, and links to the source articles.

![MarketSwell dashboard with the top signal, article activity and topic coverage](demo/dashboard.webp)

## Run it

You need Python 3.12 or newer and [uv](https://docs.astral.sh/uv/). Without uv, run `pip install -r requirements.txt` in a virtual environment and drop `uv run` from the commands.

**Saved sample, no API key needed**

```sh
uv run python demo.py --snapshot
```

Open http://127.0.0.1:8001.

**Current news**

Create a `.env` file in the project folder. Any OpenAI-compatible provider works.

```
DEEPSEEK_API=your_key
DEEPSEEK_BASE_URL=https://your-provider/v1
DEEPSEEK_MODEL=your_model
```

```sh
uv run uvicorn main:app --port 8000
```

Open http://127.0.0.1:8000. The pipeline runs in the background each time the server starts, so refresh the page when the terminal says it has finished. It reads up to 5 articles per feed; set `ARTICLES_PER_FEED` to change that. The first run downloads the embedding model. LLM calls may cost money.

**Other commands**

```sh
uv run python pipeline.py --articles-per-feed 2     # run the pipeline without the server
uv run python mock_demo.py                          # show how repeated reports are merged
uv run python -m unittest discover -s tests -t .    # run the tests
```

The REST API is documented at `/docs` on the running server.

## How it works

```mermaid
flowchart LR
    S[News feeds] --> C[1. Collect] --> E[2. Embed] --> F[3. Filter] --> G[4. Group] --> X[5. Extract]
    C & E & F & X <--> D[(SQLite)]
    D --> G
    D --> A[FastAPI] --> U[Dashboard and REST API]
```

| Step | What it does |
| --- | --- |
| 1. Collect | Reads World Fertilizer, Supply Chain Dive, Google News and EIA. Cleans the text and links, and skips known URLs. |
| 2. Embed | Turns each article into a vector with a local multilingual MiniLM model. |
| 3. Filter | Gives each article its closest topic. Below a similarity of 0.25 it is marked `other` and ignored. |
| 4. Group | Finds pairs with a similarity of at least 0.90, then asks the LLM whether they report the same event. |
| 5. Extract | Asks the LLM for the reported facts, inferred impact, priority and reason. Pydantic checks the structure. |

Signals are sorted by priority, then by topic score. High means immediate disruption or major price risk, medium a developing risk, and low a routine update.

## Project structure

```
main.py        FastAPI app and REST API
pipeline.py    runs the five steps in order
demo.py        saved sample or live demo
mock_demo.py   duplicate grouping with made-up articles
ai/            embeddings, topic filter, duplicate review, signal extraction
data/          news feeds, text cleaning and saving
db/            database models and topics
web/           dashboard page, styles and script
demo/          saved sample database
tests/         automated tests
```

## Stack

| Part | Tools |
| --- | --- |
| Frontend | HTML rendered with Jinja2, CSS, plain JavaScript |
| Backend | Python, FastAPI, Uvicorn, SQLAlchemy, SQLite |
| Collection | Requests, feedparser, Beautiful Soup |
| AI | FastEmbed with multilingual MiniLM (local), a DeepSeek model through an OpenAI-compatible API, Pydantic, NumPy |

## Technical choices

- **Local embeddings before the LLM.** Filtering is free and only relevant articles reach the paid model.
- **Two-step duplicate check.** "Plant closes" and "plant reopens" read alike but are different events, so the LLM makes the final decision.
- **Facts separate from inference.** They are stored and displayed as separate fields.
- **SQLite and server-rendered pages.** Nothing else to install for a proof of concept.

## Assumptions and limitations

We assume headlines and summaries are detailed enough to spot an event, one main topic per article is enough, and an analyst checks a signal before acting on it.

- The 0.25 and 0.90 thresholds are starting values that have not been tested on labelled data.
- Topics can be wrong. In the sample, an air cargo story is labelled natural gas.
- The LLM sets priority from the article alone, without prices, stock levels or contracts.
- No code checks that the reported facts appear in the article.
- Every relevant article is compared with every other one, which will not scale to a large collection.
- The sample holds 18 real articles with shortened text. One of its five signals was adapted from a live model reply and four were written by hand, so it demonstrates the interface, not model accuracy.

## Next steps

1. Measure quality on articles labelled by an analyst, and verify facts against the source text.
2. Add price history, stock, storage and production data to the priority decision.
3. Use RAG to show the LLM similar past events. Consider GraphRAG for links between plants, suppliers, ports and orders.
4. For production: scheduled jobs, PostgreSQL with pgvector, login, monitoring, cost limits and Docker.
