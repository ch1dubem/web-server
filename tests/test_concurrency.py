from contextlib import contextmanager
from pathlib import Path
import os
import select
import signal
import socket
import subprocess
import sys
import time
from http.client import HTTPConnection

import pytest


ROOT = Path(__file__).resolve().parents[1]


def receive_all(client):
    parts = []
    while True:
        part = client.recv(4096)
        if not part:
            return b"".join(parts)
        parts.append(part)


@contextmanager
def running(script, *args):
    process = subprocess.Popen(
        [sys.executable, "-B", script, *args, "--port", "0"],
        cwd=ROOT, stdout=subprocess.PIPE, text=True, start_new_session=True,
    )
    try:
        assert select.select([process.stdout], [], [], 5)[0], "Startup timed out"
        line = process.stdout.readline()
        assert line.startswith("Serving HTTP on port "), line
        yield process, int(line.split()[-1])
    finally:
        # The process group contains only this test server and its workers.
        try:
            os.killpg(process.pid, signal.SIGTERM)
        except ProcessLookupError:
            pass
        process.communicate(timeout=5)


def test_sequential_server_waits_for_slow_request():
    with running("webserver.py") as (process, port):
        with socket.create_connection(("127.0.0.1", port), timeout=3) as slow:
            slow.sendall(b"GET /slow HTTP/1.1\r\n")
            assert select.select([process.stdout], [], [], 3)[0]
            assert process.stdout.readline().strip() == "GET /slow HTTP/1.1"
            with socket.create_connection(("127.0.0.1", port), timeout=3) as fast:
                fast.sendall(b"GET /fast HTTP/1.1\r\nHost: localhost\r\n\r\n")
                assert not select.select([fast], [], [], 0.15)[0]
                slow.sendall(b"Host: localhost\r\n\r\n")
                assert receive_all(slow).endswith(b"Hello, World!\n")
                assert receive_all(fast).endswith(b"Hello, World!\n")


@pytest.mark.skipif(not hasattr(os, "fork"), reason="Unix fork required")
def test_forked_server_finishes_other_clients_while_first_waits():
    with running("forkserver.py") as (process, port):
        with socket.create_connection(("127.0.0.1", port), timeout=3) as slow:
            slow.sendall(b"GET /slow HTTP/1.1\r\n")
            assert select.select([process.stdout], [], [], 3)[0]
            assert process.stdout.readline().strip() == "GET /slow HTTP/1.1"
            for _ in range(3):
                with socket.create_connection(("127.0.0.1", port), timeout=3) as fast:
                    fast.sendall(b"GET /fast HTTP/1.1\r\nHost: localhost\r\n\r\n")
                    assert receive_all(fast) == (
                        b"HTTP/1.1 200 OK\r\nConnection: close\r\n\r\nHello, World!\n"
                    )
            # The first client is still withholding the header terminator.
            assert not select.select([slow], [], [], 0)[0]
            slow.sendall(b"Host: localhost\r\n\r\n")
            assert receive_all(slow).endswith(b"Hello, World!\n")


@pytest.mark.skipif(not hasattr(os, "fork"), reason="Unix fork required")
def test_wsgi_workers_are_reaped_while_listener_is_idle(tmp_path, monkeypatch):
    (tmp_path / "worker_info.py").write_text(
        "import os\n"
        "def app(env, start_response):\n"
        "    start_response('200 OK', [('Content-Type', 'text/plain')])\n"
        "    return [f\"{os.getpid()} {env['wsgi.multiprocess']}\".encode()]\n"
    )
    monkeypatch.setenv("PYTHONPATH", str(tmp_path))
    with running("forkserver.py", "worker_info:app") as (parent, port):
        workers = set()
        for _ in range(6):
            client = HTTPConnection("127.0.0.1", port, timeout=3)
            try:
                client.request("GET", "/")
                response = client.getresponse()
                assert response.status == 200
                pid, flag = response.read().split()
                assert flag == b"True" and int(pid) != parent.pid
                workers.add(int(pid))
            finally:
                client.close()
        assert len(workers) == 6

        deadline = time.monotonic() + 3
        while workers and time.monotonic() < deadline:
            for pid in workers.copy():
                try:
                    os.kill(pid, 0)
                except ProcessLookupError:
                    workers.remove(pid)
            if workers:
                time.sleep(0.01)
        assert not workers
        assert parent.poll() is None
