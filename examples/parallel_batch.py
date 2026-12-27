"""Process independent Balanced messages concurrently with Veilspan 0.2.0."""

from collections.abc import Callable, Iterable, Iterator
from concurrent.futures import ThreadPoolExecutor
from contextlib import ExitStack, contextmanager

from veilspan import Redact, RedactionResult


@contextmanager
def balanced_pool(
    workers: int = 2,
) -> Iterator[Callable[[Iterable[str]], list[RedactionResult]]]:
    """Reuse one local model per worker across batches. Call from one thread."""
    if not isinstance(workers, int) or isinstance(workers, bool) or workers < 1:
        raise ValueError("workers must be a positive integer")
    with ExitStack() as stack:
        clients = [stack.enter_context(Redact()) for _ in range(workers)]
        pool = stack.enter_context(ThreadPoolExecutor(max_workers=workers))

        def redact_many(texts: Iterable[str]) -> list[RedactionResult]:
            if isinstance(texts, (str, bytes)):
                raise TypeError("Pass a batch of messages, not a single string")
            # Send repeats to the same client so redact_many can reuse its work.
            assigned: dict[str, int] = {}
            groups: list[list[str]] = [[] for _ in clients]
            order = []
            for text in texts:
                if not isinstance(text, str):
                    raise TypeError("Each message must be a string")
                index = assigned.setdefault(text, len(assigned) % workers)
                groups[index].append(text)
                order.append(index)

            pending = [
                pool.submit(client.redact_many, group)
                for client, group in zip(clients, groups, strict=True)
                if group
            ]
            results = [iter(job.result()) for job in pending]
            return [next(results[i]) for i in order]

        yield redact_many


if __name__ == "__main__":
    messages = [
        "Email maya@example.org",
        "Call +1 202-555-0136",
        "Email maya@example.org",
    ]
    with balanced_pool() as redact_many:
        for result in redact_many(messages):
            print(result.redacted_text)
