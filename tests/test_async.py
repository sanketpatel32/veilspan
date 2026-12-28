"""Exercise asyncio without a plugin, a network connection or an external runtime."""

import asyncio
import os
from contextvars import ContextVar
from threading import Event, get_ident
from unittest.mock import Mock

import pytest

from veilspan import (
    AsyncRedact,
    Label,
    Redact,
    RedactionOptions,
    async_redact_structured,
    async_redact_text,
    redact_structured,
)


def test_functions_and_batch_preserve_sync_behavior():
    async def run():
        options = RedactionOptions(custom_terms=("Secret project",), max_chars=150)
        text = "🔒 [EMAIL_1] Secret project: jo@example.org, Age: 39"
        expected = redact_structured(text, options)
        assert await async_redact_text(text, options) == expected.redacted_text
        assert await async_redact_structured(text, options) == expected
        async with AsyncRedact(backend="python", default_options=options) as client:
            assert client.cli_version is None
            assert await client.redaction(text) == expected
            first, blank, second = await client.redact_many([text, " ", text])
            assert first == second == expected and not blank
            first.items.clear()
            assert second.restore(second.redacted_text) == text
            only_email = RedactionOptions(labels={Label.EMAIL})
            assert await client.redaction(text, only_email) == redact_structured(
                text, only_email
            )
            with pytest.raises(ValueError, match="max_chars"):
                await client.redaction("a" * 151)
            with pytest.raises(TypeError, match="string"):
                await client.redact_many("abc")
            assert await client.redact_many([]) == []
        with pytest.raises(ValueError, match="high_recall"):
            await async_redact_text(text, RedactionOptions(high_recall=True))

    asyncio.run(run())


def test_concurrent_calls_do_not_share_results_or_context(monkeypatch):
    request = ContextVar("request")
    original = Redact.redaction
    main = get_ident()

    def checked(self, text, options):
        assert get_ident() != main
        assert request.get() == text
        return original(self, text, options)

    monkeypatch.setattr(Redact, "redaction", checked)

    async def run():
        async with AsyncRedact(backend="python") as client:

            async def handle(i):
                raw = f"person{i}@example.org"
                request.set(raw)
                result = await client.redaction(raw)
                assert result.redacted_text == "[EMAIL_1]"
                assert result.restore(result.redacted_text) == raw

            await asyncio.gather(*(handle(i) for i in range(100)))

    asyncio.run(run())


@pytest.mark.parametrize("async_source", [False, True])
def test_stream_is_ordered_bounded_and_stops_reading(async_source):
    async def run():
        main = get_ident()
        fetched = []

        def source():
            assert get_ident() != main
            for i in range(9):
                fetched.append(i)
                yield f"person{i}@example.org"

        async def events():
            for i in range(9):
                await asyncio.sleep(0)
                fetched.append(i)
                yield f"person{i}@example.org"

        async with AsyncRedact(backend="python") as client:
            stream = client.iter_redact(
                events() if async_source else source(), batch_size=2
            )
            assert not fetched
            for i in range(3):
                result = await anext(stream)
                assert result.restore(result.redacted_text) == f"person{i}@example.org"
                assert len(fetched) == (i // 2 + 1) * 2
            await stream.aclose()
            assert fetched == [0, 1, 2, 3]
            fetched.clear()
            results = [
                r
                async for r in client.iter_redact(
                    events() if async_source else source(), batch_size=4
                )
            ]
            assert [r.original_text for r in results] == [
                f"person{i}@example.org" for i in range(9)
            ]

    asyncio.run(run())


def test_stream_rejects_bad_inputs_and_propagates_failures():
    async def records():
        yield "one@example.org"
        raise OSError("read failed")

    async def run():
        async with AsyncRedact(backend="python") as client:
            for bad in (0, -1, True, 1.2):
                with pytest.raises((TypeError, ValueError), match="batch_size"):
                    await anext(client.iter_redact([], batch_size=bad))
            for data in ("a", b"a", [None]):
                with pytest.raises(TypeError, match="string"):
                    await anext(client.iter_redact(data))
            stream = client.iter_redact(records(), batch_size=1)
            assert (await anext(stream)).redacted_text == "[EMAIL_1]"
            with pytest.raises(OSError, match="read failed"):
                await anext(stream)
            assert [r async for r in client.iter_redact([])] == []

    asyncio.run(run())


@pytest.mark.parametrize("limit", [-1, 0.5, True, "1"])
def test_bad_queue_limit(limit):
    with pytest.raises((ValueError, TypeError), match="max_pending"):
        AsyncRedact(backend="python", max_pending=limit)


def test_zero_pending_rejects_busy_calls_then_recovers(monkeypatch):
    async def run():
        ready = asyncio.Event()
        release = Event()
        loop = asyncio.get_running_loop()
        original = Redact.redaction

        def slow(self, text, options):
            loop.call_soon_threadsafe(ready.set)
            assert release.wait(5)
            return original(self, text, options)

        monkeypatch.setattr(Redact, "redaction", slow)
        async with AsyncRedact(backend="python", max_pending=0) as client:
            active = asyncio.create_task(client.redaction("a@example.org"))
            try:
                await asyncio.wait_for(ready.wait(), 2)
                with pytest.raises(asyncio.QueueFull):
                    await client.redact_many(["not submitted"])
            finally:
                release.set()
            assert (await active).redacted_text == "[EMAIL_1]"
            assert (await client.redaction("next")).redacted_text == "next"

    asyncio.run(run())


def test_context_lifecycle_and_loop_ownership():
    async def run():
        client = AsyncRedact(backend="python")
        with pytest.raises(RuntimeError, match="async with"):
            await client.redaction("")
        async with client:
            with pytest.raises(RuntimeError, match="once"):
                await client.__aenter__()
            with pytest.raises(RuntimeError, match="different event loop"):
                await asyncio.to_thread(asyncio.run, client.redaction("a"))
        await client.aclose()
        with pytest.raises(RuntimeError, match="closed"):
            await client.redaction("a")
        with pytest.raises(RuntimeError, match="once"):
            await client.__aenter__()
        with pytest.raises(ValueError, match="backend"):
            async with AsyncRedact(backend="invalid"):
                pytest.fail("Unexpected startup")

    asyncio.run(run())


def test_cancel_and_timeout_do_not_free_the_busy_worker(monkeypatch):
    async def run():
        started = asyncio.Event()
        release = Event()
        loop = asyncio.get_running_loop()
        errors = []
        loop.set_exception_handler(lambda loop, event: errors.append(event))
        called = []
        original = Redact.redaction

        def slow(self, text, options):
            called.append(text)
            if text == "slow":
                loop.call_soon_threadsafe(started.set)
                assert release.wait(5)
                raise RuntimeError("late failure")
            return original(self, text, options)

        monkeypatch.setattr(Redact, "redaction", slow)
        async with AsyncRedact(backend="python", max_pending=1) as client:
            first = asyncio.create_task(client.redaction("slow"))
            try:
                await asyncio.wait_for(started.wait(), 2)
                first.cancel()
                with pytest.raises(asyncio.CancelledError):
                    await first
                with pytest.raises(asyncio.TimeoutError):
                    await asyncio.wait_for(client.redaction("expired"), 0.02)
                queued = asyncio.create_task(client.redaction("ok@example.org"))
                await asyncio.sleep(0)
                with pytest.raises(asyncio.QueueFull):
                    await client.redaction("overflow")
                assert not queued.done()
                assert called == ["slow"]
            finally:
                release.set()
            assert (await queued).redacted_text == "[EMAIL_1]"
            assert called == ["slow", "ok@example.org"]
        assert not errors

    asyncio.run(run())


def test_close_drains_submitted_work_and_rejects_waiters(monkeypatch):
    async def run():
        loop = asyncio.get_running_loop()
        started = asyncio.Event()
        release = Event()
        original = Redact.redaction
        closed = Mock()

        def slow(self, text, options):
            loop.call_soon_threadsafe(started.set)
            assert release.wait(5)
            assert not closed.called
            return original(self, text, options)

        monkeypatch.setattr(Redact, "redaction", slow)
        monkeypatch.setattr(Redact, "close", closed)
        async with AsyncRedact(backend="python") as client:
            active = asyncio.create_task(client.redaction("a@example.org"))
            try:
                await asyncio.wait_for(started.wait(), 2)
                waiting = asyncio.create_task(client.redaction("never"))
                closing = asyncio.create_task(client.aclose())
                await asyncio.sleep(0)
                assert not closing.done()
                closing.cancel()
                with pytest.raises(asyncio.CancelledError):
                    await closing
                with pytest.raises(RuntimeError, match="closed"):
                    await client.redaction("")
            finally:
                release.set()
            assert (await active).redacted_text == "[EMAIL_1]"
            with pytest.raises(RuntimeError, match="closed"):
                await waiting
            await client.aclose()
        closed.assert_called_once_with()

    asyncio.run(run())


def test_cancelled_startup_closes_the_created_backend(monkeypatch):
    async def run():
        loop = asyncio.get_running_loop()
        started = asyncio.Event()
        release = Event()
        actual = Redact.__init__
        closed = Mock()

        def start(self, **kwargs):
            loop.call_soon_threadsafe(started.set)
            assert release.wait(5)
            actual(self, **kwargs)

        monkeypatch.setattr(Redact, "__init__", start)
        monkeypatch.setattr(Redact, "close", closed)
        client = AsyncRedact(backend="python")
        opening = asyncio.create_task(client.__aenter__())
        try:
            await asyncio.wait_for(started.wait(), 2)
            opening.cancel()
        finally:
            release.set()
        with pytest.raises(asyncio.CancelledError):
            await opening
        closed.assert_called_once_with()

    asyncio.run(run())


@pytest.mark.skipif(not os.environ.get("VEILSPAN_LIVE"), reason="requires official CLI")
def test_async_live_model():
    async def run():
        async with AsyncRedact() as client:
            assert client.cli_version
            texts = [f"Write to person{i}@example.org." for i in range(6)]
            results = await asyncio.gather(*(client.redaction(t) for t in texts))
            for text, result in zip(texts, results, strict=True):
                assert "@" not in result.redacted_text
                assert result.restore(result.redacted_text) == text

    asyncio.run(run())


@pytest.mark.skipif(
    not os.environ.get("VEILSPAN_HIGH_RECALL"), reason="requires English analyzer"
)
def test_async_live_english_analyzer():
    async def run():
        text = "Alan Jones was born on July 20, 1981. Email aj@example.net"
        opts = RedactionOptions(high_recall=True)
        async with AsyncRedact(backend="python", default_options=opts) as client:
            result = await client.redaction(text)
            assert result.restore(result.redacted_text) == text
            assert any(i.source == "presidio" for i in result)
            assert "aj@example.net" not in result.redacted_text

    asyncio.run(run())
