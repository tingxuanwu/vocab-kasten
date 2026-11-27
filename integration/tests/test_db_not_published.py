"""Scenario 7: Postgres has no port on the host."""

import stack as st


def test_compose_reports_no_host_port_for_postgres(stack):
    result = st.compose("port", "db", "5432")

    assert result.returncode != 0 or result.stdout.strip() in ("", ":0")


def test_the_db_container_publishes_no_ports(stack):
    container = st.inspect(st.container_id("db"))

    assert not container["HostConfig"]["PortBindings"]
    assert all(not bindings for bindings in (container["NetworkSettings"]["Ports"] or {}).values())
