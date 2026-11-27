"""The test stack is separate from the owner's: own project, credentials, image tag, volume and port."""

import pytest

import stack as st


def test_the_default_project_name_is_refused():
    with pytest.raises(st.StackError, match="Refusing to run"):
        st.check_project_name(st.DEFAULT_PROJECT)


def test_every_compose_call_names_the_test_project_and_both_files():
    args = st.compose_args("ps")

    assert args[:4] == ["docker", "compose", "-p", st.PROJECT]
    assert st.PROJECT != st.DEFAULT_PROJECT
    assert ["--env-file", str(st.ENV_FILE)] == args[4:6]
    assert [str(path) for path in st.COMPOSE_FILES] == [args[i + 1] for i, a in enumerate(args) if a == "-f"]


def test_exported_postgres_variables_cannot_change_the_test_credentials():
    shell = {
        "POSTGRES_USER": "someone",
        "POSTGRES_PASSWORD": "their-password",
        "POSTGRES_DB": "their_db",
        "COMPOSE_PROJECT_NAME": st.DEFAULT_PROJECT,
        "COMPOSE_FILE": "docker-compose.yaml",
        "PATH": "/usr/bin",
    }

    env = st.compose_env(shell)

    assert {key: env[key] for key in st.CREDENTIALS} == st.read_env_file(st.ENV_FILE)
    assert "COMPOSE_PROJECT_NAME" not in env and "COMPOSE_FILE" not in env
    assert env["PATH"] == "/usr/bin"


def test_a_bad_port_variable_is_a_clear_error():
    assert st.host_port({}) == st.DEFAULT_PORT
    assert st.host_port({st.PORT_ENV: "18123"}) == 18123
    with pytest.raises(st.StackError, match=st.PORT_ENV):
        st.host_port({st.PORT_ENV: "eighty"})


def test_postgres_uses_the_committed_test_credentials(stack):
    output = st.compose_ok(
        "exec", "-T", "db", "psql", "-U", st.POSTGRES_USER, "-d", st.POSTGRES_DB, "-tA", "-c", "select 1"
    )
    assert output.strip() == "1"

    env = dict(item.split("=", 1) for item in st.inspect(st.container_id("db"))["Config"]["Env"])
    assert {key: env[key] for key in st.CREDENTIALS} == st.CREDENTIALS


def test_the_database_volume_belongs_to_the_test_project(stack):
    mounts = st.inspect(st.container_id("db"))["Mounts"]

    assert [mount["Name"] for mount in mounts if mount["Type"] == "volume"] == [st.TEST_VOLUME]
    assert st.volume_exists(st.TEST_VOLUME)
    assert st.volume_exists(st.OWNER_VOLUME) == stack.owner_volume_existed


def test_the_app_runs_the_test_image_and_the_owner_image_is_unchanged(stack):
    assert st.inspect(st.container_id("app"))["Config"]["Image"] == st.TEST_IMAGE
    assert st.image_id(st.OWNER_IMAGE) == stack.owner_image_before


def test_the_app_is_published_on_the_test_port_on_localhost_only(stack):
    bindings = st.inspect(st.container_id("app"))["HostConfig"]["PortBindings"]

    assert bindings == {"8000/tcp": [{"HostIp": "127.0.0.1", "HostPort": str(stack.port)}]}
    assert stack.port != 8000
    assert st.compose_ok("port", "app", "8000").strip() == f"127.0.0.1:{stack.port}"
