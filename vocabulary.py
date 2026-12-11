"""Официальная колода и фиксированный словарь смысловых связей."""

import json
from collections import defaultdict

from .russian import DATA, normalize

CARDS = tuple(json.loads((DATA / "original.json").read_text(encoding="utf-8")))
CARD_KEYS = frozenset(normalize(card) for card in CARDS)
ASSOCIATION_STRENGTHS = (1.0, 0.94, 0.83, 0.73, 0.67)


def load_links() -> dict[str, dict[str, float]]:
    links = defaultdict(dict)

    def add(clue: str, card: str, strength: float) -> None:
        key = normalize(card)
        if key not in CARD_KEYS or key == normalize(clue):
            return
        previous_strength = links[clue].get(key, 0)
        links[clue][key] = max(strength, previous_strength)

    for row in (DATA / "associations.txt").read_text(encoding="utf-8").splitlines():
        card, words = row.split(":")
        for index, word in enumerate(words.split()):
            # Слова перечислены от самой сильной ассоциации к слабой.
            strength = ASSOCIATION_STRENGTHS[min(index, len(ASSOCIATION_STRENGTHS) - 1)]
            add(word, card, strength)
            if normalize(word) in CARD_KEYS:
                add(card, word, strength - 0.06)
    for row in (DATA / "topics.txt").read_text(encoding="utf-8").splitlines():
        if not row or row.startswith("#"):
            continue
        clue, words = row.split(":")
        for index, word in enumerate(words.split()):
            add(clue, word, 0.85 if index < 4 else 0.76)
    return dict(links)


LINKS = load_links()
