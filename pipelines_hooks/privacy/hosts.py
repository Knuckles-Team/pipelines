"""RFC-reserved documentation hosts, and internal hostnames that are not reserved.

RFC 2606/6761 documentation domains, RFC 5737/3927/3849 reserved address
blocks and localhost can never resolve to (or disclose) a real host, so a
fixture built on one of these is provably synthetic.
"""

from __future__ import annotations

import ipaddress
import re

_DOCUMENTATION_TLDS = frozenset({"test", "example", "invalid", "localhost"})
_EXAMPLE_DOMAINS = frozenset({"example.com", "example.net", "example.org"})
_IPV4_RESERVED = tuple(
    ipaddress.ip_network(cidr)
    for cidr in ("127.0.0.0/8", "0.0.0.0/32", "192.0.2.0/24", "198.51.100.0/24", "203.0.113.0/24", "169.254.0.0/16")
)
_IPV6_RESERVED = tuple(ipaddress.ip_network(cidr) for cidr in ("fe80::/10", "2001:db8::/32"))
_LABEL = r"[A-Za-z0-9](?:[A-Za-z0-9-]*[A-Za-z0-9])?"
_INTERNAL_DOMAINS = ("arpa", "internal", "corp", "lan")
_CLUSTER_DOMAIN = ".".join(("svc", "cluster", "local"))
BARE_INTERNAL_HOSTNAME_RE = re.compile(
    rf"(?<![A-Za-z0-9_.-])(?:(?:{_LABEL}\.)+(?:{'|'.join(_INTERNAL_DOMAINS)})|(?:{_LABEL}\.)*{re.escape(_CLUSTER_DOMAIN)})(?![A-Za-z0-9_.-])(?!\()"
)


def _is_reserved_address(candidate: str) -> bool:
    try:
        address = ipaddress.ip_address(candidate)
    except ValueError:
        return False
    networks = _IPV6_RESERVED if address.version == 6 else _IPV4_RESERVED
    return any(address in network for network in networks)


def _is_reserved_name(candidate: str) -> bool:
    labels = candidate.split(".")
    return (
        candidate == "localhost"
        or candidate.endswith(".localhost")
        # Docker's own universal convention; a fixed literal, not a suffix rule.
        or candidate == "host.docker.internal"
        or candidate in _EXAMPLE_DOMAINS
        or any(candidate.endswith(f".{domain}") for domain in _EXAMPLE_DOMAINS)
        # The fleet's fixture convention: the LEADING label names the fake host.
        or labels[0] == "example"
        or labels[0].startswith("example-")
        or labels[-1] in _DOCUMENTATION_TLDS
    )


def is_reserved_hostname(host: str) -> bool:
    """Whether a hostname or address is reserved for documentation."""
    candidate = host.strip().rstrip(".").casefold()
    return bool(candidate) and (_is_reserved_name(candidate) or _is_reserved_address(candidate))


#: Every match of the pattern above holds one of these; both are made from the same names.
_INTERNAL_ENDINGS = (*(f".{domain}" for domain in _INTERNAL_DOMAINS), _CLUSTER_DOMAIN)


def may_hold_internal_name(line: str) -> bool:
    """The quick look before the pattern: false only when no match is possible."""
    return any(ending in line for ending in _INTERNAL_ENDINGS)


def internal_endpoint_in_line(line: str) -> bool:
    """Whether a line contains a non-reserved internal-hostname literal."""
    if not may_hold_internal_name(line):
        return False
    return any(not is_reserved_hostname(m.group(0)) for m in BARE_INTERNAL_HOSTNAME_RE.finditer(line))
