from ipaddress import ip_address
from unittest.mock import Mock

import httpx
import pytest

from watchtower.checkers.http import check_http
from watchtower.security import targets
from watchtower.security.targets import Origin, TargetAuthorizationService, TargetNotAllowedError


@pytest.mark.parametrize("url", [
    "https://127.0.0.1", "http://169.254.169.254", "http://168.63.129.16", "http://100.100.100.200",
    "https://[fd00:ec2::254]", "http://[::]", "http://[::1]", "http://[ff02::1]",
    "http://[::ffff:192.168.0.2]", "http://[64:ff9b::a00:1]", "http://[fe80::1]",
    "http://0.0.0.0", "http://224.1.1.1", "http://192.0.2.1", "tcp://10.0.0.1:80",
    "http://0127.0.0.1", "http://host:0", "http://host:65536", "http://[::1]extra",
])
def test_block_takes_precedence_over_approval(url):
    approvals = Mock()
    with pytest.raises(TargetNotAllowedError):
        TargetAuthorizationService(approvals).authorize(url)
    approvals.permits.assert_not_called()


@pytest.mark.parametrize("ip", ["10.2.3.4", "fd12::1"])
def test_exact_approval_and_dns_change(monkeypatch, ip):
    approvals = Mock()
    approvals.permits.return_value = False
    policy = TargetAuthorizationService(approvals)
    addresses = [ip_address(ip)]
    monkeypatch.setattr(targets, "resolve", lambda origin: addresses)
    url = "https://Inventory.Example.:8443/status"
    with pytest.raises(TargetNotAllowedError, match="approval"):
        policy.authorize(url)
    approvals.permits.return_value = True
    assert policy.authorize(url) == ip
    approvals.permits.assert_called_with(Origin("https", "inventory.example", 8443), None)
    addresses.append(ip_address("8.8.8.8"))
    with pytest.raises(TargetNotAllowedError):
        policy.authorize(url)
    addresses[:] = [ip_address("::1")]
    with pytest.raises(TargetNotAllowedError):
        policy.authorize(url)


def test_resolver_failure_does_not_fall_back_to_hostname(monkeypatch):
    resolver = Mock(side_effect=OSError())
    monkeypatch.setattr(targets.socket, "getaddrinfo", resolver)
    with pytest.raises(TargetNotAllowedError) as failure:
        TargetAuthorizationService().authorize("https://service.example/health")
    assert failure.value.code == "resolution_failed"
    resolver.assert_called_once_with("service.example.", 443, type=targets.socket.SOCK_STREAM)


@pytest.mark.parametrize("ip", ["93.184.216.34", "2606:4700::1111"])
def test_public_pinned_request_does_not_follow_location(ip):
    host = f"[{ip}]" if ":" in ip else ip
    assert TargetAuthorizationService().authorize(f"https://{host}") == ip
    def respond(request):
        assert request.url.host == ip
        assert request.headers["host"] == "service.example:8443"
        assert request.extensions["sni_hostname"] == "service.example"
        return httpx.Response(302, headers={"Location": "http://127.0.0.1/"})
    transport = Mock(wraps=respond)
    result = check_http("https://service.example:8443/status", address=ip, transport=httpx.MockTransport(transport))
    assert result.status_code == 302 and not result.healthy
    transport.assert_called_once()
