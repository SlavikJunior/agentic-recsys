import unittest

from greeting import greet


class GreetingIntegrationTests(unittest.TestCase):
    def test_uses_normalization_for_message(self) -> None:
        self.assertEqual(greet("  Ada  "), "Hello, Ada!")
        self.assertEqual(greet("  "), "Hello, guest!")
