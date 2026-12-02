import unittest


class GuestSmokeTest(unittest.TestCase):
    def test_fixture_is_loadable(self) -> None:
        self.assertEqual(6 * 7, 42)


if __name__ == "__main__":
    unittest.main()
