"""docker-compose.prod.yml: what keeps the stack of the VM closed. Nothing can be reached from
outside but through the tunnel, the tunnel reaches only the gateway, only the gateway reaches
Grafana, our services cannot change themselves, and the gateway believes the forwarded address
only from the network of the tunnel."""

import ipaddress
from pathlib import Path

import pytest
import yaml

COMPOSE = yaml.safe_load(
    (Path(__file__).resolve().parents[2] / "docker-compose.prod.yml").read_text()
)
SERVICES = COMPOSE["services"]


def subnet(network: str) -> ipaddress.IPv4Network:
    return ipaddress.ip_network(COMPOSE["networks"][network]["ipam"]["config"][0]["subnet"])


def test_no_service_publishes_a_port():
    assert [name for name, service in SERVICES.items() if "ports" in service] == []


def test_the_tunnel_reaches_only_the_gateway_and_cannot_change_itself():
    on_edge = sorted(
        name for name, service in SERVICES.items() if "edge" in service.get("networks", [])
    )
    tunnel = SERVICES["cloudflared"]

    assert on_edge == ["api-gateway", "cloudflared"]
    assert tunnel["networks"] == ["edge"]
    assert tunnel["read_only"] is True
    assert tunnel["cap_drop"] == ["ALL"]


def test_the_gateway_believes_x_forwarded_for_only_from_the_network_of_the_tunnel():
    network = ipaddress.ip_network(SERVICES["api-gateway"]["environment"]["TUNNEL_NETWORK"])

    assert network == subnet("edge")


def test_only_the_gateway_can_reach_grafana_which_believes_only_its_fixed_address():
    # Grafana trusts the user in X-WEBAUTH-USER (auth proxy). Loki, Prometheus and Alloy reach it on
    # `monitoring`, and the VM (the bridge, .1) and Grafana itself are on `grafana` too: only the
    # fixed address of the gateway is believed, and no other container can be given it.
    on_grafana = sorted(
        name for name, service in SERVICES.items() if "grafana" in service.get("networks", [])
    )
    gateway = SERVICES["api-gateway"]["networks"]["grafana"]["ipv4_address"]
    config = COMPOSE["networks"]["grafana"]["ipam"]["config"][0]

    assert on_grafana == ["api-gateway", "grafana"]
    assert SERVICES["grafana"]["environment"]["GF_AUTH_PROXY_WHITELIST"] == gateway
    assert ipaddress.ip_address(gateway) in subnet("grafana")
    assert ipaddress.ip_address(gateway) not in ipaddress.ip_network(config["ip_range"])
    # Nor can one of `monitoring` send packets with the address of the gateway (raw sockets).
    for name in ("loki", "prometheus", "alloy", "grafana"):
        assert "NET_RAW" in SERVICES[name]["cap_drop"], name


@pytest.mark.parametrize(
    "name",
    [
        "api-gateway",
        "auth-service",
        "insight-service",
        "emissions-service",
        "air-quality-service",
        "ingestion-scheduler",
        "db-init",
    ],
)
def test_our_services_cannot_change_their_files_nor_gain_permissions(name):
    service = SERVICES[name]

    assert service["read_only"] is True
    assert service["cap_drop"] == ["ALL"]
    assert "no-new-privileges:true" in service["security_opt"]


def test_every_service_that_keeps_running_has_a_limit_of_memory_that_includes_the_swap():
    # Without the swap in it a container may use as much swap again: it slows the VM instead of
    # restarting.
    for name, service in SERVICES.items():
        if service.get("restart") == "unless-stopped":
            assert service.get("mem_limit"), name
            assert service.get("memswap_limit") == service["mem_limit"], name
