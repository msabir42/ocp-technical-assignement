import re
from datetime import datetime, timezone
from urllib.parse import urljoin, urlsplit

import requests
from bs4 import BeautifulSoup



def parse(website: str) -> list[dict]:
    """Read World Fertilizer news cards without downloading individual articles."""
    response = requests.get(website, timeout=30)
    response.raise_for_status()
    page = BeautifulSoup(response.content, "html.parser")
    articles = {}
    for link in page.select("a[href]"):
        url = urljoin(response.url, link["href"])
        path = urlsplit(url)
        match = re.fullmatch(r"/[^/]+/(\d{8})/[^/]+/?", path.path)
        if not match or path.netloc != urlsplit(response.url).netloc:
            continue
        heading = link.find(["h2", "h3"]) or link.find_parent(["h2", "h3"])
        title = (heading or link).get_text(" ", strip=True)
        if not title or (url in articles and not heading):
            continue
        card = link.find_parent("article")
        summary = (card or link).find("p")
        if not summary and heading:
            summary = heading.find_next_sibling("p")
        try:
            date = datetime.strptime(match[1], "%d%m%Y").replace(tzinfo=timezone.utc)
        except ValueError:
            date = None
        articles[url] = {
            "title": title, "url": url,
            "body": summary.get_text(" ", strip=True) if summary else None,
            "published_at": date,
        }
    return list(articles.values())
