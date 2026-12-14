import argparse
import os
import signal
import socket
import traceback

from webserver import handle_request, load_application


def reap_workers(signum, frame):
    """Collect every finished child covered by this SIGCHLD notification."""
    while True:
        try:
            pid, _ = os.waitpid(-1, os.WNOHANG)
        except ChildProcessError:
            return
        if pid == 0:
            return


def fork_request(listener, client, wsgi_app=None):
    """Give a connected socket to a new child and release the parent's copy."""
    address = listener.getsockname()
    try:
        pid = os.fork()
    except OSError:
        client.close()
        raise

    if pid:
        client.close()
        return

    exit_code = 0
    try:
        signal.signal(signal.SIGCHLD, signal.SIG_DFL)
        listener.close()
        with client:
            handle_request(client, server_address=address, wsgi_app=wsgi_app, multiprocess=True)
    except ConnectionError:
        pass
    except Exception:
        traceback.print_exc()
        exit_code = 1
    finally:
        os._exit(exit_code)


def serve_forever(host="127.0.0.1", port=8888, *, wsgi_app=None):
    with socket.socket(socket.AF_INET, socket.SOCK_STREAM) as listener:
        listener.setsockopt(socket.SOL_SOCKET, socket.SO_REUSEADDR, 1)
        listener.bind((host, port))
        listener.listen(5)
        print(f"Serving HTTP on port {listener.getsockname()[1]}", flush=True)
        previous = signal.signal(signal.SIGCHLD, reap_workers)
        try:
            while True:
                client, _ = listener.accept()
                fork_request(listener, client, wsgi_app)
        finally:
            signal.signal(signal.SIGCHLD, previous)


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument("application", nargs="?", metavar="module:callable")
    parser.add_argument("--port", type=int, default=8888)
    args = parser.parse_args()
    if not hasattr(os, "fork"):
        parser.error("This server requires Unix fork support")
    try:
        app = load_application(args.application) if args.application else None
    except (ValueError, AttributeError, ImportError) as error:
        parser.error(str(error))
    serve_forever(port=args.port, wsgi_app=app)


if __name__ == "__main__":
    main()
