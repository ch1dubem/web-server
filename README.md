# Web Server

## Description of the Project

I built a Python HTTP server to follow a request from a TCP socket into a web application and back. The sequential server handles one connection at a time. The Unix version forks a worker for each connection, so one client can finish while another is still sending its request. The parent collects workers as they exit.

Both servers can load a WSGI application by name. The application receives the request method, path, query, headers and body stream, then supplies the status, headers and response bytes.

## User Stories

- As a developer, I can run the same application on either server and choose a port from the command line.
- As a learner, I can send requests with curl and see which parts of the response come from the application.
- As a developer, I can run the concurrency tests to see when a second client gets its response and when the worker processes exit.

## Setup

### Prerequisites

Use Python 3.10 or later on macOS or Linux for the forked server and the full test suite.

```sh
python3 -m venv .venv
source .venv/bin/activate
python -m pip install -r requirements.txt
```

### Running the Examples

From the project directory, start the forked server with the Flask example.

```sh
python forkserver.py examples.flask_app:app --port 8888
```

In another terminal, run the request below. Stop the server with Ctrl-C when finished.

```sh
curl -i http://127.0.0.1:8888/hello
```

Use `webserver.py` for sequential handling. Either script serves a built-in greeting when invoked without an application argument. Both bind to localhost by default.

| Example | Application argument |
|---|---|
| Plain WSGI | `examples.plain:app` |
| Pyramid | `examples.pyramid_app:app` |
| Flask | `examples.flask_app:app` |
| Django | `examples.django_app:app` |

### Running the Tests

```sh
python -m pytest -q
```

## Technologies Used

Python sockets, Unix processes and signals, WSGI, Pyramid, Flask, Django and pytest.

## Demo

Requesting `/hello` from the Flask example returns HTTP 200 and the following body.

```text
Hello from Flask!
```

The server closes each connection after its response. It accepts HTTP/1.0 and HTTP/1.1 origin-form requests with a body of up to one MiB and a single Content-Length. The tests cover binary bodies, HEAD responses, application errors and worker cleanup.

## Future Work

- Add a limit on the number of active workers.
- Add a configurable timeout for reading a request.

## Resources

- [TCP connections and HTTP requests](https://ruslanspivak.com/lsbaws-part1/)
- [Running WSGI applications](https://ruslanspivak.com/lsbaws-part2/)
- [Concurrent clients and worker cleanup](https://ruslanspivak.com/lsbaws-part3/)

## Thanks

Thanks to Ruslan Spivak for the *Let’s Build A Web Server* series.
