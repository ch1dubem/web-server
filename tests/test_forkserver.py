from unittest.mock import Mock

import pytest

import forkserver


class ChildExit(BaseException):
    pass


@pytest.fixture
def sockets():
    listener = Mock()
    listener.getsockname.return_value = ("127.0.0.1", 1234)
    client = Mock()
    client.__enter__ = Mock(return_value=client)
    def close_client(*args):
        client.close()
        return False
    client.__exit__ = Mock(side_effect=close_client)
    return listener, client


def test_parent_releases_client_and_keeps_listener(monkeypatch, sockets):
    listener, client = sockets
    monkeypatch.setattr(forkserver.os, "fork", lambda: 123)
    handler = Mock()
    monkeypatch.setattr(forkserver, "handle_request", handler)
    forkserver.fork_request(listener, client)
    client.close.assert_called_once()
    listener.close.assert_not_called()
    handler.assert_not_called()


@pytest.mark.parametrize("failure,status", [(None, 0), (ConnectionResetError(), 0), (ValueError("worker failed"), 1)])
def test_child_closes_listener_and_client_before_exit(monkeypatch, sockets, failure, status):
    listener, client = sockets
    monkeypatch.setattr(forkserver.os, "fork", lambda: 0)

    def handler(connected, server_address):
        listener.close.assert_called_once()
        assert connected is client and server_address == ("127.0.0.1", 1234)
        if failure:
            raise failure

    def exit_child(code):
        assert code == status
        client.close.assert_called_once()
        raise ChildExit

    monkeypatch.setattr(forkserver, "handle_request", handler)
    monkeypatch.setattr(forkserver.os, "_exit", exit_child)
    with pytest.raises(ChildExit):
        forkserver.fork_request(listener, client)


def test_failed_fork_releases_client(monkeypatch, sockets):
    listener, client = sockets
    def fail():
        raise OSError("fork failed")
    monkeypatch.setattr(forkserver.os, "fork", fail)
    with pytest.raises(OSError, match="fork failed"):
        forkserver.fork_request(listener, client)
    client.close.assert_called_once()
    listener.close.assert_not_called()
