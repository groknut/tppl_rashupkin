from dataclasses import dataclass
import math


@dataclass
class Led:
    is_on: bool = False
    color: str = "#000000"
    brightness: int = 100

    def effective_hex(self):
        if not self.is_on:
            return "000000"

        hex_color = self.color.lstrip("#")
        r = math.ceil(int(hex_color[0:2], 16) * self.brightness / 100)
        g = math.ceil(int(hex_color[2:4], 16) * self.brightness / 100)
        b = math.ceil(int(hex_color[4:6], 16) * self.brightness / 100)

        return f"{r:02X}{g:02X}{b:02X}"

