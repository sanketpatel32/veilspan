"""First-use bootstrap must work offline in tests and never run an unverified file."""

import hashlib
import io
import tarfile
import urllib.error
import urllib.request
import zipfile
from concurrent.futures import ThreadPoolExecutor
from pathlib import Path
from unittest.mock import Mock

import pytest

from veilspan import _runtime
from veilspan.client import _cli_path


@pytest.fixture(autouse=True)
def cache(tmp_path, monkeypatch):
    monkeypatch.setenv("VEILSPAN_CACHE_DIR", str(tmp_path))
    monkeypatch.delenv("VEILSPAN_AUTO_DOWNLOAD", raising=False)
    monkeypatch.delenv("VEILSPAN_CLI", raising=False)
    monkeypatch.setattr(_runtime.shutil, "which", lambda _: None)
    request = Mock(side_effect=AssertionError("Unexpected network request"))
    monkeypatch.setattr(urllib.request, "urlopen", request)
    return request


def archive(entry="desertant.exe"):
    data = io.BytesIO()
    with zipfile.ZipFile(data, "w") as bundle:
        bundle.writestr(entry, b"fixture")
        bundle.writestr("THIRD_PARTY_NOTICES.md", b"keep")
    return data.getvalue()


def serve(request, blob):
    response = io.BytesIO(blob)
    response.geturl = lambda: "https://example.org/release"
    request.side_effect = None
    request.return_value = response
    return hashlib.sha256(blob).hexdigest()


def test_override_precedence(monkeypatch):
    monkeypatch.setattr(_runtime.shutil, "which", lambda _: "on-path")
    assert _cli_path() == "on-path"
    monkeypatch.setenv("VEILSPAN_CLI", "custom")
    assert _cli_path() == "custom"
    assert _cli_path("given") == "given"


@pytest.mark.parametrize(
    "system,arch,filename",
    [
        ("Windows", "AMD64", "windows-x86_64.zip"),
        ("Darwin", "arm64", "darwin-arm64.tar.gz"),
        ("Linux", "aarch64", "linux-arm64.tar.gz"),
        ("Linux", "x86_64", "linux-x86_64.tar.gz"),
    ],
)
def test_pinned_platform(monkeypatch, system, arch, filename):
    monkeypatch.setattr(_runtime.platform, "system", lambda: system)
    monkeypatch.setattr(_runtime.platform, "machine", lambda: arch)
    monkeypatch.setattr(_runtime.platform, "libc_ver", lambda: ("glibc", "2.35"))
    asset = Mock(return_value=Path("test"))
    monkeypatch.setattr(_runtime, "_asset", asset)
    _cli_path()
    url, digest, exe, _ = asset.call_args.args
    assert url == _runtime._CLI_RELEASE + "/desertant-" + filename
    assert len(bytes.fromhex(digest)) == 32
    assert exe == ("desertant.exe" if system == "Windows" else "desertant")


def test_unsupported_host(monkeypatch):
    monkeypatch.setattr(_runtime.platform, "system", lambda: "Linux")
    monkeypatch.setattr(_runtime.platform, "machine", lambda: "i386")
    with pytest.raises(FileNotFoundError, match="VEILSPAN_CLI"):
        _cli_path()
    monkeypatch.setattr(_runtime.platform, "machine", lambda: "x86_64")
    monkeypatch.setattr(_runtime.platform, "libc_ver", lambda: ("glibc", "2.31"))
    with pytest.raises(FileNotFoundError, match="glibc"):
        _cli_path()


def test_first_use_and_concurrent_reuse(cache, monkeypatch, tmp_path):
    blob = archive()
    digest = serve(cache, blob)
    args = ("https://example.org/release", digest, "desertant.exe", "")
    with ThreadPoolExecutor(3) as pool:
        installed = list(pool.map(lambda _: _runtime._asset(*args), range(6)))
    assert installed == [tmp_path / digest / "desertant.exe"] * 6
    assert installed[0].read_bytes() == b"fixture"
    assert (tmp_path / digest / "THIRD_PARTY_NOTICES.md").read_bytes() == b"keep"
    monkeypatch.setenv("VEILSPAN_AUTO_DOWNLOAD", "0")
    assert _runtime._asset(*args) == installed[0]
    cache.assert_called_once()


def test_english_model_is_data_only(cache, monkeypatch, tmp_path):
    entry = f"en_core_web_sm/{_runtime._ENGLISH}"
    digest = serve(cache, archive(entry + "/config.cfg"))
    monkeypatch.setattr(_runtime, "_ENGLISH_SHA256", digest)
    assert Path(_runtime.english_model()) == tmp_path / digest / entry
    assert cache.call_args.args[0].startswith(
        "https://github.com/explosion/spacy-models/"
    )


def test_checksum_failure_is_atomic(cache, tmp_path):
    serve(cache, archive())
    with pytest.raises(RuntimeError, match="SHA-256"):
        _runtime._asset("https://example.org/file", "0" * 64, "desertant.exe", "")
    assert not list(tmp_path.iterdir())
    cache.assert_called_once()


def test_transient_error_retries_once(cache, tmp_path):
    digest = serve(cache, archive())
    cache.side_effect = [TimeoutError(), cache.return_value]
    installed = _runtime._asset("https://example.org/file", digest, "desertant.exe", "")
    assert installed == tmp_path / digest / "desertant.exe"
    assert cache.call_count == 2


def test_permanent_response_does_not_retry(cache):
    cache.side_effect = urllib.error.HTTPError(
        "https://example.org", 404, "missing", {}, None
    )
    with pytest.raises(RuntimeError, match="HTTP 404"):
        _runtime.english_model()
    cache.assert_called_once()


def test_download_errors_and_disabled_flag(cache, tmp_path, monkeypatch):
    cache.side_effect = OSError("unavailable")
    with pytest.raises(RuntimeError, match="network and cache"):
        _runtime.english_model()
    assert not list(tmp_path.iterdir())
    monkeypatch.setenv("VEILSPAN_AUTO_DOWNLOAD", "0")
    with pytest.raises(FileNotFoundError, match="spacy download"):
        _runtime.english_model()
    cache.assert_called_once()


@pytest.mark.parametrize(
    "filename", ["../escape", "/absolute", "C:/path", r"..\escape"]
)
def test_archive_rejects_unsafe_paths(filename, cache, tmp_path):
    digest = serve(cache, archive(filename))
    with pytest.raises(ValueError, match="Unsafe"):
        _runtime._asset("https://example.org/file", digest, "desertant.exe", "")
    assert not list(tmp_path.iterdir())


def test_tar_regular_files_only(cache, tmp_path):
    for link in [True, False]:
        buffer = io.BytesIO()
        with tarfile.open(mode="w:gz", fileobj=buffer) as tar:
            info = tarfile.TarInfo("./desertant")
            if link:
                info.type = tarfile.SYMTYPE
                info.linkname = "other"
                tar.addfile(info)
            else:
                info.size = 1
                tar.addfile(info, io.BytesIO(b"x"))
        digest = serve(cache, buffer.getvalue())
        args = ("https://example.org/tool", digest, "desertant", "")
        if link:
            with pytest.raises(ValueError, match="archive entry"):
                _runtime._asset(*args)
            assert not list(tmp_path.iterdir())
        else:
            assert _runtime._asset(*args).read_bytes() == b"x"
