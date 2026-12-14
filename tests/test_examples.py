from http.client import HTTPConnection
from pathlib import Path
import select
import subprocess
import sys

import pytest


@pytest.mark.parametrize("script", ["webserver.py", "forkserver.py"])
@pytest.mark.parametrize("module,name", [
    ("plain", "plain WSGI"), ("pyramid_app", "Pyramid"),
    ("flask_app", "Flask"), ("django_app", "Django"),
])
def test_hello_over_http(module, name, script):
    server = subprocess.Popen(
        [sys.executable, "-B", script, f"examples.{module}:app", "--port", "0"],
        cwd=Path(__file__).resolve().parents[1], stdout=subprocess.PIPE, text=True,
    )
    try:
        assert select.select([server.stdout], [], [], 10)[0], "Server startup timed out"
        line = server.stdout.readline()
        assert line.startswith("Serving HTTP on port "), line
        port = int(line.split()[-1])
        client = HTTPConnection("127.0.0.1", port, timeout=3)
        try:
            client.request("GET", "/hello")
            response = client.getresponse()
            assert response.status == 200
            assert response.getheader("Content-Type").startswith("text/plain")
            assert response.read() == f"Hello from {name}!\n".encode()
        finally:
            client.close()
    finally:
        server.terminate()
        server.communicate(timeout=5)
