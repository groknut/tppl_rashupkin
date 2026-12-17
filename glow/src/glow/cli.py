import sys
import argparse

from .device import DeviceBackend
from .errors import DeviceError, InterpreterError, SemanticErrorList
from .interpreter import DEVICE_LED_COUNT, Interpreter, SimulationBackend


def positive_int(value):
    try:
        n = int(value)
    except ValueError:
        raise argparse.ArgumentTypeError(f"ожидалось целое число, получено: {value!r}")
    if n <= 0:
        raise argparse.ArgumentTypeError(f"число должно быть > 0, получено: {n}")
    return n


def create_parser():
    parser = argparse.ArgumentParser(
        prog="python main.py",
        usage="python main.py <файл> [--device <порт>] [--device-leds <число>]",
        description="Интерпретирует Glow-программу из <файл>.",
        epilog=(
            "Без --device — симуляция: выводит трассировку и общее время.\n"
            f"С --device <порт> — отправка кадров на устройство "
            f"(по умолчанию {DEVICE_LED_COUNT} светодиодов; "
            f"изменить: --device-leds <число>)."
        ),
        add_help=True,
    )
    parser.add_argument("file", help="путь к файлу с Glow-программой")
    parser.add_argument("--device", metavar="ПОРТ", help="серийный порт устройства")
    parser.add_argument(
        "--device-leds",
        metavar="ЧИСЛО",
        type=positive_int,
        default=DEVICE_LED_COUNT,
        help=f"количество светодиодов (по умолчанию {DEVICE_LED_COUNT})",
    )
    return parser


def read_source(path):
    try:
        with open(path, encoding="utf-8") as f:
            return f.read()
    except (OSError, UnicodeDecodeError) as e:
        print(e, file=sys.stderr)
        return None


def run_simulation(text, led_count):
    backend = SimulationBackend(led_count=led_count)
    result = Interpreter(text, backend=backend).eval()
    for line in result.trace:
        print(line)
    print(f"Общее время: {result.total_time_ms} мс")


def run_device(text, port, led_count):
    with DeviceBackend(port, led_count=led_count) as backend:
        result = Interpreter(text, backend=backend).eval()
    print(f"Отправлено кадров: {len(result.frames)} (время: {result.total_time_ms} мс)")


def main():
    parser = create_parser()
    args = parser.parse_args()

    text = read_source(args.file)
    if text is None:
        return 1

    try:
        if args.device is None:
            run_simulation(text, args.device_leds)
        else:
            run_device(text, args.device, args.device_leds)
        return 0
    except InterpreterError as e:
        print(f"{args.file}:{e}", file=sys.stderr)
        return 1
    except SemanticErrorList as e:
        for err in e.errors:
            print(f"{args.file}:{err}", file=sys.stderr)
        return 1
    except DeviceError as e:
        print(f"устройство: {e}", file=sys.stderr)
        return 1
