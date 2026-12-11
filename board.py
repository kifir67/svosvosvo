from collections.abc import Callable
from typing import TypedDict


class Board(TypedDict):
    """Доска капитана. Каждое поле — список слов так, как они написаны на карточках."""

    ours: list[str]  # Закрытые карточки своей команды.
    opponents: list[str]  # Закрытые карточки соперников.
    neutral: list[str]  # Закрытые нейтральные карточки.
    assassin: list[str]  # Закрытые чёрные карточки.
    all: list[str]  # Все надписи на доске, в том числе уже открытые.


GROUPS = ("ours", "opponents", "neutral", "assassin")
BOARD_SIZE = 25


def board_key(
    board: Board, card_keys: frozenset[str], normalize: Callable[[str], str],
) -> tuple[tuple[str, ...], ...]:
    """Проверить, что снимок шаблона описывает одну доску из официальной колоды."""
    if not isinstance(board, dict) or set(board) != {*GROUPS, "all"}:
        raise ValueError("Некорректный снимок доски капитана.")
    # Сортируем группы для сравнения двух снимков одной доски.
    ordered = []
    for group in (*GROUPS, "all"):
        words = board[group]
        if not isinstance(words, list) or not all(isinstance(word, str) for word in words):
            raise ValueError("Некорректные надписи на доске.")
        ordered.append(tuple(sorted(map(normalize, words))))
    ours, opponents, neutral, assassin, labels = ordered
    all_cards = set(labels)
    if len(labels) != BOARD_SIZE or len(all_cards) != BOARD_SIZE or not all_cards <= card_keys:
        raise ValueError("Выберите доску 5×5 с официальным набором Original.")
    closed_cards = ours + opponents + neutral + assassin
    unique_closed_cards = set(closed_cards)
    if not ours or len(assassin) != 1:
        raise ValueError("Дождитесь полной доски капитана.")
    if len(closed_cards) != len(unique_closed_cards) or not unique_closed_cards <= all_cards:
        raise ValueError("Дождитесь полной доски капитана.")
    return tuple(ordered)
