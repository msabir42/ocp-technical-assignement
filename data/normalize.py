from datetime import datetime, timezone
from urllib.parse import unquote_plus, urlsplit, urlunsplit

from bs4 import BeautifulSoup


def normalize_article(article: dict) -> dict:
    """Clean parser output and prepare it for the existing Article model."""
    title = " ".join((article.get("title") or "").split())
    raw_url = (article.get("url") or "").strip()
    url = urlsplit(raw_url)
    if not title or url.scheme not in {"http", "https"} or not url.hostname:
        raise ValueError("Article requires a title and an HTTP(S) URL")
    if url.username is not None or any(char.isspace() for char in raw_url):
        raise ValueError("Invalid article URL")

    tracking_keys = {"fbclid", "gclid", "mc_cid", "mc_eid"}
    query_parts = []
    for part in url.query.split("&"):
        key = unquote_plus(part.partition("=")[0]).lower()
        if key and not key.startswith("utm_") and key not in tracking_keys:
            query_parts.append(part)
    canonical_url = urlunsplit(
        (url.scheme, url.netloc.lower(), url.path or "/", "&".join(query_parts), "")
    )

    body = article.get("body")
    if body:
        markup = BeautifulSoup(body, "html.parser")
        for tag in markup.select("script, style"):
            tag.decompose()
        body = " ".join(markup.get_text(" ", strip=True).split()) or None

    published_at = article.get("published_at")
    if isinstance(published_at, datetime) and published_at.utcoffset() is not None:
        # SQLite's DateTime column stores UTC without the timezone offset.
        published_at = published_at.astimezone(timezone.utc).replace(tzinfo=None)
    else:
        published_at = None

    return {
        "title": title,
        "url": canonical_url,
        "body": body or None,
        "published_at": published_at,
    }
