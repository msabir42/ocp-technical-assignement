import os

import requests
from dotenv import load_dotenv

load_dotenv()
api_key = os.getenv("DEEPSEEK_API")
model = os.getenv("DEEPSEEK_MODEL") or "deepseek-flash"
base_url = (os.getenv("DEEPSEEK_BASE_URL") or "https://api.deepseek.com").rstrip("/")


def ask_json(prompt, data):
    if not api_key:
        raise RuntimeError("Set DEEPSEEK_API in the repository's .env file.")

    response = requests.post(
        f"{base_url}/chat/completions",
        headers={"Authorization": f"Bearer {api_key}"},
        json={
            "model": model,
            "messages": [
                {"role": "system", "content": prompt},
                {"role": "user", "content": data},
            ],
            "response_format": {"type": "json_object"},
        },
        timeout=90,
    )
    response.raise_for_status()
    return response.json()["choices"][0]["message"]["content"]
