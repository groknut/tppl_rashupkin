from dataclasses import dataclass

from .token import TokenType
from .led import Led
from .parser import Parser
from .errors import SemanticErrorList
from .semantic import NodeVisitor, SemanticAnalyzer


DEVICE_LED_COUNT = 8


def build_frame(leds, device_led_count=DEVICE_LED_COUNT):
    parts = [leds[i].effective_hex() if i < len(leds) else "000000" for i in range(device_led_count)]
    return "F" + "".join(parts)


@dataclass
class ExecutionResult:
    trace: list
    frames: list
    total_time_ms: int
    leds: list


class ExecutionBackend:
    def on_state(self, time_ms, leds, targets):
        pass

    def on_wait(self, duration_ms):
        pass


class SimulationBackend(ExecutionBackend):
    def __init__(self, led_count=DEVICE_LED_COUNT):
        self.led_count = led_count
        self.trace = []
        self.frames = []

    def on_state(self, time_ms, leds, targets):
        for idx in targets:
            led = leds[idx]
            state = "вкл" if led.is_on else "выкл"
            self.trace.append(
                f"{time_ms} мс: LED {idx} {state}, цвет {led.color}, яркость {led.brightness}%"
            )
        self.frames.append(build_frame(leds, self.led_count))


class Interpreter(NodeVisitor):
    def __init__(self, text, backend=None):
        self.parser = Parser(text)
        self.backend = backend if backend is not None else SimulationBackend()
        self.leds = []
        self.time_ms = 0

    def _resolve_targets(self, target):
        if target.type_ == TokenType.ALL:
            return list(range(len(self.leds)))
        return [int(target.value)]

    def _emit_state(self, targets):
        self.backend.on_state(self.time_ms, self.leds, targets)

    def _apply(self, node, attr, value):
        targets = self._resolve_targets(node.target)
        for t in targets:
            setattr(self.leds[t], attr, value)
        self._emit_state(targets)

    def visit_program(self, node):
        led_count = int(node.led_count.value)
        self.leds = [Led() for _ in range(led_count)]
        self.time_ms = 0
        self._emit_state(list(range(led_count)))
        self.visit_node_list(node.node_list)

    def visit_node_list(self, node_list):
        for node in node_list:
            self.visit(node)

    def visit_setcolor(self, node):
        self._apply(node, "color", node.color.value.upper())

    def visit_setbrightness(self, node):
        self._apply(node, "brightness", int(node.brightness.value))

    def visit_turnon(self, node):
        self._apply(node, "is_on", True)

    def visit_turnoff(self, node):
        self._apply(node, "is_on", False)

    def visit_wait(self, node):
        duration = int(node.value.value)
        duration_ms = duration * 1000 if node.unit.value == "s" else duration
        self.backend.on_wait(duration_ms)
        self.time_ms += duration_ms

    def visit_repeat(self, node):
        for _ in range(int(node.repeats.value)):
            self.visit_node_list(node.node_list)

    def eval(self):
        ast = self.parser.parse()
        errors = SemanticAnalyzer(ast).analyze()
        if errors:
            raise SemanticErrorList(errors)
        if isinstance(self.backend, SimulationBackend):
            self.backend.trace = []
            self.backend.frames = []
        self.visit(ast)
        return ExecutionResult(
            trace=getattr(self.backend, "trace", []),
            frames=getattr(self.backend, "frames", []),
            total_time_ms=self.time_ms,
            leds=self.leds,
        )
