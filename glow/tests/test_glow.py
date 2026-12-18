import pytest
from unittest.mock import patch, Mock

from glow.led import Led
from glow.token import TokenType
from glow.lexer import Lexer
from glow.parser import Parser
from glow.errors import LexicalError, ParserError, SemanticErrorList, SemanticError, InterpreterError, DeviceError
from glow.semantic import SemanticAnalyzer
from glow.interpreter import Interpreter, SimulationBackend, build_frame, DEVICE_LED_COUNT
from glow.cli import main, read_source, create_parser, positive_int
from glow.device import DeviceBackend


# ---------- Led ----------

class TestLed:
    @pytest.mark.parametrize(
        "is_on,color,brightness,expected",
        [
            (False, "#FF0000", 100, "000000"),
            (True, "#FF8040", 100, "FF8040"),
            (True, "#FF8040", 50, "804020"),
            (True, "#FFFFFF", 0, "000000"),
        ],
    )
    def test_effective_hex(self, is_on, color, brightness, expected):
        led = Led(is_on=is_on, color=color, brightness=brightness)
        assert led.effective_hex() == expected


# ---------- Lexer ----------

class TestLexer:
    @pytest.mark.parametrize(
        "text,expected_types",
        [
            ("leds set color brightness on off wait repeat all ms s", [
                TokenType.LEDS, TokenType.SET, TokenType.COLOR, TokenType.BRIGHTNESS,
                TokenType.ON, TokenType.OFF, TokenType.WAIT, TokenType.REPEAT,
                TokenType.ALL, TokenType.TIME_UNIT, TokenType.TIME_UNIT,
            ]),
            ("{ } ; %", [TokenType.LBRACE, TokenType.RBRACE, TokenType.SEMI, TokenType.PERCENT]),
            ("leds // comment\n42 ;", [TokenType.LEDS, TokenType.NUMBER, TokenType.SEMI]),
        ],
    )
    def test_tokenize(self, text, expected_types):
        tokens = Lexer(text).tokenize()
        types = [t.type_ for t in tokens[:-1]]
        assert types == expected_types

    @pytest.mark.parametrize(
        "text,expected_type,expected_value",
        [
            ("42", TokenType.NUMBER, "42"),
            ("#FF00AA", TokenType.COLOR_LITERAL, "#FF00AA"),
        ],
    )
    def test_number_and_color(self, text, expected_type, expected_value):
        tokens = Lexer(text).tokenize()
        assert tokens[0].type_ == expected_type
        assert tokens[0].value == expected_value

    @pytest.mark.parametrize("text", ["foo", "#GG0000", "@"])
    def test_errors(self, text):
        with pytest.raises(LexicalError):
            Lexer(text).tokenize()


# ---------- Parser ----------

class TestParser:
    @pytest.mark.parametrize(
        "text,check_fn",
        [
            ("leds 4;", lambda ast: ast.led_count.value == "4" and ast.node_list == []),
            ("leds 2; set 0 color #FF0000;", lambda ast: (
                len(ast.node_list) == 1 and
                ast.node_list[0].target.value == "0" and
                ast.node_list[0].color.value == "#FF0000"
            )),
            ("leds 2; set all brightness 50%;", lambda ast: (
                ast.node_list[0].target.type_ == TokenType.ALL and
                ast.node_list[0].brightness.value == "50"
            )),
            ("leds 2; on 0; off all;", lambda ast: len(ast.node_list) == 2),
            ("leds 1; wait 500 ms; wait 2 s;", lambda ast: (
                len(ast.node_list) == 2 and
                ast.node_list[0].unit.value == "ms" and
                ast.node_list[1].unit.value == "s"
            )),
            ("leds 1; repeat 3 { on 0; }", lambda ast: (
                ast.node_list[0].repeats.value == "3" and
                len(ast.node_list[0].node_list) == 1
            )),
        ],
    )
    def test_valid_programs(self, text, check_fn):
        ast = Parser(text).parse()
        assert check_fn(ast)

    @pytest.mark.parametrize("text", ["leds 2 on 0;", "leds 2; color #FF0000;"])
    def test_errors(self, text):
        with pytest.raises(ParserError):
            Parser(text).parse()


# ---------- Semantic ----------

class TestSemantic:
    @pytest.mark.parametrize(
        "text,expected_errors",
        [
            ("leds 4; set 0 color #FF0000;", []),
            ("leds 0;", ["больше нуля"]),
            ("leds 2; set 5 color #FF0000;", ["вне диапазона"]),
            ("leds 2; set 0 brightness 150%;", ["яркость"]),
            ("leds 1; wait 4000 s;", ["превышает лимит"]),
            ("leds 1; repeat 20000 { on 0; }", ["превышает лимит"]),
        ],
    )
    def test_errors(self, text, expected_errors):
        ast = Parser(text).parse()
        errors = SemanticAnalyzer(ast).analyze()
        assert len(errors) == len(expected_errors)
        for err, expected_msg in zip(errors, expected_errors):
            assert expected_msg in str(err)

    def test_multiple_errors(self):
        ast = Parser("leds 1; set 5 color #FF0000; set 0 brightness 200%;").parse()
        errors = SemanticAnalyzer(ast).analyze()
        assert len(errors) == 2


# ---------- Interpreter ----------

class TestInterpreter:
    @pytest.mark.parametrize(
        "text,check_fn",
        [
            ("leds 2;", lambda r: len(r.leds) == 2 and all(not led.is_on for led in r.leds)),
            ("leds 2; set 0 color #FF0000; on 0;", lambda r: (
                r.leds[0].is_on and
                r.leds[0].color == "#FF0000" and
                r.leds[1].color == "#000000"
            )),
            ("leds 3; set all brightness 50%;", lambda r: all(led.brightness == 50 for led in r.leds)),
            ("leds 1; wait 100 ms; wait 2 s;", lambda r: r.total_time_ms == 2100),
            ("leds 1; repeat 3 { on 0; off 0; }", lambda r: (
                not r.leds[0].is_on and
                len(r.frames) == 7
            )),
        ],
    )
    def test_execution(self, text, check_fn):
        backend = SimulationBackend(led_count=DEVICE_LED_COUNT)
        result = Interpreter(text, backend=backend).eval()
        assert check_fn(result)

    def test_semantic_error(self):
        with pytest.raises(SemanticErrorList):
            backend = SimulationBackend(led_count=DEVICE_LED_COUNT)
            Interpreter("leds 0;", backend=backend).eval()


# ---------- build_frame ----------

class TestBuildFrame:
    @pytest.mark.parametrize(
        "leds,device_count,expected",
        [
            ([Led(is_on=True, color="#FF0000", brightness=100)], 2, "FFF0000000000"),
            ([Led(is_on=False, color="#FFFFFF", brightness=100)], 1, "F000000"),
            ([Led(is_on=True, color="#00FF00", brightness=100)], 3, "F00FF00000000000000"),
        ],
    )
    def test_build_frame(self, leds, device_count, expected):
        frame = build_frame(leds, device_count)
        assert frame.startswith("F")
        assert frame == expected


# ---------- CLI ----------

class TestCLI:
    @pytest.mark.parametrize("value,expected", [("1", 1), ("10", 10), ("100", 100)])
    def test_positive_int_valid(self, value, expected):
        assert positive_int(value) == expected

    @pytest.mark.parametrize("value", ["0", "-1", "-100", "abc", "3.14"])
    def test_positive_int_invalid(self, value):
        import argparse
        with pytest.raises(argparse.ArgumentTypeError):
            positive_int(value)

    def test_create_parser(self):
        parser = create_parser()
        args = parser.parse_args(["test.glow"])
        assert args.file == "test.glow"
        assert args.device is None
        assert args.device_leds == DEVICE_LED_COUNT

    def test_read_source_success(self, tmp_path):
        file = tmp_path / "test.glow"
        file.write_text("leds 2;")
        assert read_source(str(file)) == "leds 2;"

    def test_read_source_not_found(self, capsys):
        assert read_source("nonexistent.glow") is None
        assert capsys.readouterr().err

    def test_main_success_simulation(self, tmp_path, monkeypatch):
        file = tmp_path / "test.glow"
        file.write_text("leds 2;")
        monkeypatch.setattr("sys.argv", ["prog", str(file)])

        with patch("glow.cli.Interpreter") as mock_interp, \
             patch("glow.cli.SimulationBackend"):
            mock_interp.return_value.eval.return_value = Mock(trace=[], frames=[], total_time_ms=0)
            assert main() == 0

    def test_main_success_device(self, tmp_path, monkeypatch):
        file = tmp_path / "test.glow"
        file.write_text("leds 2;")
        monkeypatch.setattr("sys.argv", ["prog", str(file), "--device", "/dev/ttyUSB0"])

        with patch("glow.cli.Interpreter") as mock_interp, \
             patch("glow.cli.DeviceBackend") as mock_dev:
            mock_interp.return_value.eval.return_value = Mock(trace=[], frames=[], total_time_ms=0)
            mock_dev.return_value.__enter__ = Mock(return_value=mock_dev.return_value)
            mock_dev.return_value.__exit__ = Mock(return_value=False)
            assert main() == 0

    def test_main_file_not_found(self, monkeypatch):
        monkeypatch.setattr("sys.argv", ["prog", "missing.glow"])
        assert main() == 1

    def test_main_interpreter_error(self, tmp_path, monkeypatch):
        file = tmp_path / "test.glow"
        file.write_text("leds 2;")
        monkeypatch.setattr("sys.argv", ["prog", str(file)])

        with patch("glow.cli.Interpreter") as mock_interp:
            mock_interp.return_value.eval.side_effect = InterpreterError(1, 1, "test error")
            assert main() == 1

    def test_main_semantic_error(self, tmp_path, monkeypatch):
        file = tmp_path / "test.glow"
        file.write_text("leds 2;")
        monkeypatch.setattr("sys.argv", ["prog", str(file)])

        with patch("glow.cli.Interpreter") as mock_interp:
            mock_interp.return_value.eval.side_effect = SemanticErrorList([SemanticError(1, 1, "test error")])
            assert main() == 1

    def test_main_device_error(self, tmp_path, monkeypatch):
        file = tmp_path / "test.glow"
        file.write_text("leds 2;")
        monkeypatch.setattr("sys.argv", ["prog", str(file), "--device", "/dev/ttyUSB0"])

        with patch("glow.cli.Interpreter") as mock_interp, \
             patch("glow.cli.DeviceBackend") as mock_dev:
            mock_dev.return_value.__enter__.side_effect = DeviceError("device error")
            mock_dev.return_value.__exit__ = Mock(return_value=False)
            assert main() == 1


# ---------- Device ----------

class TestDevice:
    def test_init_valid(self):
        backend = DeviceBackend("/dev/ttyUSB0", led_count=16)
        assert backend.port == "/dev/ttyUSB0"
        assert backend.led_count == 16

    @pytest.mark.parametrize("n", [0, -1, -100])
    def test_init_invalid_led_count(self, n):
        with pytest.raises(DeviceError):
            DeviceBackend("/dev/ttyUSB0", led_count=n)

    @patch("glow.device.termios.tcsetattr")
    @patch("glow.device.termios.tcgetattr")
    @patch("glow.device.os.read")
    @patch("glow.device.os.open")
    @patch("glow.device.select.select")
    def test_open_success(self, mock_select, mock_open, mock_read, mock_getattr, mock_setattr):
        mock_open.return_value = 42
        mock_select.return_value = ([42], [], [])
        mock_read.side_effect = [b"\n"]
        mock_getattr.return_value = [0, 0, 0, 0, 0, 0, [0] * 8]

        backend = DeviceBackend("/dev/ttyUSB0")
        backend.open()
        assert backend._fd == 42
        mock_setattr.assert_called_once()

    @patch("glow.device.os.open")
    def test_open_failure(self, mock_open):
        mock_open.side_effect = OSError("Permission denied")
        with pytest.raises(DeviceError, match="не удалось открыть"):
            DeviceBackend("/dev/ttyUSB0").open()

    @patch("glow.device.os.close")
    def test_close(self, mock_close):
        backend = DeviceBackend("/dev/ttyUSB0")
        backend._fd = 42
        backend.close()
        assert backend._fd is None
        mock_close.assert_called_once_with(42)

    def test_close_not_open(self):
        backend = DeviceBackend("/dev/ttyUSB0")
        backend.close()
        assert backend._fd is None

    @patch("glow.device.os.read")
    @patch("glow.device.select.select")
    def test_read_line_success(self, mock_select, mock_read):
        backend = DeviceBackend("/dev/ttyUSB0")
        backend._fd = 42
        mock_select.return_value = ([42], [], [])
        mock_read.side_effect = [b"O", b"K", b"\n"]
        assert backend._read_line(1.0) == "OK"

    @patch("glow.device.select.select")
    def test_read_line_timeout(self, mock_select):
        backend = DeviceBackend("/dev/ttyUSB0")
        backend._fd = 42
        mock_select.return_value = ([], [], [])
        assert backend._read_line(0.01) is None

    @patch("glow.device.os.read")
    @patch("glow.device.select.select")
    def test_read_line_error(self, mock_select, mock_read):
        backend = DeviceBackend("/dev/ttyUSB0")
        backend._fd = 42
        mock_select.return_value = ([42], [], [])
        mock_read.side_effect = OSError("Read error")
        with pytest.raises(DeviceError, match="ошибка чтения"):
            backend._read_line(1.0)

    def test_read_line_not_open(self):
        with pytest.raises(DeviceError, match="не открыто"):
            DeviceBackend("/dev/ttyUSB0")._read_line(1.0)

    @patch("glow.device.os.write")
    @patch("glow.device.os.read")
    @patch("glow.device.select.select")
    def test_send_frame_success(self, mock_select, mock_read, mock_write):
        backend = DeviceBackend("/dev/ttyUSB0")
        backend._fd = 42
        mock_write.return_value = 10
        mock_select.return_value = ([42], [], [])
        mock_read.side_effect = [b"O", b"K", b"\n"]
        backend._send_frame("FFF0000000000")
        mock_write.assert_called()

    @patch("glow.device.os.write")
    @patch("glow.device.os.read")
    @patch("glow.device.select.select")
    def test_send_frame_err_response(self, mock_select, mock_read, mock_write):
        backend = DeviceBackend("/dev/ttyUSB0")
        backend._fd = 42
        mock_write.return_value = 10
        mock_select.return_value = ([42], [], [])
        mock_read.side_effect = [b"E", b"R", b"R", b"\n"]
        with pytest.raises(DeviceError, match="отклонило"):
            backend._send_frame("FFF0000000000")

    @patch("glow.device.os.write")
    @patch("glow.device.os.read")
    @patch("glow.device.select.select")
    def test_send_frame_unexpected_response(self, mock_select, mock_read, mock_write):
        backend = DeviceBackend("/dev/ttyUSB0")
        backend._fd = 42
        mock_write.return_value = 10
        mock_select.return_value = ([42], [], [])
        mock_read.side_effect = [b"X", b"Y", b"Z", b"\n"]
        with pytest.raises(DeviceError, match="неожиданный ответ"):
            backend._send_frame("FFF0000000000")

    @patch("glow.device.os.write")
    @patch("glow.device.select.select")
    def test_send_frame_timeout(self, mock_select, mock_write):
        backend = DeviceBackend("/dev/ttyUSB0")
        backend._fd = 42
        mock_write.return_value = 10
        mock_select.return_value = ([], [], [])
        with pytest.raises(DeviceError, match="таймаут"):
            backend._send_frame("FFF0000000000")

    @patch("glow.device.os.write")
    def test_send_frame_write_error(self, mock_write):
        backend = DeviceBackend("/dev/ttyUSB0")
        backend._fd = 42
        mock_write.side_effect = OSError("Write error")
        with pytest.raises(DeviceError, match="ошибка записи"):
            backend._send_frame("FFF0000000000")

    def test_send_frame_not_open(self):
        with pytest.raises(DeviceError, match="не открыто"):
            DeviceBackend("/dev/ttyUSB0")._send_frame("FFF0000000000")

    @patch("glow.device.os.write")
    @patch("glow.device.os.read")
    @patch("glow.device.select.select")
    def test_on_state_success(self, mock_select, mock_read, mock_write):
        backend = DeviceBackend("/dev/ttyUSB0", led_count=2)
        backend._fd = 42
        mock_write.return_value = 20
        mock_select.return_value = ([42], [], [])
        mock_read.side_effect = [b"O", b"K", b"\n"]
        leds = [Led(is_on=True, color="#FF0000", brightness=100)]
        backend.on_state(0, leds, [0])
        assert len(backend.frames) == 1
        assert backend.frames[0].startswith("F")

    def test_on_state_too_many_leds(self):
        backend = DeviceBackend("/dev/ttyUSB0", led_count=2)
        with pytest.raises(DeviceError, match="не более"):
            backend.on_state(0, [Led() for _ in range(3)], [0, 1, 2])

    @patch("glow.device.time.sleep")
    def test_on_wait(self, mock_sleep):
        backend = DeviceBackend("/dev/ttyUSB0")
        backend.on_wait(100)
        mock_sleep.assert_called_once_with(0.1)

    def test_on_wait_zero(self):
        backend = DeviceBackend("/dev/ttyUSB0")
        backend.on_wait(0)

    @patch("glow.device.termios.tcsetattr")
    @patch("glow.device.termios.tcgetattr")
    @patch("glow.device.os.read")
    @patch("glow.device.os.open")
    @patch("glow.device.select.select")
    @patch("glow.device.os.close")
    def test_context_manager(self, mock_close, mock_select, mock_open, mock_read, mock_getattr, mock_setattr):
        mock_open.return_value = 42
        mock_select.return_value = ([42], [], [])
        mock_read.side_effect = [b"\n"]
        mock_getattr.return_value = [0, 0, 0, 0, 0, 0, [0] * 8]

        with DeviceBackend("/dev/ttyUSB0") as backend:
            assert backend._fd == 42
        mock_close.assert_called_once_with(42)
