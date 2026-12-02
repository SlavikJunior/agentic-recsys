import unittest

from greeting import greet
from name_rules import normalize_name


class GreetingTests(unittest.TestCase):
    def test_normalizes_name(self) -> None:
        self.assertEqual(normalize_name("  Ada  "), "Ada")
        self.assertEqual(normalize_name("  "), "guest")

    def test_greeting_uses_normalized_name(self) -> None:
        self.assertEqual(greet("  Ada  "), "Hello, Ada!")
        self.assertEqual(greet("  "), "Hello, guest!")
