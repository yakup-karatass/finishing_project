import socket

from simulators.ns3.messages import (
    IPCMessage,
    MessageType
)


class SocketBridge:

    MAX_MESSAGE_SIZE = 1024 * 1024

    def __init__(self, timeout_s=10):

        self.timeout_s = timeout_s

        self.server = None

        self.connection = None

        self.reader = None

    def start(self):

        self.server = socket.socket(
            socket.AF_INET,
            socket.SOCK_STREAM
        )

        self.server.bind(
            ("127.0.0.1", 0)
        )

        self.server.listen(1)

        self.server.settimeout(
            self.timeout_s
        )

        return self.server.getsockname()[1]

    def accept(self):

        if self.server is None:

            raise RuntimeError(
                "Server not started"
            )

        self.connection, address = (
            self.server.accept()
        )

        self.connection.settimeout(
            self.timeout_s
        )

        self.reader = self.connection.makefile(
            "rb"
        )

        return address

    def send(self, message: IPCMessage):

        if self.connection is None:

            raise RuntimeError(
                "No active connection"
            )

        data = message.encode()

        if len(data) > self.MAX_MESSAGE_SIZE:

            raise ValueError(
                "Message too large"
            )

        self.connection.sendall(data)

    def receive(self):

        if self.reader is None:

            raise RuntimeError(
                "No active connection"
            )

        line = self.reader.readline(
            self.MAX_MESSAGE_SIZE + 1
        )

        if not line:

            raise ConnectionError(
                "Connection closed"
            )

        if (
            len(line) > self.MAX_MESSAGE_SIZE
            or not line.endswith(b"\n")
        ):

            raise ValueError(
                "Invalid message frame"
            )

        return IPCMessage.decode(line)

    def request(self, message):

        self.send(message)

        response = self.receive()

        if response.type == MessageType.ERROR:

            raise RuntimeError(
                response.payload.get(
                    "message",
                    "Unknown IPC error"
                )
            )

        return response

    def close(self):

        if self.reader is not None:

            self.reader.close()

            self.reader = None

        if self.connection is not None:

            self.connection.close()

            self.connection = None

        if self.server is not None:

            self.server.close()

            self.server = None