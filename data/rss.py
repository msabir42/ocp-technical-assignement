from datetime import datetime, timezone

import feedparser
import requests


def parse(website: str) -> list[dict]:
    """Read article fields from an RSS or Atom feed; body may be HTML."""
    response = requests.get(website, timeout=30)
    response.raise_for_status()
    headers = {name.lower(): value for name, value in response.headers.items()}
    headers.setdefault("content-location", response.url)
    feed = feedparser.parse(response.content, response_headers=headers)
    if not feed.entries and (feed.bozo or not feed.version):
        raise ValueError(f"Unreadable feed: {feed.get('bozo_exception', 'unknown format')}")

    articles = []
    for entry in feed.entries:
        title = entry.get("title", "").strip()
        url = entry.get("link", "").strip()
        if not title or not url:
            continue
        content = next((part.value for part in entry.get("content", []) if part.get("value")), None)
        published = entry.get("published_parsed")
        articles.append({
            "title": title,
            "url": url,
            "body": content or entry.get("summary"),
            "published_at": datetime(*published[:6], tzinfo=timezone.utc) if published else None,
        })
    return articles
