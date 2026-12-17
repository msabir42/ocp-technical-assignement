import os
from urllib.parse import urlencode

if __package__:
    from . import api, htmls, rss
else:
    import api, htmls, rss


sources = [
    {
        "name": "Supply Chain Dive",
        "url": "https://www.supplychaindive.com/feeds/news/",
        "type": "rss",
        "category": "supply_chain",
    },
    {
        "name": "World Fertilizer",
        "url": "https://www.worldfertilizer.com/news/",
        "type": "html",
        "category": "materials"
    },
    {
        "name": "Google News",
        "url": "https://news.google.com/rss/search?" + urlencode({
            "q": '(fertilizer OR fertiliser OR ammonia OR "phosphate rock" OR sulfur OR sulphur OR "natural gas") (exports OR sanctions OR tariffs OR supply OR trade) when:7d',
            "hl": "en-US",
            "gl": "US",
            "ceid": "US:en",
        }),
        "type": "rss",
        "category": "geopolitics",
    },
    {
        "name": "EIA",
        "url": "https://www.eia.gov/rss/todayinenergy.xml",
        "type": "rss",
        "category": "energy"
    }
]


gdelt = {
    "name": "GDELT",
    "url": "https://api.gdeltproject.org/api/v2/doc/doc",
    "type": "api",
    "category": "geopolitics",
    "query": '(sulfur OR sulphur OR ammonia OR "phosphate rock" OR "natural gas" OR fertilizer OR fertiliser) sourcelang:english',
}

if os.getenv("ENABLE_GDELT") == "1":
    sources.append(gdelt)


def collect_articles(source: dict) -> list[dict]:
    parsers = {"rss": rss.parse, "html": htmls.parse, "api": api.parse}
    kind = source["type"]
    options = {"query": source["query"]} if kind == "api" else {}
    return parsers[kind](source["url"], **options)


def main():
    for source in sources:
        try:
            for article in collect_articles(source):
                print(source["name"], article["title"], article["url"], sep=" | ")
        except Exception as error:
            print(f"{source['name']}: {error}")


if __name__ == "__main__":
    main()
