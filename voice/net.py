# SPDX-FileCopyrightText: 2026 Joe Freeman
# SPDX-License-Identifier: MIT
"""Web connections that cope with a network where IPv6 does not work."""
import http.client
import socket
import ssl

CONNECT_TIMEOUT_S = 3


class Connection(http.client.HTTPSConnection):
    """HTTPS that tries IPv4 first and gives up quickly on dead addresses.

    Python tries every address in turn, IPv6 first, with the full timeout each.
    Google has eight, for example, so a network with broken IPv6 would stall for minutes.
    """

    def connect(self):
        found = socket.getaddrinfo(self.host, self.port, type=socket.SOCK_STREAM)
        v4 = [a for a in found if a[0] == socket.AF_INET]
        v6 = [a for a in found if a[0] == socket.AF_INET6]
        failure = OSError("no usable address")
        for family, kind, proto, _, address in v4[:2] + v6[:1]:
            sock = socket.socket(family, kind, proto)
            sock.settimeout(CONNECT_TIMEOUT_S)
            try:
                sock.connect(address)
                sock.settimeout(self.timeout)
                self.sock = ssl.create_default_context().wrap_socket(sock, server_hostname=self.host)
                return
            except OSError as error:
                sock.close()
                failure = error
        raise failure
