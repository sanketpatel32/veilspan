"""Exercise the sample endpoints over loopback HTTP with invented data only."""

import argparse
import json
import logging
import multiprocessing
import platform
import socket
from concurrent.futures import ThreadPoolExecutor
from http.client import HTTPConnection
from importlib.metadata import version
from math import ceil
from statistics import median
from time import perf_counter

import psutil

HOST = "127.0.0.1"
PATH = "/v1/redactions"
APPS = ("fastapi", "django_asgi", "django_wsgi", "flask", "starlette")
WSGI = {"flask", "django_wsgi"}
CASES = (
    (
        "Payroll: Jo Carter, email test@example.org",
        "Payroll: [PERSON_1], email [EMAIL_1]",
    ),
    ("🚲 Call +1 202-555-0193 from 192.0.2.1", "🚲 Call [PHONE_1] from [IP_ADDRESS_1]"),
    ("Debit card: 4111 1111 1111 1112", "Debit card: [CREDIT_CARD_1]"),
    ("Replayed 27 messages.", "Replayed 27 messages."),
)
PAYLOADS = [
    (
        json.dumps({"text": text}, ensure_ascii=False).encode(),
        {"redacted_text": expected},
    )
    for text, expected in CASES
]


def serve(name, ready):
    if name.startswith("django"):
        import secrets

        from django.conf import settings
        from django.core.asgi import get_asgi_application
        from django.core.wsgi import get_wsgi_application

        # The negative checks intentionally return 4xx responses.
        logging.getLogger("django.request").setLevel(logging.ERROR)
        settings.configure(
            SECRET_KEY=secrets.token_urlsafe(),
            ROOT_URLCONF="examples.web.django_views",
            ALLOWED_HOSTS=[HOST],
            LOGGING_CONFIG=None,
        )
        app = get_wsgi_application() if name in WSGI else get_asgi_application()
    elif name == "flask":
        from examples.web.flask_app import app
    else:
        from examples.web.asgi import fastapi_app, starlette_app

        app = fastapi_app() if name == "fastapi" else starlette_app()

    if name in WSGI:
        from waitress import create_server

        # Avoid timing console I/O each time a request queues for a thread.
        logging.getLogger("waitress.queue").setLevel(logging.ERROR)
        server = create_server(app, host=HOST, port=0, threads=4)
        ready.send(int(server.effective_port))
        server.run()
        return

    import uvicorn

    config = uvicorn.Config(app, lifespan="off", access_log=False, log_level="error")
    with socket.socket() as listener:
        listener.bind((HOST, 0))
        listener.listen()
        ready.send(listener.getsockname()[1])
        uvicorn.Server(config).run(sockets=[listener])


def post(conn, body, expected, status=200, media="application/json"):
    conn.request("POST", PATH, body, {"Content-Type": media})
    response = conn.getresponse()
    data = json.loads(response.read())
    if (
        response.status != status
        or data != expected
        or response.getheader("Cache-Control") != "no-store"
    ):
        raise RuntimeError(
            f"Unexpected response. Expected status {status}, got {response.status}"
        )


def validate(port):
    conn = HTTPConnection(HOST, port, timeout=15)
    try:
        for body in (
            b'{"text":"private"',
            b'{"text":"private","text":"other"}',
            b'{"text":"private","extra":0}',
            b'{"text":42}',
            b'{"text":"\xff"}',
            b'{"text":"\\ud800"}',
        ):
            post(conn, body, {"error": "invalid_request"}, 400)
        post(conn, b"private", {"error": "invalid_request"}, 415, "text/plain")
        post(
            conn, json.dumps({"text": "a" * 8193}), {"error": "payload_too_large"}, 413
        )
        post(conn, b"x" * 16385, {"error": "invalid_request"}, 413)
    finally:
        conn.close()


def exercise(conn, indices):
    timings = []
    for i in indices:
        start = perf_counter()
        post(conn, *PAYLOADS[i % len(PAYLOADS)])
        timings.append((perf_counter() - start) * 1000)
    return timings


def cpu_seconds(process):
    times = process.cpu_times()
    return times.user + times.system


def measure(name, clients, requests, rounds):
    ctx = multiprocessing.get_context("spawn")
    reader, writer = ctx.Pipe(duplex=False)
    server = ctx.Process(target=serve, args=(name, writer))
    server.start()
    writer.close()
    connections = []
    try:
        if not reader.poll(60):
            raise TimeoutError(f"{name} did not start")
        port = reader.recv()
        process = psutil.Process(server.pid)
        validate(port)
        connections = [HTTPConnection(HOST, port, timeout=15) for _ in range(clients)]
        samples = []
        with ThreadPoolExecutor(max_workers=clients) as pool:
            for trial in range(rounds + 1):
                count = requests if trial else 8 * clients
                cpu = cpu_seconds(process)
                start = perf_counter()
                futures = [
                    pool.submit(exercise, conn, range(index, count, clients))
                    for index, conn in enumerate(connections)
                ]
                latencies = [ms for job in futures for ms in job.result()]
                seconds = perf_counter() - start
                used = cpu_seconds(process) - cpu
                if trial:
                    latencies.sort()
                    samples.append(
                        {
                            "requests_s": round(count / seconds, 1),
                            "p50_ms": round(median(latencies), 3),
                            "p95_ms": round(latencies[ceil(count * 0.95) - 1], 3),
                            "cpu_ms_request": round(1000 * used / count, 4),
                        }
                    )
        mem = process.memory_info()
        ram = "peak_wset" if hasattr(mem, "peak_wset") else "rss"
        return {
            "server": "waitress" if name in WSGI else "uvicorn",
            f"{ram}_mib": round(getattr(mem, ram) / 2**20, 2),
            "medians": {k: median(s[k] for s in samples) for k in samples[0]},
            "trials": samples,
        }
    finally:
        reader.close()
        for conn in connections:
            conn.close()
        server.terminate()
        server.join(timeout=5)
        if server.is_alive():
            server.kill()
            server.join()


def main():
    cli = argparse.ArgumentParser(description=__doc__)
    cli.add_argument("--clients", type=int, default=8)
    cli.add_argument("--requests", type=int, default=1000)
    cli.add_argument("--rounds", type=int, default=3)
    args = cli.parse_args()
    if not 1 <= args.clients <= args.requests or args.rounds < 1:
        cli.error("Use positive counts and at least one request per client")
    report = {
        "python": platform.python_version(),
        "platform": platform.system(),
        "versions": {
            name: version(name)
            for name in (
                "fastapi",
                "django",
                "flask",
                "starlette",
                "veilspan",
                "uvicorn",
                "waitress",
            )
        },
        **vars(args),
        "results": {name: measure(name, **vars(args)) for name in APPS},
    }
    print(json.dumps(report, indent=2))


if __name__ == "__main__":
    main()
