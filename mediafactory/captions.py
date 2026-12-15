"""Convert reviewer-supplied plain-text SRT into normalized SRT and WebVTT."""

import html
import re

STAMP = r"[0-9]{2}:[0-5][0-9]:[0-5][0-9],[0-9]{3}"
INTERVAL = re.compile(f"({STAMP}) --> ({STAMP})")


def milliseconds(stamp: str) -> int:
    h, m, s, ms = map(int, re.split("[:,]", stamp))
    return ((h * 60 + m) * 60 + s) * 1000 + ms


def tracks(text: str, duration: int) -> tuple[str, str]:
    text = text.removeprefix("\ufeff").replace("\r\n", "\n").replace("\r", "\n").strip()
    if any((ord(ch) < 32 and ch != "\n") or ch in "\u2028\u2029" for ch in text):
        raise ValueError("SRT: укажите только текст без управляющих символов.")
    previous = 0
    srt, vtt = [], []
    for number, block in enumerate(re.split(r"\n[ ]*\n+", text), 1):
        lines = block.split("\n")
        stamp = INTERVAL.fullmatch(lines[1]) if len(lines) >= 3 else None
        if not stamp or lines[0] != str(number):
            raise ValueError(f"SRT: проверьте номер и время блока {number}.")
        start, end = map(milliseconds, stamp.groups())
        if not previous <= start < end <= duration * 1000:
            raise ValueError(
                f"SRT: интервал {number} пересекает соседний или выходит за длительность."
            )
        body = lines[2:]
        if (
            len(body) > 3
            or not all(line.strip() for line in body)
            or len("".join(body)) > 100
            or any("-->" in line for line in body)
        ):
            raise ValueError(
                f"SRT: в блоке {number} нужны 1–3 непустые строки до 100 знаков."
            )
        srt.append(block)
        vtt.append(
            "\n".join(
                [
                    lines[0],
                    lines[1].replace(",", "."),
                    *[html.escape(line, quote=False) for line in body],
                ]
            )
        )
        previous = end
    return "\n\n".join(srt) + "\n", "WEBVTT\n\n" + "\n\n".join(vtt) + "\n"
