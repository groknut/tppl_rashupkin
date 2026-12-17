from dataclasses import dataclass
from .token import Token

class Node:
    pass


@dataclass(frozen=True)
class Program(Node):
    led_count: Token
    node_list: list[Node]
    
    
@dataclass(frozen=True)
class SetColor(Node):
    target: Token
    color: Token


@dataclass(frozen=True)
class SetBrightness(Node):
    target: Token
    brightness: Token


@dataclass(frozen=True)
class TurnOn(Node):
    target: Token


@dataclass(frozen=True)
class TurnOff(Node):
    target: Token


@dataclass(frozen=True)
class Wait(Node):
    value: Token
    unit: Token


@dataclass(frozen=True)
class Repeat(Node):
    repeats: Token
    node_list: list[Node]