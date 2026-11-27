"""Scenario 7: Postgres has no port on the host."""

import re

import stack as st

# A real mapping as `docker compose port` prints it: host and a port above 0, such as
# 0.0.0.0:5432, 127.0.0.1:15432 or [::]:5432.
HOST_PORT = re.compile(r"^\S*:([0-9]+)$")


def published_ports(output: str) -> list[str]:
    """The real host ports in `docker compose port` output. Compose versions differ for an
    unpublished port (nothing, ":0", "invalid IP:0" or an error), and none of these count."""
    return [line for line in output.splitlines() if (match := HOST_PORT.match(line.strip())) and int(match[1]) > 0]


def test_only_a_real_host_port_counts_as_published():
    assert published_ports("") == []
    assert published_ports(":0") == []
    assert published_ports("invalid IP:0") == []
    assert published_ports("0.0.0.0:5432") == ["0.0.0.0:5432"]
    assert published_ports("127.0.0.1:15432") == ["127.0.0.1:15432"]
    assert published_ports("[::]:5432") == ["[::]:5432"]


def test_compose_reports_no_host_port_for_postgres(stack):
    result = st.compose("port", "db", "5432")

    # A non-zero exit means no mapping; otherwise the output must name no real host port.
    assert result.returncode != 0 or published_ports(result.stdout) == [], result.stdout


def test_the_db_container_publishes_no_ports(stack):
    container = st.inspect(st.container_id("db"))

    assert not container["HostConfig"]["PortBindings"]
    assert all(not bindings for bindings in (container["NetworkSettings"]["Ports"] or {}).values())
