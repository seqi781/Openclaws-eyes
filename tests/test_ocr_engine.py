import unittest

from src.ocr_engine.engine import OCREngine


class OCREngineSanitizationTests(unittest.TestCase):
    def setUp(self) -> None:
        self.engine = OCREngine()

    def test_redacts_card_numbers(self) -> None:
        self.assertEqual(
            self.engine._sanitize_text("Card 4111 1111 1111 1111"),
            "Card [CARD_NUMBER]",
        )

    def test_redacts_id_numbers(self) -> None:
        self.assertEqual(
            self.engine._sanitize_text("ID 11010519491231002X"),
            "ID [ID_NUMBER]",
        )

    def test_skips_masked_password_like_text(self) -> None:
        self.assertIsNone(self.engine._sanitize_text("●●●●●●"))

    def test_normalizes_whitespace(self) -> None:
        self.assertEqual(self.engine._sanitize_text(" hello   world "), "hello world")


if __name__ == "__main__":
    unittest.main()
