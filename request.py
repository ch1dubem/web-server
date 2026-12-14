import sys
from http.client import parse_headers
from io import BytesIO
from urllib.parse import unquote_to_bytes


def parse_request_line(line):
    """Split a complete origin-form HTTP request line into WSGI text fields."""
    if len(line) > 8192 or not line.endswith(b"\r\n"):
        raise ValueError("Invalid request line")
    method, target, version = line[:-2].decode("latin-1").split(" ")
    if not method or not target.startswith("/") or version not in {"HTTP/1.0", "HTTP/1.1"}:
        raise ValueError("Expected an HTTP/1.x origin-form request")
    path, _, query = target.partition("?")
    return method, unquote_to_bytes(path.encode("latin-1")).decode("latin-1"), query, version


def read_environ(stream, server_address, *, multiprocess=False):
    """Read one HTTP request and return its application environment, or None at EOF."""
    line = stream.readline(8193)
    if not line:
        return None
    method, path, query, version = parse_request_line(line)
    words = line.rstrip(b"\r\n").decode("latin-1")
    print(words, flush=True)

    headers = parse_headers(stream)
    lengths = headers.get_all("Content-Length", [])
    if "Transfer-Encoding" in headers or len(lengths) > 1:
        raise ValueError("Unsupported body framing")
    length = lengths[0].strip() if lengths else "0"
    if not length.isascii() or not length.isdecimal() or len(length) > 10 or int(length) > 1048576:
        raise ValueError("Invalid or oversized request body")
    body = stream.read(int(length))
    if len(body) != int(length):
        raise ValueError("Incomplete request body")

    host, port = server_address
    environ = {
        "REQUEST_METHOD": method, "SCRIPT_NAME": "", "PATH_INFO": path,
        "QUERY_STRING": query, "SERVER_PROTOCOL": version,
        "SERVER_NAME": host, "SERVER_PORT": str(port),
        "wsgi.version": (1, 0), "wsgi.url_scheme": "http",
        "wsgi.input": BytesIO(body), "wsgi.errors": sys.stderr,
        "wsgi.multithread": False, "wsgi.multiprocess": multiprocess, "wsgi.run_once": False,
    }
    for name, value in headers.items():
        key = name.upper().replace("-", "_")
        if key not in {"CONTENT_TYPE", "CONTENT_LENGTH"}:
            key = "HTTP_" + key
        environ[key] = environ[key] + "," + value if key in environ else value
    return environ
