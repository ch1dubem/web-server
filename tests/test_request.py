import io
import sys

import pytest

from request import parse_request_line, read_environ


def test_request_line_separates_path_and_raw_query():
    fields = parse_request_line(b"GET /a%3Fb/caf%C3%A9?q=x+y HTTP/1.1\r\n")
    method, path, query, version = fields
    assert (method, query, version) == ("GET", "q=x+y", "HTTP/1.1")
    assert path.encode("latin-1") == "/a?b/café".encode()


def test_request_line_without_query():
    assert parse_request_line(b"HEAD / HTTP/1.0\r\n") == ("HEAD", "/", "", "HTTP/1.0")


@pytest.mark.parametrize("line", [
    b"GET /missing-version\r\n", b"GET relative HTTP/1.1\r\n",
    b"GET / HTTP/1.1", b"GET / HTTP/2\r\n",
])
def test_incomplete_or_unsupported_line(line):
    with pytest.raises(ValueError):
        parse_request_line(line)


def test_environment_contains_request_metadata_and_binary_body():
    stream = io.BytesIO(b"POST /echo?a=1 HTTP/1.1\r\nHost: example.test\r\n"
                        b"Content-Type: application/octet-stream\r\nContent-Length: 2\r\n\r\n\xffx")
    env = read_environ(stream, ("127.0.0.1", 4321))
    assert (env["REQUEST_METHOD"], env["PATH_INFO"], env["QUERY_STRING"]) == ("POST", "/echo", "a=1")
    assert (env["SERVER_NAME"], env["SERVER_PORT"], env["SERVER_PROTOCOL"]) == ("127.0.0.1", "4321", "HTTP/1.1")
    assert (env["HTTP_HOST"], env["CONTENT_TYPE"], env["CONTENT_LENGTH"]) == ("example.test", "application/octet-stream", "2")
    assert env["wsgi.input"].read() == b"\xffx"
    assert env["wsgi.version"] == (1, 0) and env["wsgi.url_scheme"] == "http"
    assert env["wsgi.errors"] is sys.stderr
    assert env["SCRIPT_NAME"] == ""
    assert all(env[key] is False for key in ("wsgi.multithread", "wsgi.multiprocess", "wsgi.run_once"))


@pytest.mark.parametrize("header,body", [
    (b"Content-Length: 2", b"a"), (b"Content-Length: -1", b""),
    (b"Content-Length: 1048577", b""),
    (b"Content-Length: 0\r\nContent-Length: 1", b""),
    (b"Transfer-Encoding: chunked", b""),
])
def test_unsupported_body_or_length(header, body):
    request = io.BytesIO(b"POST / HTTP/1.1\r\n" + header + b"\r\n\r\n" + body)
    with pytest.raises(ValueError):
        read_environ(request, ("localhost", 8888))
