"""Approval binds to the rendered bytes, not just a job ID.

This protects against accidental file drift and concurrent UI actions in the
single-process local studio. It is not a signature against a compromised host.
"""
import hashlib
import json
import os
import tempfile
import threading
import zipfile
from contextlib import nullcontext
from pathlib import Path

FILES = ("video.mp4", "captions.srt", "captions.vtt", "thumb.jpg")
_LOCKS = tuple(threading.Lock() for _ in range(64))


def lock(job_id: str):
    """Fixed stripes keep the number of locks bounded as the ledger grows."""
    return _LOCKS[hash(job_id) % len(_LOCKS)]


def write(path: Path, data: bytes):
    with tempfile.NamedTemporaryFile(dir=path.parent, delete=False) as f:
        tmp = Path(f.name)
        try:
            f.write(data)
            f.flush()
            os.fsync(f.fileno())
        except BaseException:
            tmp.unlink(missing_ok=True)
            raise
    try:
        tmp.replace(path)
    finally:
        tmp.unlink(missing_ok=True)


def save_manifest(folder: Path, manifest: dict) -> str:
    payload = json.dumps(manifest, ensure_ascii=False, indent=2).encode("utf-8")
    write(folder / "manifest.json", payload)
    return hashlib.sha256(payload).hexdigest()


def file_hashes(folder: Path, archive: zipfile.ZipFile | None = None) -> dict[str, str]:
    result = {}
    for name in FILES:
        path = folder / name
        if path.is_symlink() or not path.is_file():
            raise ValueError("Missing or non-regular artifact")
        digest = hashlib.sha256()
        with path.open("rb") as source, (
            archive.open(name, "w") if archive else nullcontext()
        ) as sink:
            while chunk := source.read(1024 * 1024):
                digest.update(chunk)
                if sink:
                    sink.write(chunk)
        result[name] = digest.hexdigest()
    return result


def check(folder: Path, seal: str | None, output: Path | None = None) -> dict:
    """Hash the exact chunks sent into a private, request-specific ZIP."""
    manifest_path = folder / "manifest.json"
    if manifest_path.is_symlink() or not manifest_path.is_file() or manifest_path.stat().st_size > 65536:
        raise ValueError("Invalid manifest")
    payload = manifest_path.read_bytes()
    if not seal or hashlib.sha256(payload).hexdigest() != seal:
        raise ValueError("Unbound or changed manifest")
    manifest = json.loads(payload)
    if manifest["job"] != folder.name:
        raise ValueError("Different job")
    with zipfile.ZipFile(output, "w") if output else nullcontext() as archive:
        if file_hashes(folder, archive) != manifest["file_sha256"]:
            raise ValueError("Artifact bytes changed after render")
        if archive:
            archive.writestr("manifest.json", payload)
    return manifest
