from __future__ import annotations

from typing import Any

from bs4 import BeautifulSoup

RAW_COLUMNS = [
    "source_file",
    "card_index",
    "record_id",
    "observed_at",
    "group",
    "x",
    "y",
]


def _extract_text(card: Any, selector: str) -> str:
    element = card.select_one(selector)
    if element is None:
        return ""
    return element.get_text(" ", strip=True)


def _extract_attr(card: Any, selector: str, attr: str) -> str:
    element = card.select_one(selector)
    if element is None:
        return ""
    value = element.get(attr)
    return value.strip() if isinstance(value, str) else ""


def parse_page(html: str, source_file: str) -> list[dict[str, Any]]:
    soup = BeautifulSoup(html, "html.parser")
    container = soup.select_one("main#measurements")
    if container is None:
        raise ValueError(
            f"Помилка структури сторінки '{source_file}': "
            "відсутній контейнер main#measurements."
        )

    cards = container.select("article.measurement")
    if not cards:
        raise ValueError(
            f"Помилка структури сторінки '{source_file}': "
            "відсутні картки article.measurement."
        )

    records: list[dict[str, Any]] = []
    for index, card in enumerate(cards, start=1):
        raw_id = card.get("data-id")
        record_id = raw_id.strip() if isinstance(raw_id, str) else ""

        records.append(
            {
                "source_file": source_file,
                "card_index": index,
                "record_id": record_id,
                "observed_at": _extract_attr(card, "time", "datetime"),
                "group": _extract_text(card, ".group"),
                "x": _extract_text(card, ".x"),
                "y": _extract_text(card, ".y"),
            }
        )

    return records
