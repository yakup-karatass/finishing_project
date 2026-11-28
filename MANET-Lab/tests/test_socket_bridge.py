import socket

import pytest

from simulators.ns3.socket_bridge import (
    SocketBridge
)

from simulators.ns3.messages import (
    IPCMessage,
    MessageType
)


@pytest.fixture
def connection():

    bridge = SocketBridge()

    local, remote = socket.socketpair()

    local.settimeout(2)
    remote.settimeout(2)

    bridge.connection = local

    bridge.reader = local.makefile(
        "rb"
    )

    yield bridge, remote

    bridge.close()

    remote.close()


def test_socket_receive(connection):

    bridge, remote = connection

    message = IPCMessage(

        type=MessageType.READY,

        payload={
            "simulation_time_s": 0
        }
    )

    remote.sendall(
        message.encode()
    )

    received = bridge.receive()

    assert received == message


def test_socket_send(connection):

    bridge, remote = connection

    message = IPCMessage(
        type=MessageType.STOP
    )

    bridge.send(message)

    with remote.makefile("rb") as reader:

        data = reader.readline()

    assert IPCMessage.decode(data) == message


def test_multiple_messages(connection):

    bridge, remote = connection

    first = IPCMessage(
        type=MessageType.READY
    )

    second = IPCMessage(
        type=MessageType.STATE
    )

    remote.sendall(

        first.encode()
        + second.encode()
    )

    assert bridge.receive() == first

    assert bridge.receive() == second


def test_closed_connection(connection):

    bridge, remote = connection

    remote.close()

    with pytest.raises(ConnectionError):

        bridge.receive()