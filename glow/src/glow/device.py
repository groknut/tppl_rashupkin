import os
import select
import termios
import time

from .errors import DeviceError
from .interpreter import DEVICE_LED_COUNT, ExecutionBackend, build_frame


BAUD_MAP = {
    9600: termios.B9600,
    19200: termios.B19200,
    38400: termios.B38400,
    57600: termios.B57600,
    115200: termios.B115200,
}


class DeviceBackend(ExecutionBackend):
    def __init__(self, port, timeout=3.0, ready_timeout=2.0,
                 led_count=DEVICE_LED_COUNT, baud=115200):
        if led_count <= 0:
            raise DeviceError("количество светодиодов должно быть положительным")
        if baud not in BAUD_MAP:
            raise DeviceError(f"неподдерживаемая скорость: {baud}")
        self.port = port
        self.timeout = timeout
        self.ready_timeout = ready_timeout
        self.led_count = led_count
        self.baud = baud
        self._fd = None
        self.frames = []

    def open(self):
        if self._fd is not None:
            return
        try:
            self._fd = os.open(self.port, os.O_RDWR | os.O_NOCTTY)
        except OSError as e:
            raise DeviceError(f"не удалось открыть устройство '{self.port}': {e}") from e
        self._configure_baud()
        self._read_line(self.ready_timeout)

    def _configure_baud(self):
        try:
            attrs = termios.tcgetattr(self._fd)
            attrs[4] = BAUD_MAP[self.baud]  # ispeed
            attrs[5] = BAUD_MAP[self.baud]  # ospeed
            # raw режим: без эха, без канонической обработки
            attrs[3] = 0  # c_lflag
            attrs[6][termios.VMIN] = 0
            attrs[6][termios.VTIME] = 0
            termios.tcsetattr(self._fd, termios.TCSANOW, attrs)
        except (OSError, termios.error) as e:
            raise DeviceError(f"не удалось настроить скорость {self.baud}: {e}") from e

    def close(self):
        if self._fd is not None:
            os.close(self._fd)
            self._fd = None

    def __enter__(self):
        self.open()
        return self

    def __exit__(self, *args):
        self.close()

    def _read_line(self, timeout):
        if self._fd is None:
            raise DeviceError("устройство не открыто")
        deadline = time.monotonic() + timeout
        buf = bytearray()
        while True:
            remaining = deadline - time.monotonic()
            if remaining <= 0:
                return None
            if not select.select([self._fd], [], [], remaining)[0]:
                return None
            try:
                chunk = os.read(self._fd, 1)
            except OSError as e:
                raise DeviceError(f"ошибка чтения устройства: {e}") from e
            if not chunk:
                return None
            if chunk == b"\n":
                return buf.decode("utf-8", errors="replace").rstrip("\r")
            buf.extend(chunk)

    def _send_frame(self, frame):
        if self._fd is None:
            raise DeviceError("устройство не открыто")
        payload = (frame + "\n").encode("ascii")
        written = 0
        try:
            while written < len(payload):
                written += os.write(self._fd, payload[written:])
        except OSError as e:
            raise DeviceError(f"ошибка записи устройства: {e}") from e

        response = self._read_line(self.timeout)
        if response is None:
            raise DeviceError(f"таймаут ожидания ответа на кадр '{frame}'")
        if response == "ERR":
            raise DeviceError(f"устройство отклонило кадр '{frame}' с ошибкой ERR")
        if response != "OK":
            raise DeviceError(f"неожиданный ответ устройства: '{response}'")

    def on_state(self, time_ms, leds, targets):
        if len(leds) > self.led_count:
            raise DeviceError(
                f"устройство поддерживает не более {self.led_count} светодиодов, получено {len(leds)}"
            )
        frame = build_frame(leds, self.led_count)
        self._send_frame(frame)
        self.frames.append(frame)
        time.sleep(0.05)

    def on_wait(self, duration_ms):
        if duration_ms > 0:
            time.sleep(duration_ms / 1000.0)
