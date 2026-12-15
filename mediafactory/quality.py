"""Small, deterministic gates for a single-operator FFmpeg studio."""

import hashlib
import re
from dataclasses import dataclass
from fractions import Fraction
from functools import lru_cache
from pathlib import Path
from textwrap import wrap

from PIL import ImageFont

# Only regular media containers. No playlist, redirector, external URL or
# arbitrary FFmpeg input options can be injected by a campaign.
ALLOWED_MEDIA = (
    "mov,mp4,m4a,3gp,3g2,mj2,matroska,webm,wav,mp3,aac,ogg,flac,"
    "png_pipe,jpeg_pipe,webp_pipe"
)
INPUT_LIMITS = ["-protocol_whitelist", "file", "-format_whitelist", ALLOWED_MEDIA]


def snapshot(root: Path, folder: Path, asset: dict, max_bytes: int) -> Path:
    """Hash the exact chunks we copy, then let ffmpeg read *that copy*.

    Do not validate the registry now and reopen a potentially different source
    for each scene. The caller owns a private temporary directory per run.
    """
    if not asset.get("approved") or not re.fullmatch(r"[a-f0-9]{32}", asset["key"]):
        raise ValueError("Источник не допущен к рендеру.")
    source = root / ("asset-" + asset["key"])
    dest = folder / ("input-" + asset["key"])
    if dest.exists():  # Same approved file used for more than one track.
        return dest
    if source.is_symlink() or not source.is_file():
        raise ValueError("Исходник отсутствует. Загрузите файл заново.")
    digest = hashlib.sha256()
    size = 0
    with source.open("rb") as src, dest.open("xb") as target:
        while chunk := src.read(128 * 1024):
            size += len(chunk)
            if size > max_bytes:
                raise ValueError("Размер исходника превысил лимит.")
            digest.update(chunk)
            target.write(chunk)
    if not size or digest.hexdigest() != asset["sha256"]:
        raise ValueError(
            "Исходник изменился после загрузки. Сверьте права и загрузите файл заново."
        )
    return dest


@dataclass(frozen=True)
class Title:
    text: str
    font_size: int
    spacing: int
    travel: int


@lru_cache(maxsize=64)
def font_at(path: str, size: int):
    return ImageFont.truetype(path, size, layout_engine=ImageFont.Layout.BASIC)


def title_layout(
    text: str, width: int, height: int, template: str, font_path: str
) -> Title:
    """Fit actual glyphs inside the 90%-wide title plate, not a character count."""
    scale = {"showcase": 0.057, "explainer": 0.048, "kinetic": 0.062}[template]
    preferred = max(15, round(min(width, height) * scale))
    travel = round(
        height * {"showcase": 0.018, "explainer": 0.006, "kinetic": 0.024}[template]
    )
    spacing = max(2, round(height * 0.004))
    # Top of text: 57% plus motion. Reserve 2% at the bottom of the 50–80% plate.
    max_height = int(0.21 * height) - travel
    max_width = int(width * 0.82)
    for size in range(preferred, max(9, round(min(width, height) * 0.026)) - 1, -1):
        font = font_at(font_path, size)
        ascent, descent = font.getmetrics()
        for columns in range(20, 7, -1):
            lines = wrap(text, width=columns)
            if not lines or len(lines) * (ascent + descent + spacing) > max_height:
                break
            if all(font.getlength(line) <= max_width for line in lines):
                return Title("\n".join(lines), size, spacing, travel)
    raise ValueError("Текст не помещается в безопасную область. Сократите заголовок.")


def qc_passes(qc: dict, width: int, height: int) -> bool:
    """Unmeasured audio, missing FPS or a different codec must not be approved."""
    try:
        fps = Fraction(qc["fps"])
    except (ValueError, KeyError, TypeError, ZeroDivisionError):
        return False
    return (
        qc["width"] == width
        and qc["height"] == height
        and qc["video_codec"] == "h264"
        and qc["audio_codec"] == "aac"
        and fps == 30
        and qc["duration_delta"] <= 0.2
        and not qc["black_seconds"]
        and qc["max_volume_db"] is not None
        and qc["max_volume_db"] < -0.1
    )
