"""Подключение стратегии к кнопке преподавателя и локальные проверки."""

import argparse

from student.strategy import get_clue
from support.llm import MODEL, ModelUnavailable, ask


def main() -> None:
    parser = argparse.ArgumentParser(description="Агент-капитан TypeOwl")
    modes = parser.add_mutually_exclusive_group()
    modes.add_argument("--demo", action="store_true", help="Подсказка на локальной доске без модели")
    modes.add_argument("--check-model", action="store_true", help="Проверка локальной Ollama")
    args = parser.parse_args()
    if args.check_model:
        try:
            response = ask("Напиши только слово «готово».")
            if not response:
                raise ModelUnavailable(f"Модель {MODEL} вернула пустой ответ.")
            print(f"Локальная {MODEL} отвечает.")
        except ModelUnavailable as error:
            parser.exit(1, f"{error} Откройте Ollama и заранее выполните ollama pull {MODEL}.\n")
    elif args.demo:
        ours = "луна спутник концерт рукав карлик канал берёза бокс".split()
        opponents = "тарелка камень вилка морковь киви банк альбом мышь".split()
        neutral = "блин стадион рубашка подкова орёл игла область".split()
        assassin = ["яд"]
        print(get_clue({
            "ours": ours, "opponents": opponents, "neutral": neutral, "assassin": assassin,
            "all": ours + opponents + neutral + assassin + ["волна"],
        }, use_model=False))
    else:
        from support.browser import play

        play(get_clue)


if __name__ == "__main__":
    main()
