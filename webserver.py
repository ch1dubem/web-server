from http.client import HTTPException
import socket

from request import read_environ


OK_HEADERS = (
    b"HTTP/1.1 200 OK\r\n"
    b"Connection: close\r\n"
    b"\r\n"
)


def greeting(environ):
    if environ["REQUEST_METHOD"] == "HEAD":
        return b""
    return b"Hello, World!\n"


def handle_request(client, application=greeting, server_address=("127.0.0.1", 8888)):
    try:
        with client.makefile("rb") as stream:
            environ = read_environ(stream, server_address)
    except (ValueError, HTTPException):
        client.sendall(b"HTTP/1.1 400 Bad Request\r\nConnection: close\r\n\r\n")
        return

    if environ is not None:
        body = application(environ)
        client.sendall(OK_HEADERS + body)


def serve_forever(host="127.0.0.1", port=8888, application=greeting):
    with socket.socket(socket.AF_INET, socket.SOCK_STREAM) as listener:
        listener.setsockopt(socket.SOL_SOCKET, socket.SO_REUSEADDR, 1)
        listener.bind((host, port))
        listener.listen(1)
        print(f"Serving HTTP on port {listener.getsockname()[1]}", flush=True)
        while True:
            client, _ = listener.accept()
            with client:
                try:
                    handle_request(client, application, listener.getsockname())
                except ConnectionError:
                    continue


if __name__ == "__main__":
    serve_forever()
