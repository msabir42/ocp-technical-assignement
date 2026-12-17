if __package__:
    from .fetch import fetch
else:
    from fetch import fetch


def parse(website: str, query: str = "geopolitics") -> list[dict]:
    """Read GDELT DOC article metadata; seendate is not a publication date."""
    response = fetch(website, params={
        "query": query, "mode": "ArtList", "format": "json",
        "timespan": "7d", "maxrecords": 100, "sort": "DateDesc",
    })
    try:
        payload = response.json()
    except ValueError as exc:
        raise ValueError(f"GDELT returned non-JSON: {response.text[:200]}") from exc
    if not isinstance(payload, dict) or not isinstance(payload.get("articles"), list):
        raise ValueError(f"GDELT missing article list: {response.text[:200]}")
    entries = payload["articles"]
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
