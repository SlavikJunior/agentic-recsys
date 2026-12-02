# Greeting task

Implement two independent components using only the Python standard library.

- `name_rules.normalize_name(name: str) -> str` strips surrounding whitespace
  and returns `guest` for empty or whitespace-only names.
- `greeting.greet(name: str) -> str` calls `normalize_name` and returns
  `Hello, {normalized_name}!`.
- The user-facing command `python -m greeting "  Ada  "` prints `Hello, Ada!`.
  With no argument it prints `Hello, guest!`.

The supplied `tests/` directory is immutable acceptance input. Unit,
integration and CLI E2E suites must all pass.
