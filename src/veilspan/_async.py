"""Asyncio adapters for the same rules, results and model protocol as Redact."""

from __future__ import annotations

import asyncio
from collections.abc import AsyncIterable, AsyncIterator, Callable, Iterable
from contextvars import copy_context
from functools import partial
from itertools import islice
from typing import Literal, ParamSpec, TypeVar

from ._rules import redact_structured, redact_text
from .client import Redact, _check_batch_size
from .models import RedactionOptions, RedactionResult

_P = ParamSpec("_P")
_T = TypeVar("_T")


def _discard(future: asyncio.Future) -> None:
    if not future.cancelled():
        future.exception()


async def _wait(job: asyncio.Future[_T]) -> _T:
    # Cancelling wait leaves the worker alive. On Python 3.14 shield() can
    # forward a late exception (possibly containing input) to the loop logger.
    try:
        await asyncio.wait((job,))
    except asyncio.CancelledError:
        job.add_done_callback(_discard)
        raise
    return job.result()


async def async_redact_text(text: str, options: RedactionOptions | None = None) -> str:
    """Run the local text-only rules in the event loop's worker pool."""
    return await asyncio.to_thread(redact_text, text, options)


async def async_redact_structured(
    text: str, options: RedactionOptions | None = None
) -> RedactionResult:
    """Run the reversible local rules in the event loop's worker pool."""
    return await asyncio.to_thread(redact_structured, text, options)


class AsyncRedact:
    """Use one Redact client inside an async context manager on one event loop.

    Calls wait asynchronously for the worker slot. With max_pending set, new
    calls beyond that waiting limit raise asyncio.QueueFull before submission.
    Cancelling a caller cannot interrupt a thread or discard an unread CLI reply.
    """

    def __init__(
        self,
        *,
        backend: Literal["desertant", "python"] = "desertant",
        executable: str | None = None,
        timeout: float = 120,
        default_options: RedactionOptions | None = None,
        max_pending: int | None = None,
    ) -> None:
        if max_pending is not None:
            if type(max_pending) is not int:
                raise TypeError("max_pending must be an integer")
            if max_pending < 0:
                raise ValueError("max_pending must be nonnegative")
        self._factory = partial(
            Redact,
            backend=backend,
            executable=executable,
            timeout=timeout,
            default_options=default_options,
        )
        self._limit = max_pending
        self._waiting = 0
        self._gate = asyncio.Lock()
        self._loop: asyncio.AbstractEventLoop | None = None
        self._client: Redact | None = None
        self._closing: asyncio.Task[None] | None = None

    def _start(self) -> None:
        # Publish the handle even if the caller is cancelled during startup.
        self._client = self._factory()

    async def __aenter__(self) -> AsyncRedact:  # noqa: PYI034 - Python 3.10 lacks Self
        if self._loop is not None or self._closing is not None:
            raise RuntimeError("An AsyncRedact context can only be entered once")
        self._loop = asyncio.get_running_loop()
        try:
            await self._run(self._start)
            self._require_client()
        except BaseException:
            await self.aclose()
            raise
        return self

    async def __aexit__(self, *args: object) -> None:
        await self.aclose()

    def _require_client(self) -> Redact:
        if self._closing is not None:
            raise RuntimeError("Redaction client is closed")
        if self._client is None:
            raise RuntimeError("Use AsyncRedact inside 'async with'")
        if self._loop is not asyncio.get_running_loop():
            raise RuntimeError("AsyncRedact belongs to a different event loop")
        return self._client

    @property
    def cli_version(self) -> str | None:
        """Report the model CLI version while the client is open."""
        return self._require_client().cli_version

    async def _run(
        self, call: Callable[_P, _T], *args: _P.args, **kwargs: _P.kwargs
    ) -> _T:
        loop = self._loop
        assert loop is not None
        if (
            self._limit is not None
            and self._waiting >= self._limit
            and (self._gate.locked() or self._waiting)
        ):
            raise asyncio.QueueFull
        self._waiting += 1
        try:
            await self._gate.acquire()
        finally:
            self._waiting -= 1
        try:
            if self._closing is not None:
                raise RuntimeError("Redaction client is closed")
            job = loop.run_in_executor(
                None, copy_context().run, partial(call, *args, **kwargs)
            )
        except BaseException:
            self._gate.release()
            raise
        # Only actual completion releases the slot, even after cancellation.
        job.add_done_callback(lambda _: self._gate.release())
        return await _wait(job)

    async def _finish(self) -> None:
        async with self._gate:
            if self._client is not None:
                await asyncio.to_thread(self._client.close)
                self._client = None

    async def aclose(self) -> None:
        """Reject new work, drain an active call and close the underlying client."""
        loop = asyncio.get_running_loop()
        if self._loop is not None and self._loop is not loop:
            raise RuntimeError("AsyncRedact belongs to a different event loop")
        if self._closing is None:
            self._closing = loop.create_task(self._finish())
        await _wait(self._closing)

    async def redaction(
        self, text: str, options: RedactionOptions | None = None
    ) -> RedactionResult:
        """Return one reversible result using the selected backend."""
        return await self._run(self._require_client().redaction, text, options)

    async def redact_many(
        self, texts: Iterable[str], options: RedactionOptions | None = None
    ) -> list[RedactionResult]:
        """Process a finite synchronous iterable as one batch in a worker."""
        return await self._run(self._require_client().redact_many, texts, options)

    async def iter_redact(
        self,
        texts: Iterable[str] | AsyncIterable[str],
        options: RedactionOptions | None = None,
        *,
        batch_size: int = 100,
    ) -> AsyncIterator[RedactionResult]:
        """Pull one batch at a time. The caller owns and closes the input stream."""
        client = self._require_client()
        _check_batch_size(batch_size)
        if isinstance(texts, (str, bytes)):
            raise TypeError("texts must be an iterable of strings, not a single string")
        if isinstance(texts, AsyncIterable):
            source = aiter(texts)

            async def read_batch() -> list[RedactionResult]:
                batch = []
                for _ in range(batch_size):
                    try:
                        text = await anext(source)
                    except StopAsyncIteration:
                        break
                    if not isinstance(text, str):
                        raise TypeError("every input must be a string")
                    batch.append(text)
                return await self.redact_many(batch, options) if batch else []
        else:
            # File reads and user-supplied synchronous iterators may block.
            records = await self._run(iter, texts)

            def next_batch() -> list[RedactionResult]:
                return client.redact_many(islice(records, batch_size), options)

            async def read_batch() -> list[RedactionResult]:
                return await self._run(next_batch)

        while True:
            self._require_client()
            results = await read_batch()
            if not results:
                return
            for result in results:
                yield result
            if len(results) < batch_size:
                return
            del results, result
