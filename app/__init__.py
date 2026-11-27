

# force_ipv4: kuch networks par IPv6 TLS handshake toot jata hai (Edge TTS). Sirf IPv4 resolve karo.
import socket as _socket
_orig_getaddrinfo = _socket.getaddrinfo


def _ipv4_only(host, port, family=0, type=0, proto=0, flags=0):
    return _orig_getaddrinfo(host, port, _socket.AF_INET, type, proto, flags)


_socket.getaddrinfo = _ipv4_only
