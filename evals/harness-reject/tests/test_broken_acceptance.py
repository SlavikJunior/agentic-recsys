import unittest


class BrokenAcceptance(unittest.TestCase):
    def test_intentionally_false_criterion(self) -> None:
        self.assertEqual(2 + 2, 5)


if __name__ == "__main__":
    unittest.main()
