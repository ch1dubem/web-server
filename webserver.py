import argparse
from http.client import HTTPException
from importlib import import_module
import socket

from request import read_environ
from response import send_response


def greeting(environ):
    if environ["REQUEST_METHOD"] == "HEAD":
        return b""
    return b"Hello, World!\n"


def handle_request(client, application=greeting, server_address=("127.0.0.1", 8888), *, wsgi_app=None, multiprocess=False):
    try:
        with client.makefile("rb") as stream:
            environ = read_environ(stream, server_address, multiprocess=multiprocess)
    except (ValueError, HTTPException):
        client.sendall(b"HTTP/1.1 400 Bad Request\r\nConnection: close\r\n\r\n")
        return

    if environ is not None:
        def simple_app(env, start_response):
            body = application(env)
            start_response("200 OK", [])
            return [body]

        send_response(client, environ, simple_app if wsgi_app is None else wsgi_app)


def serve_forever(host="127.0.0.1", port=8888, application=greeting, *, wsgi_app=None):
    with socket.socket(socket.AF_INET, socket.SOCK_STREAM) as listener:
        listener.setsockopt(socket.SOL_SOCKET, socket.SO_REUSEADDR, 1)
        listener.bind((host, port))
        listener.listen(1)
        print(f"Serving HTTP on port {listener.getsockname()[1]}", flush=True)
        while True:
            client, _ = listener.accept()
            with client:
                try:
                    handle_request(client, application, listener.getsockname(), wsgi_app=wsgi_app)
                except ConnectionError:
                    continue


def load_application(spec):
    module, separator, name = spec.partition(":")
    if not separator or not module or not name:
        raise ValueError("Expected module:callable")
    application = getattr(import_module(module), name)
    if not callable(application):
        raise ValueError(f"{spec} is not callable")
    return application


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument("application", nargs="?", metavar="module:callable")
    parser.add_argument("--port", type=int, default=8888)
    args = parser.parse_args()
    try:
        app = load_application(args.application) if args.application else None
    except (ValueError, AttributeError, ImportError) as error:
        parser.error(str(error))
    serve_forever(port=args.port, wsgi_app=app)


if __name__ == "__main__":
    main()
