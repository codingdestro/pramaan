"""Fetch official model prices into the cached JSON table."""

import html as html_lib
import json
import re
from datetime import UTC, datetime
from pathlib import Path

import httpx

from pramaan.config import Settings
from pramaan.llm.registry import MODELS

SOURCE = "https://commandcode.ai/models"
OUTPUT = Path(__file__).resolve().parents[1] / "src" / "pramaan" / "llm" / "prices.json"


def _normalize(name: str) -> str:
    lowered = re.sub(r"\((latest|exp)\)", "", name.lower())
    return re.sub(r"[^a-z0-9]+", " ", lowered).strip()


def _money(text: str) -> float | None:
    if "free" in text.lower():
        return 0.0
    match = re.search(r"\$([0-9]+(?:\.[0-9]+)?)", text)
    return None if match is None else float(match.group(1))


def _cell_texts(row: str) -> list[str]:
    cells = re.findall(r"<td[^>]*>(.*?)</td>", row, re.S)
    return [html_lib.unescape(re.sub(r"<[^>]+>", " ", cell)).strip() for cell in cells]


def parse_models_html(page: str) -> dict[str, dict[str, object]]:
    rows: dict[str, dict[str, object]] = {}
    for row in re.findall(r"<tr[^>]*>(.*?)</tr>", page, re.S):
        name_match = re.search(
            r'<a[^>]*href="/models/[^"]+"[^>]*>.*?<span[^>]*>(.*?)</span>',
            row,
            re.S,
        )
        if name_match is None:
            continue
        name = html_lib.unescape(re.sub(r"<[^>]+>", "", name_match.group(1))).strip()
        cells = _cell_texts(row)
        if len(cells) < 6:
            continue
        input_price = _money(cells[3])
        output_price = _money(cells[4])
        cache_read = _money(cells[5])
        if input_price is None or output_price is None:
            continue
        peak = re.search(r"peak \$([0-9.]+) / \$([0-9.]+)", row, re.IGNORECASE)
        rows[_normalize(name)] = {
            "name": name,
            "input_per_mtok": input_price,
            "output_per_mtok": output_price,
            "cache_read_per_mtok": cache_read or 0.0,
            "peak_input_per_mtok": float(peak.group(1)) if peak else None,
            "peak_output_per_mtok": float(peak.group(2)) if peak else None,
            "note": ("Off-peak shown; peak 01-04 and 06-10 UTC, Mon-Fri" if peak else ""),
        }
    return rows


def gateway_names() -> dict[str, str]:
    settings = Settings()
    if settings.api_key is None:
        raise SystemExit("Set CMD_API_KEY to fetch model names.")
    response = httpx.get(
        settings.gateway_root.rstrip("/") + "/v1/models",
        headers={"Authorization": f"Bearer {settings.api_key.get_secret_value()}"},
        timeout=30,
    )
    response.raise_for_status()
    return {
        item["id"]: item["name"]
        for item in response.json().get("data", [])
        if "id" in item and "name" in item
    }


def main() -> int:
    page = httpx.get(SOURCE, timeout=30)
    page.raise_for_status()
    rows = parse_models_html(page.text)
    names = gateway_names()
    models: dict[str, dict[str, object]] = {}
    missing: list[str] = []
    for model_id in sorted({spec.model for spec in MODELS.values()}):
        name = names.get(model_id)
        row = rows.get(_normalize(name)) if name else None
        if row is None:
            missing.append(model_id)
            continue
        models[model_id] = row
    payload = {
        "source": SOURCE,
        "fetched_at": datetime.now(UTC).isoformat(),
        "currency": "USD",
        "unit": "per_million_tokens",
        "models": models,
    }
    OUTPUT.write_text(json.dumps(payload, indent=2) + "\n", encoding="utf-8")
    print(f"wrote {len(models)} models to {OUTPUT}")
    if missing:
        print("missing:", ", ".join(missing))
    return 0 if not missing else 1


if __name__ == "__main__":
    raise SystemExit(main())
