
from .errors import PascalError
from .tokens import Token, TokenType


def _is_digit(ch: str) -> bool:
    return '0' <= ch <= '9'


def _is_id_start(ch: str) -> bool:
    return ch == '_' or 'a' <= ch <= 'z' or 'A' <= ch <= 'Z'


def _is_id_continue(ch: str) -> bool:
    return _is_id_start(ch) or _is_digit(ch)


class Lexer:
    def __init__(self, text: str):
        self.text = text
        self.i = 0
        self.line = 1
        self.col = 1

    def _peek(self, offset: int = 0) -> str:
        j = self.i + offset
        return self.text[j] if j < len(self.text) else ''

    def _advance(self) -> None:
        ch = self.text[self.i]
        self.i += 1
        if ch == '\n':
            self.line, self.col = self.line + 1, 1
        else:
            self.col += 1

    def tokenize(self) -> list[Token]:
        tokens: list[Token] = []
        while self.i < len(self.text):
            ch = self._peek()
            if ch in ' \t\r\n':
                self._advance()
                continue

            line, col = self.line, self.col

            if _is_id_start(ch):
                start = self.i
                self._advance()
                while _is_id_continue(self._peek()):
                    self._advance()
                word = self.text[start:self.i]
                upper = word.upper()
                if upper == 'BEGIN':
                    tokens.append(Token(TokenType.BEGIN, word, line, col))
                elif upper == 'END':
                    tokens.append(Token(TokenType.END, word, line, col))
                elif upper == 'MOD':
                    tokens.append(Token(TokenType.MOD, word, line, col))
                elif upper == 'PRINT':
                    tokens.append(Token(TokenType.PRINT, word, line, col))
                else:
                    tokens.append(Token(TokenType.ID, word, line, col))

            elif _is_digit(ch):
                start = self.i
                while _is_digit(self._peek()):
                    self._advance()
                # Точка входит в NUMBER только если после неё есть цифра.
                if self._peek() == '.' and _is_digit(self._peek(1)):
                    self._advance()
                    while _is_digit(self._peek()):
                        self._advance()
                tokens.append(Token(TokenType.NUMBER, self.text[start:self.i], line, col))

            elif ch == ':':
                if self._peek(1) != '=':
                    raise PascalError('lexical', line, col, "invalid character ':'")
                self._advance(); self._advance()
                tokens.append(Token(TokenType.ASSIGN, ':=', line, col))

            elif ch in '+-*/':
                self._advance()
                tokens.append(Token(TokenType.OPERATOR, ch, line, col))

            elif ch == ';':
                self._advance()
                tokens.append(Token(TokenType.SEMI, ';', line, col))
            elif ch == '(':
                self._advance()
                tokens.append(Token(TokenType.LPAREN, '(', line, col))
            elif ch == ')':
                self._advance()
                tokens.append(Token(TokenType.RPAREN, ')', line, col))
            elif ch == '.':
                self._advance()
                tokens.append(Token(TokenType.DOT, '.', line, col))
            else:
                raise PascalError('lexical', line, col, f"invalid character {ch!r}")

        tokens.append(Token(TokenType.EOF, '', self.line, self.col))
        return tokens
