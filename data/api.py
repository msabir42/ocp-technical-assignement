import requests



def parse(website: str, query: str = "geopolitics") -> list[dict]:
    """Read GDELT DOC article metadata; seendate is not a publication date."""
    response = requests.get(website, params={
        "query": query, "mode": "ArtList", "format": "json",
    }, timeout=30)
    response.raise_for_status()
    entries = response.json()["articles"]
    articles = []
    for entry in entries:
        title = (entry.get("title") or "").strip()
        url = (entry.get("url") or "").strip()
        if title and url:
            articles.append({
                "title": title, "url": url,
                "body": entry.get("description") or None, "published_at": None,
            })
    return articles
