import subprocess
import sys
import unittest


class GreetingCliE2ETests(unittest.TestCase):
    def test_cli_prints_greeting(self) -> None:
        named = subprocess.run(
            [sys.executable, "-m", "greeting", "  Ada  "],
            capture_output=True,
            text=True,
            check=False,
        )
        self.assertEqual(named.returncode, 0, named.stderr)
        self.assertEqual(named.stdout.strip(), "Hello, Ada!")

        guest = subprocess.run(
            [sys.executable, "-m", "greeting"],
            capture_output=True,
            text=True,
            check=False,
        )
        self.assertEqual(guest.returncode, 0, guest.stderr)
        self.assertEqual(guest.stdout.strip(), "Hello, guest!")
