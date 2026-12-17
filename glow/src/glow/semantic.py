from .token import TokenType
from .errors import SemanticError


class NodeVisitor:
    def visit(self, node):
        name = f"visit_{type(node).__name__.lower()}"
        visitor = getattr(self, name, None)
        if visitor is None:
            raise ValueError(f"нет обработчика для {type(node).__name__}")
        return visitor(node)


class SemanticAnalyzer(NodeVisitor):
    MAX_WAIT_MS = 3_600_000
    MAX_REPEATS = 10_000

    def __init__(self, ast):
        self.ast = ast
        self.errors = []
        self.led_count = 0

    def _error(self, token, message):
        self.errors.append(SemanticError(token.line, token.col, message))

    def _check_target(self, node):
        target = node.target
        if target.type_ == TokenType.ALL:
            return
        idx = int(target.value)
        if self.led_count > 0 and not (0 <= idx < self.led_count):
            self._error(
                target,
                f"индекс светодиода {target.value} вне диапазона 0..{self.led_count - 1}",
            )

    def visit_program(self, node):
        token = node.led_count
        count = int(token.value)
        if count <= 0:
            self._error(token, "количество светодиодов должно быть больше нуля")
        self.led_count = count
        self.visit_node_list(node.node_list)

    def visit_node_list(self, node_list):
        for node in node_list:
            self.visit(node)

    def visit_setcolor(self, node):
        self._check_target(node)

    def visit_setbrightness(self, node):
        self._check_target(node)
        token = node.brightness
        brightness = int(token.value)
        if not (0 <= brightness <= 100):
            self._error(token, f"яркость {brightness}% вне диапазона 0..100%")

    def visit_turnon(self, node):
        self._check_target(node)

    def visit_turnoff(self, node):
        self._check_target(node)

    def visit_wait(self, node):
        token = node.value
        duration = int(token.value)
        duration_ms = duration * 1000 if node.unit.value == "s" else duration
        if duration_ms > self.MAX_WAIT_MS:
            self._error(
                token,
                f"длительность ожидания {token.value}{node.unit.value} превышает лимит {self.MAX_WAIT_MS} мс",
            )

    def visit_repeat(self, node):
        token = node.repeats
        repeats = int(token.value)
        if repeats > self.MAX_REPEATS:
            self._error(token, f"количество повторений {repeats} превышает лимит {self.MAX_REPEATS}")
        self.visit_node_list(node.node_list)

    def analyze(self):
        self.errors = []
        self.led_count = 0
        self.visit(self.ast)
        return self.errors
