"""Нормализация русского текста и проверка родственных слов для фиксированного словаря."""

import re
import unicodedata
from collections import defaultdict
from functools import lru_cache
from pathlib import Path

DATA = Path(__file__).with_name("data")
RUSSIAN_WORD = re.compile(r"[а-яё]+", re.IGNORECASE)
INFLECTION = re.compile(
    r"(?:иями|ями|ами|ого|ему|ыми|ими|ая|яя|ое|ее|ий|ый|ой|ую|юю|"
    r"ов|ев|ей|ом|ем|ам|ям|ах|ях|ью|ия|ие|ию|иям|а|я|е|ё|о|и|ы|у|ю|ь)$"
)
DISALLOWED_WORDS = frozenset(
    "аэс бмп бтр вуз гэс дзот дот завуч загс имхо колхоз комсомол лазер лазерный "
    "мид мчс нэп радар рэп сми совхоз спецназ тэс тэц юнеско бигбен экшен ресепшен железнаядорога".split()
)


def normalize(text: str) -> str:
    text = unicodedata.normalize("NFC", text)
    text = text.replace("\u0301", "")
    return text.lower().replace("ё", "е").strip()


def russian_words(text: str) -> list[str]:
    return RUSSIAN_WORD.findall(normalize(text))


def load_families() -> dict[str, set[str]]:
    families = defaultdict(set)
    for index, line in enumerate((DATA / "families.txt").read_text(encoding="utf-8").splitlines()):
        for word in line.split():
            families[normalize(word)].add(str(index))
    extra = (DATA / "extra_families.txt").read_text(encoding="utf-8")
    for group in extra.splitlines():
        if not group or group.startswith("#"):
            continue
        for word in group.split():
            families[normalize(word)].add(group)
    return dict(families)


FAMILIES = load_families()


@lru_cache(maxsize=16384)
def word_families(word: str) -> frozenset[str]:
    word = normalize(word)
    stem = INFLECTION.sub("", word)
    families = {f"word:{word}", *FAMILIES.get(word, ())}
    if len(stem) >= 3:
        families.add(f"stem:{stem}")
    if len(word) >= 3:
        families.add(f"stem:{word}")
    return frozenset(families)


def looks_related(hint: str, card: str) -> bool:
    short, long = sorted((normalize(hint), normalize(card)), key=len)
    # Компоненты сложных слов, даже если семьи в словаре различаются.
    if len(short) < 5:
        return False
    if short in long:
        return True
    return len(short) >= 6 and short[:5] == long[:5]


def load_compounds() -> dict[str, tuple[str, ...]]:
    compounds = {}
    for line in (DATA / "compounds.txt").read_text(encoding="utf-8").splitlines():
        if line and not line.startswith("#"):
            word, parts = line.split(":")
            compounds[normalize(word)] = tuple(russian_words(parts))
    return compounds


COMPOUNDS = load_compounds()


def word_components(word: str) -> tuple[str, ...]:
    word = normalize(word)
    return (word, *COMPOUNDS.get(word, ()))
