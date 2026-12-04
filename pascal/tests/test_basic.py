import unittest

from pascal.errors import PascalError
from pascal.interpreter import Interpreter
from pascal.lexer import Lexer
from pascal.nodes import BinOp, Number
from pascal.parser import Parser
from pascal.tokens import TokenType


def run(source: str):
    return Interpreter().visit(Parser(source).parse()).scopes[0]


class ProgramTests(unittest.TestCase):
    """Сквозные прогоны: успешные программы и все категории ошибок."""

    def test_ok_programs(self):
        cases = {
            "empty": ("BEGIN END.\n", {}),
            "single": ("BEGIN x := 1 END.\n", {"x": 1}),
            "precedence": ("BEGIN x := 2 + 3 * (2 + 3) END.\n", {"x": 17}),
            "real div": ("BEGIN a := 1 / 4 END.\n", {"a": 0.25}),
            "sub": ("BEGIN x := 5 - 3 END.\n", {"x": 2}),
            "empty stmts": ("BEGIN ; ; x := 5; ; END.\n", {"x": 5}),
            "unary": ("BEGIN a := -7; b := +3 * -2 END.\n", {"a": -7, "b": -6}),
            "scopes": (
                "BEGIN x := 1; BEGIN x := x + 1; y := 10 END; z := x END.\n",
                {"x": 2, "z": 2},
            ),
        }
        for name, (src, expected) in cases.items():
            with self.subTest(name):
                self.assertEqual(run(src), expected)

    def test_errors(self):
        cases = {
            "undefined": ("BEGIN x := y + 1 END.\n", "runtime", "undefined variable"),
            "div0": ("BEGIN x := 1 / 0 END.\n", "runtime", "division by zero"),
            "no dot": ("BEGIN x := 1 END\n", "syntax", "'.'"),
            "extra dot": ("BEGIN END..\n", "syntax", "end of file"),
            "no semi": ("BEGIN x := 1 y := 2 END.\n", "syntax", "';'"),
            "no rparen": ("BEGIN x := (1 + 2 END.\n", "syntax", "')'"),
            "leading dot": ("BEGIN x := .5 END.\n", "syntax", "expected expression"),
            "bad char": ("BEGIN @ END.\n", "lexical", ""),
            "bare colon": ("BEGIN x : 1 END.\n", "lexical", ""),
        }
        for name, (src, category, msg) in cases.items():
            with self.subTest(name):
                with self.assertRaises(PascalError) as ctx:
                    run(src)
                self.assertEqual(ctx.exception.category, category)
                self.assertIn(msg, ctx.exception.message)


class LexerTests(unittest.TestCase):
    """Все ветки токенайзера — двумя прогонами."""

    def test_number_forms(self):
        cases = {
            "float":       ("1.5", [(TokenType.NUMBER, "1.5")]),
            "trailing dot": ("5.",  [(TokenType.NUMBER, "5"), (TokenType.DOT, ".")]),
            "leading dot": (".5",   [(TokenType.DOT, "."), (TokenType.NUMBER, "5")]),
        }
        for name, (src, expected) in cases.items():
            with self.subTest(name):
                actual = [
                    (t.type, t.value)
                    for t in Lexer(src).tokenize()
                    if t.type is not TokenType.EOF
                ]
                self.assertEqual(actual, expected)

    def test_all_token_kinds(self):
        src = "BEGIN end _x A1 := + - * / ; ( ) ."
        expected = [
            TokenType.BEGIN, TokenType.END, TokenType.ID, TokenType.ID,
            TokenType.ASSIGN, TokenType.OPERATOR, TokenType.OPERATOR,
            TokenType.OPERATOR, TokenType.OPERATOR, TokenType.SEMI,
            TokenType.LPAREN, TokenType.RPAREN, TokenType.DOT, TokenType.EOF,
        ]
        self.assertEqual([t.type for t in Lexer(src).tokenize()], expected)


class InterpreterDefensiveTests(unittest.TestCase):
    """Защитные ветки, недостижимые из нормального парсинга."""

    def test_defensive_branches(self):
        with self.subTest("unknown node"):
            with self.assertRaises(ValueError):
                Interpreter().visit(object())

        with self.subTest("unknown operator"):
            node = BinOp("^", Number(1, 1, 1), Number(2, 1, 1), 1, 1)
            with self.assertRaises(AssertionError):
                Interpreter().visit(node)




if __name__ == "__main__":  # pragma: no cover
    unittest.main()
