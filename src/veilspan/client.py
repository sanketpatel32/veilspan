"""Reversible redaction in Python, optionally backed by the Desert Ant CLI."""

from __future__ import annotations

import os
from collections.abc import Callable, Iterable, Iterator
from itertools import islice, pairwise
from threading import TIMEOUT_MAX, Lock
from time import monotonic
from typing import TYPE_CHECKING, Any, Literal, TypeVar

from . import _rules
from ._ages import age_after_name
from ._spans import Span, mask
from ._version import __version__
from .models import Label, RedactionOptions, RedactionResult

if TYPE_CHECKING:
    from concurrent.futures import Future

_T = TypeVar("_T")


def _check_batch_size(batch_size: int) -> None:
    if isinstance(batch_size, bool) or not isinstance(batch_size, int):
        raise TypeError("batch_size must be an integer")
    if batch_size < 1:
        raise ValueError("batch_size must be positive")


def _cli_path(executable: str | None = None) -> str:
    import shutil

    path = executable or os.getenv("VEILSPAN_CLI") or shutil.which("desertant")
    if path:
        return path
    from ._runtime import managed_cli

    return managed_cli()


class Redact:
    """Use the Desert Ant model by default, or backend="python" to skip the CLI.

    Python uses the same rules as redact_structured. Setting high_recall adds
    the optional English analyzer to either backend. Timeout and the minimum
    confidence threshold only apply to Desert Ant.
    """

    def __init__(
        self,
        *,
        backend: Literal["desertant", "python"] = "desertant",
        executable: str | None = None,
        timeout: float = 120,
        default_options: RedactionOptions | None = None,
    ):
        if not 0 < timeout <= TIMEOUT_MAX:
            raise ValueError("timeout must be positive and within the platform limit")
        if backend not in ("desertant", "python"):
            raise ValueError("backend must be 'desertant' or 'python'")
        if backend == "python" and executable is not None:
            raise ValueError("executable requires backend='desertant'")
        self._backend = backend
        self.timeout = timeout
        self.default_options = default_options or RedactionOptions()
        self.cli_version: str | None = None
        self._analyzer = None
        self._lock = Lock()
        self._closed = False
        if backend == "python":
            return

        import subprocess
        from concurrent.futures import ThreadPoolExecutor

        path = _cli_path(executable)
        self._process = subprocess.Popen(
            [path, "mcp", "--tools", "redact", "--no-llm", "--read-only"],
            stdin=subprocess.PIPE,
            stdout=subprocess.PIPE,
            stderr=subprocess.DEVNULL,
        )
        self._worker = ThreadPoolExecutor(max_workers=1)
        self._id = 0
        try:
            info = self._request(
                "initialize",
                {
                    "protocolVersion": "2025-06-18",
                    "capabilities": {},
                    "clientInfo": {"name": "veilspan", "version": __version__},
                },
            )
            self.cli_version = info["serverInfo"]["version"]
            self._send({"method": "notifications/initialized"})
        except BaseException:
            self.close()
            raise

    @classmethod
    def from_pretrained(
        cls, repo_id: str = "desert-ant-labs/redact", **kwargs: Any
    ) -> Redact:
        """Start the CLI. It fetches its own pinned model on first use."""
        if repo_id != "desert-ant-labs/redact":
            raise ValueError("Only the official Redact model is supported")
        if kwargs.get("backend", "desertant") != "desertant":
            raise ValueError("from_pretrained requires backend='desertant'")
        return cls(**kwargs)

    def __enter__(self) -> Redact:  # noqa: PYI034 - Python 3.10 lacks typing.Self
        return self

    def __exit__(self, *args: object) -> None:
        self.close()

    def close(self) -> None:
        with self._lock:
            if self._closed:
                return
            self._closed = True
            self._analyzer = None
            if self._backend == "python":
                return
            import subprocess

            process = self._process
            self._worker.shutdown()
            if process.stdin:
                process.stdin.close()
            try:
                process.wait(timeout=2)
            except subprocess.TimeoutExpired:
                process.kill()
                process.wait()
            if process.stdout:
                process.stdout.close()

    def _send(self, message: dict) -> None:
        import json

        stream = self._process.stdin
        assert stream is not None
        stream.write(
            json.dumps({"jsonrpc": "2.0", **message}, ensure_ascii=False).encode()
            + b"\n"
        )
        stream.flush()

    def _receive(self) -> dict:
        import json

        stream = self._process.stdout
        assert stream is not None
        for line in stream:
            try:
                response = json.loads(line)
            except (ValueError, RecursionError):
                break
            if not isinstance(response, dict):
                break
            if "id" not in response:  # Notification, not the response to our call.
                continue
            if response["id"] != self._id or "error" in response:
                break
            result = response.get("result")
            if not isinstance(result, dict) or result.get("isError"):
                break
            return result
        # CLI diagnostics may contain the input, so never forward them to logs.
        raise RuntimeError(
            "Redaction CLI failed. Check desertant doctor, model access and licensing."
        )

    def _wait_for_cli(self, task: Future[_T], deadline: float) -> _T:
        from concurrent.futures import TimeoutError

        try:
            return task.result(timeout=max(0, deadline - monotonic()))
        except TimeoutError:
            self._process.kill()
            self._process.wait()
            raise TimeoutError("Redaction CLI timed out and was stopped") from None

    def _request(
        self, method: str, params: dict, during: Callable[[], None] | None = None
    ) -> dict:
        from concurrent.futures import TimeoutError

        deadline = monotonic() + self.timeout
        if not self._lock.acquire(timeout=self.timeout):
            # Another caller owns the process. Never kill its in-flight request.
            raise TimeoutError("Timed out waiting for the redaction client")
        try:
            if self._process.poll() is not None:
                raise RuntimeError("Redaction CLI is closed")
            self._id += 1
            message = {"method": method, "params": params, "id": self._id}
            # Start inference before local Python work can occupy the GIL.
            # Both blocking pipe operations share one deadline.
            self._wait_for_cli(self._worker.submit(self._send, message), deadline)
            reply = self._worker.submit(self._receive)
            try:
                if during is not None:
                    during()
            finally:
                # Even if local analysis fails, consume this request's response.
                result = self._wait_for_cli(reply, deadline)
            return result
        finally:
            self._lock.release()

    def redaction(
        self, text: str, options: RedactionOptions | None = None
    ) -> RedactionResult:
        """Mask selected detections, retaining Python character offsets and a restore map."""
        opts = options or self.default_options
        opts._check_text(text)
        if not text or text.isspace() or not opts.labels:
            if self._closed:
                raise RuntimeError("Redaction client is closed")
            return RedactionResult(text, text)
        if self._backend == "python" and not opts.high_recall:
            with self._lock:
                if self._closed:
                    raise RuntimeError("Redaction client is closed")
                return _rules._redact_checked(text, opts)
        extra: list[Span] = []

        def detect_local() -> None:
            extra.extend(_rules.detect(text, opts))
            if opts.high_recall:
                from . import _presidio

                if self._analyzer is None:
                    self._analyzer = _presidio.create_analyzer()
                extra.extend(
                    _presidio.analyze(
                        self._analyzer,
                        text,
                        include_age_statistics=opts.include_age_statistics,
                    )
                )

        if self._backend == "python":
            with self._lock:
                if self._closed:
                    raise RuntimeError("Redaction client is closed")
                detect_local()
            return mask(text, extra, opts)

        result = self._request(
            "tools/call",
            {
                "name": "desertant_redact",
                "arguments": {"text": text, "min-confidence": opts.minimum_confidence},
            },
            detect_local,
        )
        try:
            return _decode(text, result["structuredContent"], opts, extra)
        except (KeyError, TypeError, ValueError, AttributeError, OverflowError):
            raise RuntimeError("Invalid redaction CLI response") from None

    def redact_many(
        self, texts: Iterable[str], options: RedactionOptions | None = None
    ) -> list[RedactionResult]:
        """Mask a batch in input order. Reuse exact repeats only within this call."""
        if isinstance(texts, (str, bytes)):
            raise TypeError("texts must be an iterable of strings, not a single string")
        batch: dict[str, RedactionResult] = {}
        results = []
        for text in texts:
            if not isinstance(text, str):
                raise TypeError("every input must be a string")
            previous = batch.get(text)
            if previous is None:
                result = batch[text] = self.redaction(text, options)
            else:
                result = RedactionResult(
                    previous.original_text,
                    previous.redacted_text,
                    previous.items.copy(),
                )
            results.append(result)
        return results

    def iter_redact(
        self,
        texts: Iterable[str],
        options: RedactionOptions | None = None,
        *,
        batch_size: int = 100,
    ) -> Iterator[RedactionResult]:
        """Yield results in order, reading at most one batch of records ahead.

        Keep the client open while iterating. Each string is a separate document.
        Exact repeats share detection work only within the current batch.
        """
        if isinstance(texts, (str, bytes)):
            raise TypeError("texts must be an iterable of strings, not a single string")
        _check_batch_size(batch_size)
        records = iter(texts)
        while batch := self.redact_many(islice(records, batch_size), options):
            yield from batch
            del batch  # Release originals before reading the next batch.


def _cli_spans(text: str, data: dict) -> Iterator[Span]:
    # The CLI reports replacements without offsets. Align both strings, refusing
    # a mismatched response instead of guessing where a repeated value belongs.
    masked = data["redacted"]
    if not isinstance(masked, str) or not isinstance(data["items"], list):
        raise TypeError("Invalid CLI response")
    src = dst = 0
    for item in data["items"]:
        token, value = item["placeholder"], item["original"]
        if (
            not isinstance(token, str)
            or not isinstance(value, str)
            or not token
            or not value
        ):
            raise ValueError("Empty CLI replacement")
        confidence = item["confidence"]
        if type(confidence) not in (int, float) or not 0 <= confidence <= 1:
            raise ValueError("Invalid CLI confidence")
        pos = masked.find(token, dst)
        while pos != -1:
            start = src + pos - dst
            if text.startswith(value, start) and text[src:start] == masked[dst:pos]:
                break
            pos = masked.find(token, pos + 1)
        else:
            raise ValueError("CLI replacement does not match input")
        src, dst = start + len(value), pos + len(token)
        yield Span(start, src, Label(item["label"]), confidence, "cli")
    if text[src:] != masked[dst:]:
        raise ValueError("CLI output does not match input")


def _decode(
    text: str, data: dict, opts: RedactionOptions, extra: Iterable[Span] = ()
) -> RedactionResult:
    spans = list(_cli_spans(text, data))
    if opts.labels and Label.AGE in opts.labels and "," in text:
        # The model supplies the name context even when only AGE is selected.
        ages = []
        for first, last in pairwise(spans):
            if (
                first.label == Label.GIVEN_NAME
                and last.label == Label.SURNAME
                and text[first.end : last.start] == " "
                and (age := age_after_name(text, last.end))
            ):
                ages.append(Span(*age, Label.AGE))
        spans.extend(ages)
    spans.extend(extra)
    return mask(text, spans, opts)
