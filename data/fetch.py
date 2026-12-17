import time

import requests


def fetch(url, **kwargs):
    """Retry one transient failure, respecting short rate-limit delays."""
    for attempt in range(2):
        try:
            response = requests.get(
                url, headers={"User-Agent": "MarketSwell/0.1 (news collector)"},
                timeout=(8, 30), **kwargs
            )
        except (requests.Timeout, requests.ConnectionError):
            if attempt:
                raise
            time.sleep(6)
            continue
        if not attempt and response.status_code in (429, 500, 502, 503, 504):
            delay = response.headers.get("Retry-After", "6")
            if delay.isdecimal() and int(delay) <= 30:
                time.sleep(max(6, int(delay)))
                continue
        response.raise_for_status()
        return response
