from pathlib import Path
import select
import socket
import subprocess
import sys

from webserver import handle_request


def test_request_is_logged_and_answered(capsys):
    client, server = socket.socketpair()
    with client, server:
        client.settimeout(2)
        client.sendall(b"GET /hello HTTP/1.1\r\nHost: localhost\r\n\r\n")
        handle_request(server)
        server.shutdown(socket.SHUT_WR)
        with client.makefile("rb") as stream:
            response = stream.read()

    assert "GET /hello HTTP/1.1" in capsys.readouterr().out
    assert response == b"HTTP/1.1 200 OK\r\nConnection: close\r\n\r\nHello, World!\n"


def test_disconnected_client_gets_no_response():
    client, server = socket.socketpair()
    with client, server:
        client.settimeout(2)
        client.shutdown(socket.SHUT_WR)
        handle_request(server)
        server.close()
        assert client.recv(1) == b""


def test_server_closes_each_connection_and_accepts_the_next():
    process = subprocess.Popen(
        [sys.executable, "-c", "from webserver import serve_forever; serve_forever(port=0)"],
        cwd=Path(__file__).resolve().parents[1],
        stdout=subprocess.PIPE,
        text=True,
    )
    try:
        assert select.select([process.stdout], [], [], 5)[0], "Server did not start"
        port = int(process.stdout.readline().split()[-1])
        for path in ("/hello", "/another"):
            with socket.create_connection(("127.0.0.1", port), timeout=3) as client:
                client.sendall(f"GET {path} HTTP/1.1\r\nHost: localhost\r\n\r\n".encode())
                with client.makefile("rb") as stream:
                    response = stream.read()
                assert response.startswith(b"HTTP/1.1 200 OK\r\n")
                assert response.split(b"\r\n\r\n", 1)[1] == b"Hello, World!\n"
    finally:
        process.terminate()
        process.communicate(timeout=5)
