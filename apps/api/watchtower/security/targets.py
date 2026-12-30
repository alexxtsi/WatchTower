"""Destination policy shared by configuration and execution. No DNS result is cached."""
from dataclasses import dataclass
from ipaddress import ip_address, ip_network
import re
import socket
from typing import Protocol
from urllib.parse import urlsplit


class TargetNotAllowedError(ValueError):
    def __init__(self, message="Monitoring target is not allowed", code="blocked_target"):
        super().__init__(message)
        self.code = code


@dataclass(frozen=True)
class Origin:
    protocol: str
    host: str
    port: int


@dataclass(frozen=True)
class ExecutionContext:
    monitor_id: int | None = None
    principal: str | None = None


class ApprovalLookup(Protocol):
    def permits(self, origin: Origin, context: ExecutionContext | None) -> bool: ...


def normalize_host(host: str) -> str:
    host = host.lower().removesuffix(".")
    if "%" in host:
        raise TargetNotAllowedError()
    try:
        return str(ip_address(host))
    except ValueError:
        labels = host.split(".")
        if (len(host) > 253 or any(not re.fullmatch(r"[a-z0-9](?:[a-z0-9-]{0,61}[a-z0-9])?", s)
                                   for s in labels)
                or re.fullmatch(r"(?:[0-9]+|0x[0-9a-f]+)", labels[-1])):
            raise TargetNotAllowedError("Use an exact DNS hostname or canonical IP address.")
        return host


def origin_for(url: str) -> Origin:
    try:
        parts = urlsplit(url)
        if (parts.scheme not in {"http", "https"} or not parts.hostname
                or "@" in parts.netloc or any(c in url for c in "?#\\")
                or any(ord(c) <= 32 or ord(c) == 127 for c in url)
                or parts.netloc.endswith(":") or parts.port == 0):
            raise TargetNotAllowedError()
        host = normalize_host(parts.hostname)
        if not re.fullmatch(r"(?:\[[0-9a-fA-F:.]+\]|[a-zA-Z0-9.-]+)(?::[0-9]+)?", parts.netloc):
            raise TargetNotAllowedError()
        return Origin(parts.scheme, host, parts.port or (443 if parts.scheme == "https" else 80))
    except TargetNotAllowedError:
        raise
    except ValueError as exc:
        raise TargetNotAllowedError() from exc


PRIVATE = tuple(map(ip_network, ("10.0.0.0/8", "172.16.0.0/12", "192.168.0.0/16", "fc00::/7")))
# Be conservative across Python/IANA registry versions, including transition mechanisms.
SPECIAL = tuple(map(ip_network, (
    "192.0.0.0/24", "192.31.196.0/24", "192.52.193.0/24", "192.88.99.0/24",
    "192.175.48.0/24", "198.18.0.0/15", "168.63.129.16/32",
    "2001::/23", "2001:db8::/32", "2002::/16", "2620:4f:8000::/48", "3fff::/20",
    "fd00:ec2::/32", "fd20:ce::254/128",
)))


def classify(address):
    if any(address in network for network in SPECIAL):
        return "BLOCKED"
    if any(address in network for network in PRIVATE):
        return "PRIVATE"
    if address.version == 6 and address not in ip_network("2000::/3"):
        return "BLOCKED"
    return "PUBLIC" if address.is_global and not address.is_multicast else "BLOCKED"


def resolve(origin: Origin):
    if origin.host == "localhost" or origin.host.endswith((".localhost", ".localdomain")) or origin.host in {
        "metadata", "metadata.google.internal", "instance-data", "instance-data.ec2.internal",
    }:
        raise TargetNotAllowedError()
    try:
        return [ip_address(origin.host)]
    except ValueError:
        pass
    try:
        answers = socket.getaddrinfo(origin.host + ".", origin.port, type=socket.SOCK_STREAM)
        addresses = [ip_address(answer[4][0]) for answer in answers]
        if not addresses:
            raise ValueError()
        return addresses
    except (OSError, ValueError) as exc:
        raise TargetNotAllowedError("Cannot verify destination addresses.", "resolution_failed") from exc


def destination(origin: Origin):
    addresses = resolve(origin)
    classes = {classify(address) for address in addresses}
    if classes not in ({"PUBLIC"}, {"PRIVATE"}):
        raise TargetNotAllowedError("Destination contains prohibited or mixed addresses.")
    return classes.pop(), str(addresses[0])


class TargetAuthorizationService:
    def __init__(self, approvals: ApprovalLookup | None = None):
        self.approvals = approvals

    def authorize(self, url: str, context: ExecutionContext | None = None) -> str:
        origin = origin_for(url)
        category, address = destination(origin)
        if category == "PRIVATE" and not (self.approvals and self.approvals.permits(origin, context)):
            raise TargetNotAllowedError("Private destination needs an enabled approval in Target Security.",
                                        "approval_required")
        return address
