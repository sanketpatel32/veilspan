"""Fetch pinned upstream runtimes into a private user cache on first use."""

from __future__ import annotations

import hashlib
import http.client
import logging
import os
import platform
import shutil
import ssl
import stat
import tarfile
import tempfile
import threading
import urllib.error
import urllib.request
import zipfile
from pathlib import Path, PurePosixPath

# https://github.com/Desert-Ant-Labs/desert-ant-cli/releases/tag/v1.4.0
_CLI_RELEASE = (
    "https://github.com/Desert-Ant-Labs/desert-ant-cli/releases/download/v1.4.0"
)
_CLI_SHA256 = {
    "darwin-arm64": "4d401dc9c9cb77efee19c1bf2ba64849c33064f48eca7c83cbb113080895c1a3",
    "linux-arm64": "427e0d1419c4f05f11be1312d58ca2dbedf90229244a6c1da5f44a3dda0d89eb",
    "linux-x86_64": "765e0757d294b24112fb6d1d466035998044a97c211016c82c5fd4a3af08c45b",
    "windows-x86_64": "2afaf434abbdf4e5172f0e4a4fc38638dc1f9731eb94894c0aec8280689ba984",
}
_ENGLISH = "en_core_web_sm-3.8.0"
_ENGLISH_URL = (
    f"https://github.com/explosion/spacy-models/releases/download/en_core_web_sm-3.8.0/"
    f"{_ENGLISH}-py3-none-any.whl"
)
_ENGLISH_SHA256 = "1932429db727d4bff3deed6b34cfc05df17794f4a52eeb26cf8928f7c1a0fb85"
_INSTALL_LOCK = threading.Lock()
_CLI_HINT = (
    "Install the official Desert Ant CLI on PATH or set VEILSPAN_CLI to its full path."
)


def _cache() -> Path:
    if custom := os.getenv("VEILSPAN_CACHE_DIR"):
        return Path(custom).expanduser().absolute()
    if os.name == "nt":
        return (
            Path(os.getenv("LOCALAPPDATA") or Path.home() / "AppData/Local")
            / "veilspan"
        )
    if platform.system() == "Darwin":
        return Path.home() / "Library/Caches/veilspan"
    xdg = os.getenv("XDG_CACHE_HOME")
    root = Path(xdg) if xdg and Path(xdg).is_absolute() else Path.home() / ".cache"
    return root / "veilspan"


def _download(url: str, expected: str, archive: Path) -> None:
    digest = hashlib.sha256()
    with urllib.request.urlopen(url, timeout=90) as source, archive.open("xb") as out:
        if not source.geturl().startswith("https://"):
            raise RuntimeError("Refusing an insecure runtime download")
        while chunk := source.read(1024 * 1024):
            if out.tell() + len(chunk) > 70 * 1024 * 1024:
                raise RuntimeError("Unexpected runtime download size")
            digest.update(chunk)
            out.write(chunk)
    if digest.hexdigest() != expected:
        raise RuntimeError("Runtime SHA-256 mismatch. No files were installed.")


def _fetch(url: str, expected: str, archive: Path) -> None:
    try:
        _download(url, expected, archive)
        return
    except urllib.error.HTTPError as error:
        if error.code not in {408, 500, 502, 503, 504}:
            raise
    except urllib.error.URLError as error:
        if isinstance(error.reason, ssl.SSLError):
            raise
    except (TimeoutError, ConnectionError, http.client.IncompleteRead):
        pass
    # Retry a transient network error once. Never retry an integrity failure.
    archive.unlink(missing_ok=True)
    logging.getLogger(__name__).info("Download interrupted. Retrying once.")
    _download(url, expected, archive)


def _destination(root: Path, name: str) -> Path:
    path = PurePosixPath(name)
    if path.is_absolute() or ".." in path.parts or "\\" in name or ":" in name:
        raise ValueError("Unsafe runtime archive path")
    dest = root / path
    dest.parent.mkdir(parents=True, exist_ok=True)
    return dest


def _unpack(archive: Path, root: Path) -> None:
    # Only regular files in a new directory. No links or archive-supplied modes.
    if zipfile.is_zipfile(archive):
        with zipfile.ZipFile(archive) as package:
            for item in package.infolist():
                if item.is_dir():
                    continue
                if stat.S_ISLNK(item.external_attr >> 16):
                    raise ValueError("Unexpected link in runtime archive")
                dest = _destination(root, item.filename)
                with package.open(item) as src, dest.open("xb") as out:
                    shutil.copyfileobj(src, out)
        return
    with tarfile.open(archive, "r:gz") as package:
        for member in package:
            if member.isdir():
                continue
            if not member.isfile():
                raise ValueError("Unexpected runtime archive entry")
            dest = _destination(root, member.name)
            member_file = package.extractfile(member)
            if member_file is None:
                raise ValueError("Missing runtime file")
            with member_file, dest.open("xb") as out:
                shutil.copyfileobj(member_file, out)


def _asset(url: str, digest: str, entry: str, hint: str) -> Path:
    cache = _cache()
    target = cache / digest
    ready = target / entry
    with _INSTALL_LOCK:
        if ready.is_file():
            return ready
        if target.exists():
            raise RuntimeError(f"Incomplete Veilspan cache at {target}. {hint}")
        if os.getenv("VEILSPAN_AUTO_DOWNLOAD", "1").lower() not in {"1", "yes", "true"}:
            raise FileNotFoundError(
                f"Veilspan automatic downloads are disabled. {hint}"
            )
        logging.getLogger(__name__).info("Downloading %s to %s", url, cache)
        try:
            cache.mkdir(mode=0o700, parents=True, exist_ok=True)
            with tempfile.TemporaryDirectory(dir=cache) as temp:
                archive = Path(temp) / "download"
                _fetch(url, digest, archive)
                stage = Path(temp) / "files"
                stage.mkdir(mode=0o700)
                _unpack(archive, stage)
                if not (stage / entry).is_file():
                    raise RuntimeError(
                        f"Missing {entry} in the verified runtime archive"
                    )
                if entry == "desertant":
                    (stage / entry).chmod(0o700)
                try:
                    stage.rename(target)
                except OSError:
                    # Another process may have finished installing the same build.
                    if not ready.is_file():
                        raise
        except (OSError, http.client.HTTPException) as error:
            reason = (
                f"HTTP {error.code}"
                if isinstance(error, urllib.error.HTTPError)
                else type(error).__name__
            )
            raise RuntimeError(
                f"Could not set up {url.rsplit('/', 1)[-1]} ({reason}). "
                f"Check network and cache access. {hint}"
            ) from error
    return ready


def managed_cli() -> str:
    system = platform.system().lower()
    arch = platform.machine().lower()
    arch = {"amd64": "x86_64", "aarch64": "arm64"}.get(arch, arch)
    key = f"{system}-{arch}"
    if key not in _CLI_SHA256:
        raise FileNotFoundError(
            f"No automatic Desert Ant install for {key}. {_CLI_HINT}"
        )
    if system == "linux":
        libc, version = platform.libc_ver()
        if libc != "glibc" or tuple(map(int, version.split(".")[:2])) < (2, 35):
            raise FileNotFoundError(
                f"Desert Ant on Linux requires glibc 2.35+. {_CLI_HINT}"
            )
    windows = system == "windows"
    suffix = "zip" if windows else "tar.gz"
    url = f"{_CLI_RELEASE}/desertant-{key}.{suffix}"
    exe = "desertant.exe" if windows else "desertant"
    return str(_asset(url, _CLI_SHA256[key], exe, _CLI_HINT))


def english_model() -> str:
    """Use the official spaCy model data without running pip or importing wheel code."""
    config = _asset(
        _ENGLISH_URL,
        _ENGLISH_SHA256,
        f"en_core_web_sm/{_ENGLISH}/config.cfg",
        "Install the English model with python -m spacy download en_core_web_sm.",
    )
    return str(config.parent)
