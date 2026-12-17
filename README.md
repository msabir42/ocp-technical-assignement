# MarketSwell

MarketSwell turns fertilizer and energy news into a procurement watchlist. Open a signal to see what the source reported, how it could affect a buyer, why it received its priority and which articles support it.

![MarketSwell overview showing the top procurement signal, its evidence and coverage across four feeds](demo/dashboard.webp)

## Run the assessment demo

From the repository root, use Python 3.12 or 3.13. Install dependencies once.

```sh
python3 -m venv .venv
source .venv/bin/activate
python -m pip install -r requirements.txt
```

Put `DEEPSEEK_API=your_kairos_key` in the local `.env` file, then run
`python demo.py`. Each run starts with an empty temporary SQLite database,
fetches one current article per feed by default, embeds and classifies them, then calls
`deepseek/v4.1-flash-fast` to review duplicates and generate procurement signals.
The terminal shows progress and feed errors. Open the
[live dashboard](http://127.0.0.1:8001/) once the server starts.
The first run can download MiniLM. Live results depend on feed availability,
article content and the model response. This run uses your Kairos credit.
The temporary database is removed when the demo exits. Use
`python demo.py --articles-per-feed 3` to process a larger live sample.

## Offline sample

Run `python demo.py --snapshot` to browse the saved assessment sample.

Open the [dashboard](http://127.0.0.1:8001/) to start with the highest-priority signal. The [Signals view](http://127.0.0.1:8001/#signals) lists the full watchlist. The packaged assessment snapshot contains 18 articles from four feeds and five manually reviewed example signals. The regional US gas example was adapted from a live model response. The other four were curated for the demo. Article records include abbreviated summaries and retain the source links, topic scores and embeddings from the original collection. The demo uses its own SQLite database. Browsing the saved results works offline after setup. Semantic search embeds the query at request time and requires the MiniLM model to be available locally.

1. Open the Elessent signal and follow its source. The company announced an immediate US$1 per litre increase for its cesium-promoted sulfuric acid catalysts, subject to contract terms. A buyer using those catalysts could check the pricing on open orders. The affected product matters here.
2. Filter by medium priority and compare the Egyptian phosphate plant targeting 500,000 tonnes per year in 2030. It gives buyers a future sourcing development to monitor. High comes first, followed by medium and low. Within each priority, the highest topic score among linked articles breaks ties. This score measures topical relevance. The priority expresses procurement urgency.
3. Run `python mock_demo.py` in another terminal to demonstrate event grouping. This in-memory example uses three fictional articles and simulated model replies. Two reports of a shutdown share one signal. The reopening gets its own signal.

For a search example, try “phosphate ore for a new fertilizer plant in Egypt” after caching the model. Run `python -m unittest discover` for the automated tests. Explore the REST API at [interactive API docs](http://127.0.0.1:8001/docs).

## How it works

| Stage | Implementation and rationale |
| --- | --- |
| Collect and normalize | RSS and HTML adapters collect titles, source URLs, text and publication dates when available. Cleaning markup and tracking parameters gives each record a consistent shape. A unique URL prevents repeated ingestion. |
| Filter for relevance | Multilingual MiniLM embeds the title and available text. The closest topic description sets the primary topic. A cosine score below 0.25 sends the article to `other`. |
| Identify repeated events | Compare vectors for relevant articles. Send pairs scoring at least 0.90 to the LLM to check the event, dates, actors and quantities. Confirmed duplicates can share a signal and retain their individual links. |
| Extract a signal | The LLM returns a reported fact, inferred impact, priority and reason, or skips the article. Pydantic validates the response structure. High means immediate disruption or major price risk, medium means a developing risk, and low covers routine updates. |
| Show the evidence | SQLite stores articles and signals with a many-to-many link. FastAPI exposes `/signals`, `/articles` and `/topics`. Jinja and local JavaScript render the dashboard. |

## Collect and analyze fresh articles

Start the regular app with `uvicorn main:app --port 8000`. It initializes the local working database at `db/db.sqlite3`. In another terminal with the environment active, run the stages in order.

```sh
curl -X POST http://127.0.0.1:8000/ingest
python embed.py
python classification.py
```

Ingestion reports per-feed counts and errors. It reads Supply Chain Dive, World Fertilizer, Google News and EIA. Feed length and availability vary. The first embedding run downloads the model. Both classification and search reuse it locally.

To generate fresh signals, configure your OpenAI-compatible provider in the repository's local `.env`. Set `USE_MOCK_LLM=false`, `DEEPSEEK_API` to the key, `DEEPSEEK_BASE_URL` to the provider's API base and `DEEPSEEK_MODEL` to its model ID. Run `python signals.py` and refresh [the working dashboard](http://127.0.0.1:8000/#signals). This sends article text to the configured provider and may incur charges.

## Interview walkthrough

Open the [five-slide PDF](MarketSwell-presentation.pdf), or open its [HTML source](presentation.html) locally and use the arrow keys to present. Allow 3 minutes for the buyer’s problem, 5 for the pipeline and design choices, 8 for the working demo, and 4 for limitations and discussion. Start the live run early enough to show both the feed and model progress and the resulting dashboard.

The topic threshold and duplicate threshold are starting assumptions. One primary label can miss secondary topics. Similarity screening can miss paraphrases, and an LLM can infer too much from a short headline. Analyst-labeled articles and event pairs would let us measure relevance recall, duplicate precision and priority agreement. For larger collections, incremental jobs, indexed candidate retrieval and pagination would address the current full-corpus scans.

One example to discuss in the interview is the air cargo rate story. The classifier assigned it to natural gas, although its headline concerns freight. A buyer who filtered only for logistics would miss it. This is a concrete case for testing topic labels against analyst judgments.
