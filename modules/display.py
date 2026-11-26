import os
import sys
import re

GAP = 3

_ANSI_RE = re.compile(r"\033\[[0-9;]*m")


class Color:
    RESET = "\033[0m"
    BOLD = "\033[1m"
    DIM = "\033[2m"

    BLACK = "\033[30m"
    RED = "\033[31m"
    GREEN = "\033[32m"
    YELLOW = "\033[33m"
    BLUE = "\033[34m"
    MAGENTA = "\033[35m"
    CYAN = "\033[36m"
    WHITE = "\033[37m"

    BRIGHT_BLACK = "\033[90m"
    BRIGHT_RED = "\033[91m"
    BRIGHT_GREEN = "\033[92m"
    BRIGHT_YELLOW = "\033[93m"
    BRIGHT_BLUE = "\033[94m"
    BRIGHT_MAGENTA = "\033[95m"
    BRIGHT_CYAN = "\033[96m"
    BRIGHT_WHITE = "\033[97m"


def _supports_color() -> bool:
    if not hasattr(sys.stdout, "isatty") or not sys.stdout.isatty():
        return False
    return os.environ.get("TERM", "") not in ("dumb", "")


USE_COLOR = _supports_color()


def colorize(text: str, *codes: str) -> str:
    if not USE_COLOR or not codes:
        return text
    return "".join(codes) + text + Color.RESET


def _visible_len(line: str) -> int:
    return len(_ANSI_RE.sub("", line))


def load_ascii(path: str) -> list[str]:
    try:
        with open(path, "r", encoding="utf-8") as fh:
            lines = fh.read().splitlines()
        while lines and not lines[0].strip():
            lines.pop(0)
        while lines and not lines[-1].strip():
            lines.pop()
        return lines
    except OSError as exc:
        return [f"[Arte não encontrada: {exc.filename}]"]


def ascii_max_width(lines: list[str]) -> int:
    return max((_visible_len(l) for l in lines), default=0)


_GREETING_ICON_COLORS = {
    "dia": Color.BRIGHT_YELLOW,
    "tarde": Color.BRIGHT_CYAN,
    "noite": Color.BRIGHT_BLUE,
    "madrugada": Color.BRIGHT_MAGENTA,
}


def build_info_lines(
    info: dict[str, str],
    username_host: str,
    greeting: tuple[str, str, str] | None = None,
) -> list[str]:
    lines: list[str] = []

    if greeting:
        icon, text, period = greeting
        icon_col = colorize(icon, Color.BOLD, _GREETING_ICON_COLORS.get(period, Color.BRIGHT_GREEN))
        text_col = colorize(text, Color.BOLD, Color.BRIGHT_GREEN)
        lines.append(f"{icon_col} {text_col}")
        lines.append("")

    user, _, host = username_host.partition("@")
    header = (
        colorize(user, Color.BOLD, Color.BRIGHT_CYAN)
        + colorize("@", Color.BOLD, Color.WHITE)
        + colorize(host, Color.BOLD, Color.BRIGHT_CYAN)
    )
    lines.append(header)

    sep_len = _visible_len(header)
    lines.append(colorize("─" * sep_len, Color.BRIGHT_BLUE))

    for label, value in info.items():
        if label == "":
            lines.append("")
            continue

        label_col = colorize(f"{label}: ", Color.BOLD, Color.BRIGHT_YELLOW)
        value_col = colorize(value, Color.WHITE)
        lines.append(f"{label_col}{value_col}")

    if USE_COLOR:
        lines.append("")
        lines.append("".join(f"\033[{30 + i}m██\033[0m" for i in range(8)))
        lines.append("".join(f"\033[{90 + i}m██\033[0m" for i in range(8)))

    return lines


def render(ascii_lines: list[str], info_lines: list[str]) -> None:
    max_w = ascii_max_width(ascii_lines)
    total = max(len(ascii_lines), len(info_lines))

    for i in range(total):
        if i < len(ascii_lines):
            art = ascii_lines[i]
            pad = max_w - _visible_len(art)
            art_col = colorize(art, Color.BRIGHT_CYAN) + " " * pad
        else:
            art_col = " " * max_w

        info_col = info_lines[i] if i < len(info_lines) else ""
        print(f"{art_col}{' ' * GAP}{info_col}")

    print()