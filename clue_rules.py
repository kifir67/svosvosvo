"""Проверка формата, словаря и родства с надписями на всей доске."""

import re
from collections.abc import Iterable
from functools import lru_cache

from .board import Board
from .russian import (
    DISALLOWED_WORDS, looks_related, normalize, russian_words, word_components, word_families,
)
from .vocabulary import LINKS

WORD = re.compile(r"[а-яё]{2,}", re.IGNORECASE)
VOCABULARY = frozenset(normalize(clue) for clue in LINKS if WORD.fullmatch(clue)) - DISALLOWED_WORDS


@lru_cache(maxsize=16384)
def related_words(clue: str, label: str) -> bool:
    for hint_part in word_components(clue):
        for label_part in word_components(label):
            if word_families(hint_part).intersection(word_families(label_part)):
                return True
            if looks_related(hint_part, label_part):
                return True
    return False


def allowed_words(words: Iterable[str], board: Board) -> list[str]:
    labels = [part for card in board["all"] for part in russian_words(card)]
    allowed = []
    for word in words:
        normalized_word = normalize(word)
        if not WORD.fullmatch(word) or normalized_word not in VOCABULARY:
            continue
        if any(related_words(normalized_word, label) for label in labels):
            continue
        allowed.append(word)
    return allowed


def validate_clue(clue: str, board: Board) -> str:
    match = re.fullmatch(r"([а-яё]{2,}) ([1-9][0-9]?)", clue.strip(), re.IGNORECASE)
    if not match:
        raise ValueError("Нужны одно русское слово и число.")
    word, count = match.groups()
    if int(count) > len(board["ours"]):
        raise ValueError("Число превышает количество оставшихся своих карточек.")
    if not allowed_words([word], board):
        raise ValueError("Слово запрещено правилами подсказки.")
    return f"{word} {count}"
