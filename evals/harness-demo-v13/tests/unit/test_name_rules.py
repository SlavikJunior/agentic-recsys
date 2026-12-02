import unittest

from name_rules import normalize_name


class NameRulesUnitTests(unittest.TestCase):
    def test_trims_and_falls_back(self) -> None:
        self.assertEqual(normalize_name("  Ada  "), "Ada")
        self.assertEqual(normalize_name("  "), "guest")
