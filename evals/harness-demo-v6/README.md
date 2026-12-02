# Independent greeting components

Implement `name_rules.normalize_name(name: str) -> str`: trim surrounding
whitespace and return `guest` when the result is empty. Implement
`greeting.greet(name: str) -> str` by calling `normalize_name` and returning
`Hello, {normalized_name}!`.

Keep the modules dependency-free. The supplied tests are immutable acceptance
inputs. Two implementers own one source file each and may run concurrently.
