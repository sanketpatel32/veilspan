"""Keep the unmodified Desert Ant CLI warm over its local MCP stdio interface."""

from __future__ import annotations

import json
import os
import shutil
import subprocess
from collections import Counter
from concurrent.futures import ThreadPoolExecutor, TimeoutError
from threading import Lock
from typing import Any

from .models import Label, RedactionItem, RedactionOptions, RedactionResult


class Redact:
    """One local CLI process. Use as a context manager or call close() when done."""

    def __init__(
        self,
        *,
        executable: str | None = None,
        timeout: float = 120,
        default_options: RedactionOptions | None = None,
    ):
        if timeout <= 0:
            raise ValueError("timeout must be positive")
        path = executable or os.environ.get("VEILSPAN_CLI") or shutil.which("desertant")
        if not path:
            raise FileNotFoundError(
                "Install the official Desert Ant CLI from https://github.com/Desert-Ant-Labs/desert-ant-cli "
                "and put desertant on PATH or set VEILSPAN_CLI to its full path."
            )
        self.timeout = timeout
        self.default_options = default_options or RedactionOptions()
        self._lock = Lock()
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
                    "clientInfo": {"name": "veilspan", "version": "0.1.0"},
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
        return cls(**kwargs)

    def __enter__(self) -> Redact:  # noqa: PYI034 - Python 3.10 lacks typing.Self
        return self

    def __exit__(self, *args: object) -> None:
        self.close()

    def close(self) -> None:
        with self._lock:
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
        stream = self._process.stdin
        assert stream is not None
        stream.write(json.dumps({"jsonrpc": "2.0", **message}).encode() + b"\n")
        stream.flush()

    def _exchange(self, method: str, params: dict) -> dict:
        self._id += 1
        self._send({"method": method, "params": params, "id": self._id})
        stream = self._process.stdout
        assert stream is not None
        for line in stream:
            response = json.loads(line)
            if "id" not in response:  # Notification, not the response to our call.
                continue
            if response["id"] != self._id or "error" in response:
                break
            result = response["result"]
            if result.get("isError"):
                break
            return result
        # CLI diagnostics may contain the input, so never forward them to logs.
        raise RuntimeError(
            "Redaction CLI failed. Check desertant doctor, model access and licensing."
        )

    def _request(self, method: str, params: dict) -> dict:
        with self._lock:
            if self._process.poll() is not None:
                raise RuntimeError("Redaction CLI is closed")
            future = self._worker.submit(self._exchange, method, params)
            try:
                return future.result(timeout=self.timeout)
            except TimeoutError:
                self._process.kill()
                self._process.wait()
                raise TimeoutError("Redaction CLI timed out and was stopped") from None

    def redaction(
        self, text: str, options: RedactionOptions | None = None
    ) -> RedactionResult:
        """Mask selected detections, retaining Python character offsets and a restore map."""
        if not isinstance(text, str):
            raise TypeError("text must be a string")
        opts = options or self.default_options
        if not text.strip() or not opts.labels:
            return RedactionResult(text, text)
        result = self._request(
            "tools/call",
            {
                "name": "desertant_redact",
                "arguments": {"text": text, "min-confidence": opts.minimum_confidence},
            },
        )
        return _decode(text, result["structuredContent"], opts)


def _decode(text: str, data: dict, opts: RedactionOptions) -> RedactionResult:
    # The CLI reports replacements without offsets. Align both strings, refusing
    # a mismatched response instead of guessing where a repeated value belongs.
    masked = data["redacted"]
    src = dst = 0
    parts: list[str] = []
    items: list[RedactionItem] = []
    counts: Counter[Label] = Counter()
    seen: dict[tuple[Label, str], str] = {}
    for item in data["items"]:
        token, value = item["placeholder"], item["original"]
        if not token or not value:
            raise ValueError("Empty CLI replacement")
        pos = masked.find(token, dst)
        while pos != -1:
            start = src + pos - dst
            if text.startswith(value, start) and text[src:start] == masked[dst:pos]:
                break
            pos = masked.find(token, pos + 1)
        else:
            raise ValueError("CLI replacement does not match input")
        parts.append(text[src:start])
        src, dst = start + len(value), pos + len(token)
        label = Label(item["label"])
        if label not in opts.labels:
            parts.append(value)
            continue
        key = (label, value)
        if not opts.consistent_placeholders or key not in seen:
            while True:
                counts[label] += 1
                placeholder = f"[{label.value}_{counts[label]}]"
                if placeholder not in text:
                    break
            seen[key] = placeholder
        parts.append(seen[key])
        items.append(
            RedactionItem(label, value, seen[key], item["confidence"], start, src)
        )
    if text[src:] != masked[dst:]:
        raise ValueError("CLI output does not match input")
    parts.append(text[src:])
    return RedactionResult(text, "".join(parts), items)
