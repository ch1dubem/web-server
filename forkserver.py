import argparse
import os
import socket
import traceback

from webserver import handle_request


def fork_request(listener, client):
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
        listener.close()
        with client:
            handle_request(client, server_address=address)
    except ConnectionError:
        pass
    except Exception:
        traceback.print_exc()
        exit_code = 1
    finally:
        os._exit(exit_code)


def serve_forever(host="127.0.0.1", port=8888):
    with socket.socket(socket.AF_INET, socket.SOCK_STREAM) as listener:
        listener.setsockopt(socket.SOL_SOCKET, socket.SO_REUSEADDR, 1)
        listener.bind((host, port))
        listener.listen(5)
        print(f"Serving HTTP on port {listener.getsockname()[1]}", flush=True)
        while True:
            client, _ = listener.accept()
            fork_request(listener, client)


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument("--port", type=int, default=8888)
    args = parser.parse_args()
    if not hasattr(os, "fork"):
        parser.error("This server requires Unix fork support")
    serve_forever(port=args.port)


if __name__ == "__main__":
    main()
