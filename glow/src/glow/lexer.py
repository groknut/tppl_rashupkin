from .errors import LexicalError
from .token import Token, TokenType


class Lexer:
    KEYWORDS = {
        "leds": TokenType.LEDS, "set": TokenType.SET, "color": TokenType.COLOR,
        "brightness": TokenType.BRIGHTNESS, "on": TokenType.ON, "off": TokenType.OFF,
        "wait": TokenType.WAIT, "repeat": TokenType.REPEAT, "all": TokenType.ALL,
        "ms": TokenType.TIME_UNIT, "s": TokenType.TIME_UNIT,
    }
    SEPARATORS = {"{": TokenType.LBRACE, "}": TokenType.RBRACE, ";": TokenType.SEMI, "%": TokenType.PERCENT}
    HEX = set("0123456789abcdef")

    def __init__(self, text):
        self.text = text
        self.len = len(text)
        self.col = 1
        self.line = 1
        self.pos = 0

    def peek(self, offset=0):
        i = self.pos + offset
        return self.text[i] if i < self.len else ""

    def advance(self):
        c = self.text[self.pos]
        if c == "\n":
            self.line += 1
            self.col = 0
        self.col += 1
        self.pos += 1
        return c

    def read_while(self, pred):
        start = self.pos
        while self.peek() and pred(self.peek()):
            self.advance()
        return self.text[start:self.pos]

    def read_word(self):
        line, col = self.line, self.col
        word = self.read_while(lambda c: c.isalnum() or c == "_")
        if word not in self.KEYWORDS:
            raise LexicalError(line, col, f"неожиданное слово '{word}'")
        return Token(self.KEYWORDS[word], word, line, col)

    def read_number(self):
        line, col = self.line, self.col
        return Token(TokenType.NUMBER, self.read_while(str.isdigit), line, col)

    def read_sep(self):
        line, col = self.line, self.col
        ch = self.advance()
        return Token(self.SEPARATORS[ch], ch, line, col)

    def read_color_literal(self):
        line, col = self.line, self.col
        token = self.advance() + self.read_while(lambda c: c.isalnum() or c == "_")
        if len(token) == 7 and all(c.lower() in self.HEX for c in token[1:]):
            return Token(TokenType.COLOR_LITERAL, token, line, col)
        raise LexicalError(line, col, f"неверный цветовой литерал '{token}'")

    def read_comment(self):
        self.read_while(lambda c: c != "\n")

    def tokens(self):
        while self.peek():
            c = self.peek()
            if c.isspace():
                self.advance()
            elif c.isdigit():
                yield self.read_number()
            elif c.isalpha() or c == "_":
                yield self.read_word()
            elif c == "#":
                yield self.read_color_literal()
            elif c in self.SEPARATORS:
                yield self.read_sep()
            elif c == "/" and self.peek(1) == "/":
                self.read_comment()
            else:
                raise LexicalError(self.line, self.col, f"неожиданный символ '{c}'")
        yield Token(TokenType.EOF, "", self.line, self.col)

    def tokenize(self):
        return list(self.tokens())
