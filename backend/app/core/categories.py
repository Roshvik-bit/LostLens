from typing import Literal

ITEM_CATEGORIES: tuple[str, ...] = (
    "bags_backpacks",
    "electronics",
    "phones_accessories",
    "documents_stationery",
    "clothing",
    "keys_accessories",
    "water_bottles_containers",
    "books",
    "sports_equipment",
    "other",
)

ItemCategory = Literal[
    "bags_backpacks",
    "electronics",
    "phones_accessories",
    "documents_stationery",
    "clothing",
    "keys_accessories",
    "water_bottles_containers",
    "books",
    "sports_equipment",
    "other",
]

LOST_ALLOWED_TRANSITIONS: dict[str, set[str]] = {
    "open": {"resolved", "closed"},
    "resolved": {"closed"},
    "closed": set(),
}

FOUND_ALLOWED_TRANSITIONS: dict[str, set[str]] = {
    "available": {"handed_over", "closed"},
    "handed_over": {"closed"},
    "closed": set(),
}
