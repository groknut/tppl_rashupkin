
from .errors import PascalError
from .lexer import Lexer
from .nodes import Assign, BinOp, Block, Empty, Number, Print, Program, UnaryOp, Var
from .tokens import Token, TokenType


class Parser:
    def __init__(self, code: str):
        self.tokens = Lexer(code).tokenize()
        self.i = 0

    def _current(self) -> Token:
        return self.tokens[self.i]

    def _check(self, tt: TokenType, display: str) -> Token:
        token = self._current()
        if token.type is not tt:
            raise PascalError('syntax', token.line, token.col, f"expected '{display}'")
        self.i += 1
        return token

    def parse(self) -> Program:
        block = self.complex_statement()
        self._check(TokenType.DOT, '.')
        if self._current().type is not TokenType.EOF:
            token = self._current()
            raise PascalError('syntax', token.line, token.col, 'expected end of file')
        return Program(block)

    def complex_statement(self) -> Block:
        self._check(TokenType.BEGIN, 'BEGIN')
        stmts = self.statement_list()
        self._check(TokenType.END, 'END')
        return Block(stmts)

    def statement_list(self) -> list:
        stmts = [self.statement()]
        while self._current().type is TokenType.SEMI:
            self.i += 1
            stmts.append(self.statement())
        token = self._current()
        if token.type in (TokenType.ID, TokenType.BEGIN):
            raise PascalError('syntax', token.line, token.col, "expected ';'")
        return stmts

    def statement(self):
        token = self._current()
        if token.type is TokenType.BEGIN:
            return self.complex_statement()
        if token.type is TokenType.PRINT:
            return self.print_statement()
        if token.type is TokenType.ID:
            return self.assignment()
        return Empty()

    def print_statement(self):
        line, col = self._current().line, self._current().col
        self._check(TokenType.PRINT, "PRINT")
        expr = self.expr()
        return Print(expr, line, col)


    def assignment(self) -> Assign:
        name = self._check(TokenType.ID, 'identifier')
        self._check(TokenType.ASSIGN, ':=')
        return Assign(name.value, self.expr(), name.line, name.col)

    def expr(self):
        node = self.term()
        while self._current().type is TokenType.MOD:
            op_token = self._current(); self.i += 1
            right = self.term()
            node = BinOp(op_token.type.name.lower(), node, right, op_token.line, op_token.col)

        while self._current().type is TokenType.OPERATOR and self._current().value in '+-':
            op = self._current(); self.i += 1
            node = BinOp(op.value, node, self.term(), op.line, op.col)
        return node

    def term(self):
        node = self.factor()
        while self._current().type is TokenType.OPERATOR and self._current().value in '*/':
            op = self._current(); self.i += 1
            node = BinOp(op.value, node, self.factor(), op.line, op.col)
        return node

    def factor(self):
        token = self._current()
        if token.type is TokenType.OPERATOR and token.value in '+-':
            self.i += 1
            return UnaryOp(token.value, self.factor(), token.line, token.col)
        if token.type is TokenType.NUMBER:
            self.i += 1
            value = float(token.value) if '.' in token.value else int(token.value)
            return Number(value, token.line, token.col)
        if token.type is TokenType.LPAREN:
            self.i += 1
            inner = self.expr()
            self._check(TokenType.RPAREN, ')')
            return inner
        if token.type is TokenType.ID:
            self.i += 1
            return Var(token.value, token.line, token.col)
        raise PascalError('syntax', token.line, token.col, 'expected expression')
