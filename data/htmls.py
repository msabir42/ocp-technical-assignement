import re
from datetime import datetime, timezone
from urllib.parse import urljoin, urlsplit

import requests
from bs4 import BeautifulSoup

if __package__:
    from .fetch import fetch
else:
    from fetch import fetch


def parse(website: str) -> list[dict]:
    """Read World Fertilizer news cards for subsequent body collection."""
    errors = []
    for url in dict.fromkeys([website, urljoin(website, "/")]):
        try:
            articles = extract_articles(fetch(url))
        except requests.RequestException as exc:
            errors.append(str(exc))
            continue
        if articles:
            return articles
        errors.append(f"No dated article links on {url}")
    raise ValueError(" | ".join(errors))


def extract_articles(response):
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


def article_body(url: str) -> str:
    if urlsplit(url).hostname != "www.worldfertilizer.com":
        raise ValueError("Unexpected article host")
    page = BeautifulSoup(fetch(url).content, "html.parser")
    for tag in page.select("nav, aside, footer, form, script, style, .advertisement"):
        tag.decompose()
    root = page.select_one('[itemprop="articleBody"], .article-body, .article-content')
    if root:
        paragraphs = root.find_all("p")
    else:
        heading = page.find("h1")
        if not heading:
            return ""
        paragraphs = heading.find_all_next(["p", "h2", "h3"])
    lines = []
    for tag in paragraphs:
        text = tag.get_text(" ", strip=True)
        if re.match(r"^(you might also like|related (articles|news)|read more|published by|subscribe|register for|for more information)", text, re.I):
            break
        if tag.name == "p" and text and text not in lines:
            lines.append(text)
    return " ".join(lines)
