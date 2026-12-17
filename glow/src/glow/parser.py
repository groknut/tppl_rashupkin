from .token import TokenType
from .lexer import Lexer
from .nodes import Program, SetColor, SetBrightness, TurnOn, TurnOff, Wait, Repeat
from .errors import ParserError


class Parser:
    def __init__(self, text):
        self._text = text
        self._tokens = []
        self._pos = 0
        self._current_token = None

    def _tokenize(self):
        return Lexer(self._text).tokenize()

    def _advance(self):
        if self._pos < len(self._tokens) - 1:
            self._pos += 1
            self._current_token = self._tokens[self._pos]

    def check_token(self, type_):
        token = self._current_token
        if token.type_ != type_:
            raise ParserError(
                token.line, token.col,
                f"ожидалось {type_.name}, получено {token.type_.name}",
            )
        self._advance()
        return token

    def target(self):
        t = self._current_token
        if t.type_ in (TokenType.ALL, TokenType.NUMBER):
            return self.check_token(t.type_)
        raise ParserError(
            t.line, t.col,
            f"ожидалось ALL или NUMBER, получено {t.type_.name}",
        )

    def set_statement(self):
        self.check_token(TokenType.SET)
        target = self.target()
        t = self._current_token
        if t.type_ == TokenType.COLOR:
            self.check_token(TokenType.COLOR)
            color_literal = self.check_token(TokenType.COLOR_LITERAL)
            self.check_token(TokenType.SEMI)
            return SetColor(target, color_literal)
        if t.type_ == TokenType.BRIGHTNESS:
            self.check_token(TokenType.BRIGHTNESS)
            brightness = self.check_token(TokenType.NUMBER)
            self.check_token(TokenType.PERCENT)
            self.check_token(TokenType.SEMI)
            return SetBrightness(target, brightness)
        raise ParserError(
            t.line, t.col,
            f"неверная команда '{t.value}' после 'set'",
        )

    def turn_on(self):
        self.check_token(TokenType.ON)
        target = self.target()
        self.check_token(TokenType.SEMI)
        return TurnOn(target)

    def turn_off(self):
        self.check_token(TokenType.OFF)
        target = self.target()
        self.check_token(TokenType.SEMI)
        return TurnOff(target)

    def wait(self):
        self.check_token(TokenType.WAIT)
        value = self.check_token(TokenType.NUMBER)
        unit = self.check_token(TokenType.TIME_UNIT)
        self.check_token(TokenType.SEMI)
        return Wait(value, unit)

    def statement_list(self, stop_tokens):
        statements = []
        while self._current_token.type_ not in stop_tokens:
            statements.append(self.statement())
        return statements

    def repeat(self):
        self.check_token(TokenType.REPEAT)
        repeats = self.check_token(TokenType.NUMBER)
        self.check_token(TokenType.LBRACE)
        node_list = self.statement_list((TokenType.EOF, TokenType.RBRACE))
        self.check_token(TokenType.RBRACE)
        return Repeat(repeats, node_list)

    def statement(self):
        t = self._current_token
        if t.type_ == TokenType.SET:
            return self.set_statement()
        if t.type_ == TokenType.ON:
            return self.turn_on()
        if t.type_ == TokenType.OFF:
            return self.turn_off()
        if t.type_ == TokenType.WAIT:
            return self.wait()
        if t.type_ == TokenType.REPEAT:
            return self.repeat()
        raise ParserError(t.line, t.col, f"неожиданный токен '{t.value}'")

    def program(self):
        self.check_token(TokenType.LEDS)
        led_count = self.check_token(TokenType.NUMBER)
        self.check_token(TokenType.SEMI)
        node_list = self.statement_list((TokenType.EOF,))
        self.check_token(TokenType.EOF)
        return Program(led_count, node_list)

    def parse(self):
        self._tokens = self._tokenize()
        self._pos = 0
        self._current_token = self._tokens[0]
        return self.program()
