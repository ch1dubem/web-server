import io

from response import send_response


class Capture:
    def __init__(self):
        self.parts = []

    def sendall(self, data):
        self.parts.append(data)


def run(app, method="GET"):
    client = Capture()
    send_response(client, {"REQUEST_METHOD": method, "wsgi.errors": io.StringIO()}, app)
    return b"".join(client.parts)


def test_lazy_response_preserves_headers_and_bytes_and_closes():
    closed = []
    def app(env, start):
        try:
            write = start("201 Created", [("Set-Cookie", "a=1"), ("Set-Cookie", "b=2")])
            write(b"one")
            yield b"\xff"
        finally:
            closed.append(True)
    assert run(app) == b"HTTP/1.1 201 Created\r\nSet-Cookie: a=1\r\nSet-Cookie: b=2\r\nConnection: close\r\n\r\none\xff"
    assert closed == [True]


def test_head_and_empty_iterable_send_headers():
    def app(env, start):
        start("200 OK", [("Content-Type", "text/plain")])
        return [b"hello"] if env["REQUEST_METHOD"] == "HEAD" else []
    for method in ("GET", "HEAD"):
        assert run(app, method).endswith(b"Content-Type: text/plain\r\nConnection: close\r\n\r\n")


def test_app_failure_before_output_returns_500():
    def app(env, start):
        raise ValueError("example application failure")
    assert run(app).startswith(b"HTTP/1.1 500 ")


def test_app_failure_after_output_closes_without_a_second_status():
    def app(env, start):
        start("200 OK", [])
        yield b"part"
        raise ValueError("example application failure")
    assert run(app) == b"HTTP/1.1 200 OK\r\nConnection: close\r\n\r\npart"
