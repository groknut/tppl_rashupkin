
from .errors import PascalError


class Scope:
    def __init__(self):
        self.scopes: list[dict[str, int | float]] = [{}]

    def push(self) -> None:
        self.scopes.append({})

    def pop(self) -> None:
        self.scopes.pop()

    def lookup(self, name: str, line: int, col: int):
        for scope in reversed(self.scopes):
            if name in scope:
                return scope[name]
        raise PascalError('runtime', line, col, f"undefined variable '{name}'")

    def assign(self, name: str, value) -> None:
        for scope in reversed(self.scopes):
            if name in scope:
                scope[name] = value
                return
        self.scopes[-1][name] = value
