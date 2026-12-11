
from ast import stmt

from .errors import PascalError
from .nodes import Assign, BinOp, Block, Empty, Number, Program, UnaryOp, Var
from .scope import Scope


class NodeVisitor:
    def visit(self, node):
        method = getattr(self, f'visit_{type(node).__name__.lower()}', None)
        if method is None:
            raise ValueError(f'No visitor for {type(node).__name__}')
        return method(node)


class Interpreter(NodeVisitor):
    def __init__(self):
        self.scope: Scope | None = None

    # --- statements ---

    def visit_program(self, node: Program) -> Scope:
        self.scope = Scope()
        for stmt in node.block.statements:
            self.visit(stmt)
        return self.scope

    def visit_block(self, node: Block) -> None:
        self.scope.push()
        try:
            for stmt in node.statements:
                self.visit(stmt)
        finally:
            self.scope.pop()

    def visit_print(self, node: Block):
        self.scope = Scope()
        for stmt in node.block.statements:
            self.visit(stmt)
        print(self.scope)

    def visit_assign(self, node: Assign) -> None:
        self.scope.assign(node.name, self.visit(node.expr))

    def visit_empty(self, node: Empty) -> None:
        pass

    # --- expressions ---

    def visit_number(self, node: Number):
        return node.value

    def visit_var(self, node: Var):
        return self.scope.lookup(node.name, node.line, node.col)

    def visit_unaryop(self, node: UnaryOp):
        value = self.visit(node.operand)
        return value if node.op == '+' else -value

    def visit_binop(self, node: BinOp):
        left = self.visit(node.left)
        right = self.visit(node.right)
        if node.op == '+':
            return left + right
        if node.op == '-':
            return left - right
        if node.op == 'mod':
            if right == 0:
                raise PascalError(
                'runtime', node.right.line, node.right.col, 'division by zero'
            )
            return left % right
        if node.op == '*':
            return left * right
        if node.op == '/':
            if right == 0:
                raise PascalError(
                    'runtime', node.right.line, node.right.col, 'division by zero'
                )
            return left / right
        raise AssertionError(f'unknown operator {node.op}')
