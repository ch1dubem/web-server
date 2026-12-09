import socket

from webserver import handle_request


def exchange(request, application=None):
    client, server = socket.socketpair()
    with client, server:
        client.settimeout(2)
        client.sendall(request)
        client.shutdown(socket.SHUT_WR)
        if application is None:
            handle_request(server)
        else:
            handle_request(server, application, ("localhost", 5432))
        server.shutdown(socket.SHUT_WR)
        with client.makefile("rb") as stream:
            return stream.read()


def test_handler_passes_environment_to_application():
    def echo(environ):
        fields = [environ[key] for key in ("REQUEST_METHOD", "PATH_INFO", "QUERY_STRING", "SERVER_PORT")]
        return (" ".join(fields) + " ").encode() + environ["wsgi.input"].read()

    response = exchange(b"POST /echo?q=a HTTP/1.0\r\nContent-Length: 2\r\n\r\nok", echo)
    assert response.split(b"\r\n\r\n", 1)[1] == b"POST /echo q=a 5432 ok"


def test_head_greeting_has_no_body():
    response = exchange(b"HEAD / HTTP/1.1\r\nHost: localhost\r\n\r\n")
    assert response == b"HTTP/1.1 200 OK\r\nConnection: close\r\n\r\n"


def test_bad_request_receives_error():
    assert exchange(b"broken\r\n\r\n").startswith(b"HTTP/1.1 400 Bad Request\r\n")
