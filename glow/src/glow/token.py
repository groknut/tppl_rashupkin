from dataclasses import dataclass
from enum import Enum, auto

class TokenType(Enum):
    LEDS = auto()
    NUMBER = auto()
    SET = auto()
    COLOR = auto()
    COLOR_LITERAL = auto()
    BRIGHTNESS = auto()
    ON = auto()
    OFF = auto()
    WAIT = auto()
    REPEAT = auto()
    ALL = auto()
    TIME_UNIT = auto()
    LBRACE = auto()
    RBRACE = auto()
    SEMI = auto()
    PERCENT = auto()
    EOF = auto()


@dataclass(frozen=True)
class Token:
    type_: TokenType
    value: str
    line: int
    col: int
