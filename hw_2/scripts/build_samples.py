"""Снимает Rick and Morty API в два фиксированных пакета.

batch_001 — персонажи 1–400 как в API.
batch_002 — персонажи 401–826 и изменённые копии id 1 и 8.
"""

import json
import ssl
import time
import urllib.error
import urllib.request
from copy import deepcopy
from pathlib import Path

try:
    import certifi
    SSL_CONTEXT = ssl.create_default_context(cafile=certifi.where())
except ImportError:
    SSL_CONTEXT = ssl.create_default_context()

API_URL = "https://rickandmortyapi.com/api/character"
ROOT = Path(__file__).resolve().parents[1]
OUTPUT = ROOT / "sample_data"
CHANGED_IDS = (1, 8)


def get_json(url: str, attempts: int = 6) -> dict:
    delay = 2.0
    last_error = None
    for attempt in range(1, attempts + 1):
        try:
            request = urllib.request.Request(url, headers={"User-Agent": "hw2-sample-builder"})
            with urllib.request.urlopen(request, timeout=30, context=SSL_CONTEXT) as response:
                return json.load(response)
        except urllib.error.HTTPError as exc:
            last_error = exc
            if exc.code not in (429, 500, 502, 503, 504):
                raise
            wait = float(exc.headers.get("Retry-After") or delay)
            print(f"HTTP {exc.code} для {url}, повтор {attempt}/{attempts} через {wait:.1f} с")
            time.sleep(wait)
            delay = min(delay * 2, 30)
        except urllib.error.URLError as exc:
            last_error = exc
            print(f"Ошибка запроса {url}, повтор {attempt}/{attempts}: {exc}")
            time.sleep(delay)
            delay = min(delay * 2, 30)
    raise RuntimeError(f"Не удалось получить {url}: {last_error}")


def fetch_characters() -> list[dict]:
    characters = []
    url = API_URL
    page = 1
    expected = None
    while url:
        payload = get_json(url)
        if expected is None:
            expected = payload["info"]["count"]
            print(f"API: {expected} персонажей, {payload['info']['pages']} страниц")
        batch = payload["results"]
        characters.extend(batch)
        print(f"Страница {page}: {len(batch)}")
        url = payload["info"]["next"]
        page += 1
        if url:
            time.sleep(0.75)
    if len(characters) != expected:
        raise RuntimeError(f"Собрано {len(characters)}, API сообщил {expected}")
    return characters


def change_character(raw: dict) -> dict:
    changed = deepcopy(raw)
    changed["status"] = "Dead" if raw.get("status") != "Dead" else "Alive"
    changed["location"] = {"name": "Earth (Homework Dimension)", "url": ""}
    return changed


def main() -> None:
    by_id = {item["id"]: item for item in fetch_characters()}
    missing = [item_id for item_id in range(1, 827) if item_id not in by_id]
    if missing:
        raise RuntimeError(f"В каталоге нет id: {missing[:10]}")

    batch_001 = [by_id[item_id] for item_id in range(1, 401)]
    batch_002 = [by_id[item_id] for item_id in range(401, 827)]
    changes = []
    for item_id in CHANGED_IDS:
        updated = change_character(by_id[item_id])
        batch_002.append(updated)
        changes.append(
            {
                "id": item_id,
                "name": by_id[item_id]["name"],
                "status_before": by_id[item_id]["status"],
                "status_after": updated["status"],
                "location_before": by_id[item_id]["location"]["name"],
                "location_after": updated["location"]["name"],
            }
        )

    OUTPUT.mkdir(parents=True, exist_ok=True)
    (OUTPUT / "batch_001.json").write_text(json.dumps(batch_001, ensure_ascii=False), encoding="utf-8")
    (OUTPUT / "batch_002.json").write_text(json.dumps(batch_002, ensure_ascii=False), encoding="utf-8")
    (OUTPUT / "changes.json").write_text(json.dumps(changes, ensure_ascii=False, indent=2), encoding="utf-8")
    print(f"batch_001: {len(batch_001)}")
    print(f"batch_002: {len(batch_002)}")
    print(json.dumps(changes, ensure_ascii=False, indent=2))


if __name__ == "__main__":
    main()
