import re
import traceback
from wsgiref.util import is_hop_by_hop


def send_response(client, environ, application):
    """Send one application's status, headers and iterable of body bytes."""
    pending = None
    sent = False
    body_allowed = False

    def start_response(status, headers, exc_info=None):
        nonlocal pending, body_allowed
        if exc_info and sent:
            raise exc_info[1].with_traceback(exc_info[2])
        if pending is not None and not exc_info:
            raise RuntimeError("Response already started")
        if not re.fullmatch(r"[1-5][0-9]{2} [^\r\n]+", status):
            raise ValueError("Invalid response status")
        lines = [f"HTTP/1.1 {status}"]
        for name, value in headers:
            if not re.fullmatch(r"[!#$%&'*+.^_`|~0-9A-Za-z-]+", name) or is_hop_by_hop(name):
                raise ValueError("Invalid application header name")
            if "\r" in value or "\n" in value:
                raise ValueError("Invalid application header value")
            lines.append(f"{name}: {value}")
        lines.extend(["Connection: close", "", ""])
        pending = "\r\n".join(lines).encode("latin-1")
        code = int(status[:3])
        body_allowed = environ["REQUEST_METHOD"] != "HEAD" and code >= 200 and code not in (204, 205, 304)
        return write

    def write(data):
        nonlocal sent
        if pending is None:
            raise RuntimeError("Application omitted start_response")
        if not isinstance(data, bytes):
            raise TypeError("WSGI response body must contain bytes")
        if not sent:
            sent = True
            client.sendall(pending)
        if body_allowed and data:
            client.sendall(data)

    try:
        result = application(environ, start_response)
        try:
            for chunk in result:
                if chunk != b"":
                    write(chunk)
            if not sent:
                write(b"")
        finally:
            if hasattr(result, "close"):
                result.close()
    except ConnectionError:
        raise
    except Exception:
        traceback.print_exc(file=environ["wsgi.errors"])
        if not sent:
            client.sendall(b"HTTP/1.1 500 Internal Server Error\r\nConnection: close\r\n\r\n")
