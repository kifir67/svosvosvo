import random
import unittest
from unittest.mock import patch

from student.clue_rules import allowed_words, related_words, validate_clue
from student.board import board_key
from student.russian import normalize, word_components
from student.strategy import Plan, get_clue, model_orders, review
from student.vocabulary import CARDS, CARD_KEYS
from support.llm import ModelUnavailable


class StrategyTests(unittest.TestCase):
    def setUp(self):
        self.board = {
            "ours": ["луна", "спутник"], "opponents": ["карта"],
            "neutral": ["пустыня"], "assassin": ["яд"],
            "all": ["луна", "спутник", "карта", "пустыня", "яд", "свет", "Нью-Йорк"],
        }

    def test_selects_two_cards(self):
        self.assertEqual(get_clue(self.board, use_model=False), "орбита 2")

    def test_falls_back_when_ollama_is_unavailable(self):
        with patch("student.strategy.ask", side_effect=ModelUnavailable) as ask:
            self.assertEqual(get_clue(self.board), "орбита 2")
        ask.assert_called_once()

    def test_rejects_forms_derivatives_and_bad_format_including_opened_cards(self):
        rejected = ["карты", "подсветка", "йорк", "загс", "чёрно-белый", "ночное небо", "moon"]
        self.assertEqual(allowed_words(rejected, self.board), [])
        with self.assertRaises(ValueError):
            validate_clue("орбита 3", self.board)

    def test_compounds_and_irregular_forms_in_both_directions(self):
        for card, clue in (
            ("небоскрёб", "небо"), ("небоскрёб", "небосвод"), ("утконос", "утка"),
            ("утконос", "нос"), ("водолаз", "вода"), ("треугольник", "три"),
            ("единорог", "рога"), ("супергерой", "герой"), ("форма", "униформа"),
            ("палец", "пальцы"), ("крыло", "крылья"), ("орёл", "орла"),
            ("мороженое", "мороз"), ("лёд", "льдина"), ("след", "исследование"),
        ):
            with self.subTest(card=card, clue=clue):
                board = self.board | {"all": [*self.board["all"], card]}
                self.assertTrue(related_words(clue, card))
                self.assertTrue(related_words(card, clue))
                self.assertEqual(allowed_words([clue], board), [])
        for word in ("бигбен", "железнаядорога", "лазер", "абырвалг", "мчс"):
            self.assertEqual(allowed_words([word], self.board), [])
        self.assertIn("небо", word_components("небоскрёб"))

    def test_official_pack_only_and_disjoint_colors(self):
        cards = list(CARDS[:25])
        board = {"ours": cards[:9], "opponents": cards[9:17], "neutral": cards[17:24],
                 "assassin": cards[24:], "all": cards}
        self.assertEqual(len(board_key(board, CARD_KEYS, normalize)), 5)
        for replacement in ({"ours": cards[:10]}, {"all": [*cards[:-1], "выдумка"]},
                            {"all": cards[:-1]}, {"assassin": []}):
            with self.subTest(replacement=replacement), self.assertRaises(ValueError):
                board_key(board | replacement, CARD_KEYS, normalize)

    def test_assassin_veto_and_two_request_cap(self):
        plans = [Plan(f"подсказка{i}", ("луна",), 9 - i) for i in range(9)]
        with patch("student.strategy.model_orders",
                   return_value={i: ("яд",) for i in range(4)}) as model:
            self.assertEqual(review(plans, self.board), plans[8])
        self.assertEqual(model.call_count, 2)

    def test_numeric_model_reply_is_parsed_conservatively(self):
        labels = ["луна", "спутник", "яд"]
        plans = [Plan("орбита", ("луна", "спутник"), 2), Plan("лёд", ("луна",), 1)]
        with patch("student.strategy.ask", return_value="1: 1, 2\n2: 2, 2"):
            self.assertEqual(model_orders(plans, labels, 1), {0: ("луна", "спутник")})

    def test_official_pack_endgames(self):
        rng = random.Random(3017)
        for _ in range(100):
            labels = rng.sample(CARDS, 25)
            board = {
                "ours": labels[:1], "opponents": labels[9:13],
                "neutral": labels[17:24], "assassin": labels[24:], "all": labels,
            }
            clue = get_clue(board, use_model=False)
            self.assertEqual(validate_clue(clue, board), clue)
            self.assertTrue(clue.endswith(" 1"))


if __name__ == "__main__":
    unittest.main()
