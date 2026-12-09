import http.client
import ipaddress
import socket
import ssl


class ProbeError(Exception):
    pass


def public_address(host: str) -> str:
    try:
        records = socket.getaddrinfo(host, 443, type=socket.SOCK_STREAM)
        addresses = [ipaddress.ip_address(record[4][0]) for record in records]
    except (OSError, ValueError):
        raise ProbeError("Der freigegebene Host konnte nicht aufgelöst werden.") from None
    if not addresses or any(not address.is_global or address.is_multicast for address in addresses):
        raise ProbeError("Für die Quelle wird eine öffentliche HTTPS-Adresse benötigt.")
    return str(addresses[0])


class PinnedHTTPS(http.client.HTTPSConnection):
    def __init__(self, host: str, address: str):
        super().__init__(host, timeout=5)
        self.address = address

    def connect(self):
        # Connect to the checked address, and validate TLS for the original hostname.
        connection = socket.create_connection((self.address, 443), self.timeout)
        try:
            self.sock = ssl.create_default_context().wrap_socket(connection, server_hostname=self.host)
        except Exception:
            connection.close()
            raise
