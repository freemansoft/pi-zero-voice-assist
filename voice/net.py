# SPDX-FileCopyrightText: 2026 Joe Freeman
# SPDX-License-Identifier: MIT
"""Web connections that cope with a network where IPv6 does not work."""
import http.client
import ipaddress
import socket
import ssl

CONNECT_TIMEOUT_S = 3


def dial(host: str, port: int, timeout: float, only_nearby: bool = False) -> socket.socket:
    """Connect, trying IPv4 first and giving up quickly on dead addresses.

    Python tries every address in turn, IPv6 first, with the full timeout each.
    Google has eight, for example, so a network with broken IPv6 would stall for minutes.
    """
    found = socket.getaddrinfo(host, port, type=socket.SOCK_STREAM)
    if only_nearby and any(ipaddress.ip_address(a[4][0].split("%")[0]).is_global for a in found):
        raise OSError(f"{host} is on the internet, so its address has to start with https")
    v4 = [a for a in found if a[0] == socket.AF_INET]
    v6 = [a for a in found if a[0] == socket.AF_INET6]
    failure = OSError("no usable address")
    for family, kind, proto, _, address in v4[:2] + v6[:1]:
        sock = socket.socket(family, kind, proto)
        sock.settimeout(CONNECT_TIMEOUT_S)
        try:
            sock.connect(address)
            sock.settimeout(timeout)
            return sock
        except OSError as error:
            sock.close()
            failure = error
    raise failure


class Connection(http.client.HTTPSConnection):
    """HTTPS, to anywhere."""

    def connect(self):
        sock = dial(self.host, self.port, self.timeout)
        try:
            self.sock = ssl.create_default_context().wrap_socket(sock, server_hostname=self.host)
        except OSError:
            sock.close()
            raise


class NearbyConnection(http.client.HTTPConnection):
    """Plain HTTP, which anyone on the way can read, so only to this device or network."""

    def connect(self):
        self.sock = dial(self.host, self.port, self.timeout, only_nearby=True)
