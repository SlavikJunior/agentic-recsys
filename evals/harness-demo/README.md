# Greeting task fixture

The public function is `greeting.greet(name: str) -> str`.

Acceptance behavior:

- trim whitespace around a non-empty name and return `Hello, {name}!`;
- for an empty or whitespace-only name, return `Hello, guest!`.

Keep the function dependency-free and deterministic.
