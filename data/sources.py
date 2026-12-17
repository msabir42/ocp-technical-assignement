if __package__:
    from . import api, htmls, rss
else:
    import api, htmls, rss


sources = [
    {
        "name": "World Fertilizer",
        "url": "https://www.worldfertilizer.com/news/",
        "type": "html",
        "category": "materials"
    },
    {
        "name": "GDELT",
        "url": "https://api.gdeltproject.org/api/v2/doc/doc",
        "type": "api",
        "category": "geopolitics",
        "query": '(sulfur OR sulphur OR ammonia OR "phosphate rock" OR "natural gas" OR fertilizer OR fertiliser) sourcelang:english',
    },
    {
        "name": "EIA",
        "url": "https://www.eia.gov/rss/todayinenergy.xml",
        "type": "rss",
        "category": "energy"
    }
]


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
