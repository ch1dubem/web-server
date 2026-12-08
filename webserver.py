import socket


RESPONSE = (
    b"HTTP/1.1 200 OK\r\n"
    b"Connection: close\r\n"
    b"\r\n"
    b"Hello, World!\n"
)


def handle_request(client):
    request = client.recv(1024)
    if not request:
        return
    print(request.decode("utf-8", errors="replace"), flush=True)
    client.sendall(RESPONSE)


def serve_forever(host="127.0.0.1", port=8888):
    with socket.socket(socket.AF_INET, socket.SOCK_STREAM) as listener:
        listener.setsockopt(socket.SOL_SOCKET, socket.SO_REUSEADDR, 1)
        listener.bind((host, port))
        listener.listen(1)
        print(f"Serving HTTP on port {listener.getsockname()[1]}", flush=True)
        while True:
            client, _ = listener.accept()
            with client:
                try:
                    handle_request(client)
                except ConnectionError:
                    continue


if __name__ == "__main__":
    serve_forever()
