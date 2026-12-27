"""Small independent checks for the scoring contract."""
import unittest

from scoring import pipe_slots, score, spatial_text

ROWS = [("K01", "兰州", ["112233", "123456", "998877"]),
        ("K02", "Lima", ["234567", "432165", "908070"])]


class TestScoring(unittest.TestCase):
    def test_order_of_rows_does_not_matter(self):
        result = score("K02 Lima 234567 432165 908070\nK01 兰 州 112233 123456 998877", ROWS)
        self.assertEqual((result["right"], result["names_present"]), (6, 2))

    def test_same_numbers_wrong_columns(self):
        result = score("K01 998877 123456 112233\nK02 234567 432165 908070", ROWS)
        self.assertEqual((result["numbers_present"], result["other_column"]), (6, 2))

    def test_cross_row_swap(self):
        result = score("K01 234567 123456 998877\nK02 112233 432165 908070", ROWS)
        self.assertEqual((result["right"], result["other_row"]), (4, 2))

    def test_missing_value(self):
        result = score("K01 112233 998877\nK02 234567 432165 908070", ROWS)
        self.assertEqual((result["right"], result["unassigned"]), (3, 3))

    def test_duplicates_and_corrupted_token(self):
        result = score("K01 K01 112233 123456 998877 K02 234567 432165 908071", ROWS)
        self.assertEqual((result["unassigned"], result["unknown"]), (3, 1))
        self.assertEqual(result["numbers_present"], 5)

    def test_coordinate_rule(self):
        def word(text, x, y):
            return dict(text=text, x0=x, top=y, bottom=y + 9)

        words = [word("K01", 10, 20), word("K02", 300, 20), word("234567", 360, 20),
                 word("432165", 400, 15), word("908070", 440, 20),
                 word("123456", 90, 16), word("112233", 50, 20), word("998877", 130, 20)]
        self.assertEqual(score(spatial_text(words), ROWS)["right"], 6)

    def test_pipe_reader_leaves_fragmented_row_unassigned(self):
        source = "| K01 兰州 | 112233 | | 998877 |\n123456\n| K02 Lima | 234567 | 432165 | 908070 |"
        self.assertEqual(pipe_slots(source, ROWS), {"right": 3, "wrong": 0, "unassigned": 3})


if __name__ == "__main__":
    unittest.main()
