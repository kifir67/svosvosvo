"""Подбор кандидатов по словарю и проверка их понимания локальной Qwen."""

import re
from dataclasses import dataclass
from time import monotonic

from support.llm import ModelUnavailable, ask

from .board import GROUPS, Board
from .clue_rules import allowed_words, validate_clue
from .russian import normalize
from .vocabulary import LINKS


@dataclass(frozen=True)
class Plan:
    word: str
    targets: tuple[str, ...]
    score: float

    @property
    def text(self) -> str:
        return f"{self.word} {len(self.targets)}"


def strongest_link(links: dict[str, float], cards: list[str]) -> float:
    return max((links.get(card, 0) for card in cards), default=0)


def rank_plans(board: Board) -> list[Plan]:
    own_cards = [normalize(card) for card in board["ours"]]
    opponent_cards = [normalize(card) for card in board["opponents"]]
    neutral_cards = [normalize(card) for card in board["neutral"]]
    assassin_cards = [normalize(card) for card in board["assassin"]]

    # Если соперник близок к победе, допускаем больший риск обычного промаха.
    urgent = bool(opponent_cards) and (
        len(opponent_cards) == 1 or len(own_cards) >= len(opponent_cards) + 3
    )
    opponent_margin = 0.05 if urgent else 0.12
    last_opponent = len(opponent_cards) == 1
    if last_opponent:
        opponent_margin = 0.24
    neutral_margin = 0 if urgent else 0.07

    candidates = [word for word, links in LINKS.items() if any(card in links for card in own_cards)]
    allowed = allowed_words(candidates, board)
    ranked = []
    for word in allowed:
        links = LINKS[word]
        targets = sorted(own_cards, key=lambda card: (-links.get(card, 0), card))
        assassin_link = strongest_link(links, assassin_cards)
        opponent_link = strongest_link(links, opponent_cards)
        neutral_link = strongest_link(links, neutral_cards)
        risk = 0.65 * neutral_link + 0.9 * opponent_link + 1.4 * assassin_link

        best_plan = None
        for count, card in enumerate(targets, start=1):
            strength = links.get(card, 0)
            minimum = 0.65 if count == 1 else 0.75
            # Карточки идут от сильной связи к слабой. После первой неудачи
            # добавление новых карточек не сделает подсказку безопаснее.
            if strength < minimum:
                break
            if assassin_link >= strength - 0.24 or opponent_link >= strength - opponent_margin:
                break
            if count > 1 and neutral_link >= strength - neutral_margin:
                break

            chosen_cards = tuple(targets[:count])
            score = sum(links[target] for target in chosen_cards)
            score -= risk
            score += 0.25 * strength
            if best_plan is None or score > best_plan.score:
                best_plan = Plan(word, chosen_cards, score)

        if best_plan is not None:
            ranked.append(best_plan)

    # В запасном режиме допустим риск обычного промаха, но сохраняем
    # увеличенный запас между подсказкой и картой убийцы.
    if not ranked:
        for word in allowed:
            links = LINKS[word]
            target = max(own_cards, key=lambda card: links.get(card, 0))
            strength = links.get(target, 0)
            assassin_link = strongest_link(links, assassin_cards)
            if last_opponent and strongest_link(links, opponent_cards) >= strength - opponent_margin:
                continue
            if strength >= 0.67 and assassin_link < strength - 0.33:
                risk = strongest_link(links, opponent_cards + neutral_cards)
                score = strength - risk - 1.4 * assassin_link
                ranked.append(Plan(word, (target,), score))

    return sorted(ranked, key=lambda plan: (-plan.score, normalize(plan.word), plan.word))


def model_orders(plans: list[Plan], labels: list[str], seconds: float) -> dict[int, tuple[str, ...]]:
    cards = ", ".join(f"{i}={label}" for i, label in enumerate(labels, 1))
    candidates = "\n".join(f"{i}. {plan.word} ({len(plan.targets)})" for i, plan in enumerate(plans, 1))
    prompt = (
        "Ты игрок в Кодовые имена. Цвета карточек тебе неизвестны. Для каждой подсказки "
        "назови столько карточек, сколько указано в скобках, в порядке убывания связи. "
        "Формат каждой строки: номер_подсказки: номера_карточек_через_запятую. "
        "Например, 2: 17, 4. Без пояснений.\n"
        f"Карточки: {cards}\nПодсказки:\n{candidates}"
    )

    # Из ответа нужны только строки вида «2: 17, 4».
    line_format = r"\s*(\d{1,2})\s*[:.]\s*(\d{1,2}(?:\s*[, ]\s*\d{1,2})*)\s*"
    orders = {}
    for line in ask(prompt, timeout=seconds).splitlines():
        match = re.fullmatch(line_format, line)
        if not match:
            continue
        plan_number = int(match[1]) - 1
        card_numbers = [int(value) for value in re.findall(r"\d+", match[2])]
        if not 0 <= plan_number < len(plans):
            continue
        if any(number < 1 or number > len(labels) for number in card_numbers):
            continue
        if len(card_numbers) != len(set(card_numbers)):
            continue
        orders.setdefault(plan_number, tuple(labels[number - 1] for number in card_numbers))
    return orders


def safest_single(plans: list[Plan], board: Board) -> Plan | None:
    """После вето выбираем одну карту с наибольшим отрывом от опасных."""
    best = None
    best_key = None
    for plan in plans:
        links = LINKS[plan.word]
        target = plan.targets[0]
        strength = links[target]
        margins = [
            strength - strongest_link(links, [normalize(card) for card in board[group]]) - penalty
            for group, penalty in (("assassin", 0.24), ("opponents", 0.24 if len(board["opponents"]) == 1 else 0.12), ("neutral", 0.07))
            if board[group]
        ]
        key = (min(margins, default=strength), strength, plan.score)
        if best_key is None or key > best_key:
            best_key = key
            best = Plan(plan.word, (target,), plan.score)
    return best


def review(plans: list[Plan], board: Board, *, deadline: float | None = None) -> Plan | None:
    own_cards = {normalize(card) for card in board["ours"]}
    assassin_cards = {normalize(card) for card in board["assassin"]}
    labels = sorted({normalize(card) for group in GROUPS for card in board[group]})

    # Один запрос проверяет до четырёх вариантов. Второй нужен, только
    # если модель нашла опасные ассоциации у всей первой группы.
    if deadline is None:
        deadline = monotonic() + 38
    blocked = set()
    for start in range(0, min(len(plans), 8), 4):
        shortlist = plans[start:start + 4]
        seconds = min(19, deadline - monotonic())
        if seconds < 1:
            break
        try:
            orders = model_orders(shortlist, labels, seconds)
        except ModelUnavailable:
            break

        confirmed = []
        for plan_number, order in orders.items():
            plan = shortlist[plan_number]
            guesses = set(order[:len(plan.targets)])
            if assassin_cards.intersection(order):
                blocked.add(plan)
            elif not guesses <= own_cards:
                blocked.add(plan)
                prefix = []
                for card in order[:len(plan.targets)]:
                    if card not in plan.targets:
                        break
                    prefix.append(card)
                if prefix and len(order) == len(plan.targets):
                    score = plan.score * len(prefix) / len(plan.targets)
                    confirmed.append(Plan(plan.word, tuple(prefix), score))
            elif guesses == set(plan.targets):
                confirmed.append(plan)
        if confirmed:
            return max(confirmed, key=lambda plan: plan.score)
        if any(plan not in blocked for plan in shortlist):
            break

    # Если модель не подтвердила подсказку, возвращаемся к оценке словаря.
    if blocked:
        return safest_single([plan for plan in plans if plan not in blocked], board)
    return next(iter(plans), None)


def get_clue(board: Board, *, use_model: bool = True) -> str:
    if not board["ours"]:
        raise ValueError("На доске нет закрытых карточек вашей команды.")
    deadline = monotonic() + 38
    plans = rank_plans(board)
    best = review(plans, board, deadline=deadline) if plans and use_model else next(iter(plans), None)
    if best is None:
        raise ValueError("Не нашлась допустимая подсказка с достаточным запасом до убийцы.")
    return validate_clue(best.text, board)
