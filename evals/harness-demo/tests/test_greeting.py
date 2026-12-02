import unittest

from greeting import greet


class GreetingTests(unittest.TestCase):
    def test_trims_name(self) -> None:
        self.assertEqual(greet("  Ada  "), "Hello, Ada!")

    def test_uses_guest_for_empty_name(self) -> None:
        self.assertEqual(greet("  "), "Hello, guest!")


if __name__ == "__main__":
    unittest.main()
