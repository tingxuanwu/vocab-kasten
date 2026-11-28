"""The stack definitions in stack.py (#56): the E2E stack is separate from the owner's and from the
integration stack, and the command line Playwright's global setup uses gives clear answers.

All but the last test need no Docker.
"""

import dataclasses
import json

import pytest

import stack as st


def test_the_e2e_stack_refuses_the_owner_and_integration_project_names():
    with pytest.raises(st.StackError, match="Refusing to run.*default project"):
        st.check_project_name("vocab-kasten", st.E2E)
    with pytest.raises(st.StackError, match="Refusing to run.*integration test stack"):
        st.check_project_name("vocabkasten-it", st.E2E)

    st.check_project_name("vocabkasten-e2e", st.E2E)


def test_the_integration_stack_refuses_the_owner_and_e2e_project_names():
    with pytest.raises(st.StackError, match="Refusing to run"):
        st.check_project_name("vocabkasten-e2e", st.INTEGRATION)

    st.check_project_name("vocabkasten-it", st.INTEGRATION)


@pytest.mark.parametrize("taken", ["vocab-kasten", "vocabkasten-it"])
def test_an_e2e_stack_named_like_another_project_runs_no_compose_command(taken):
    clash = dataclasses.replace(st.E2E, project=taken)

    with pytest.raises(st.StackError, match="Refusing to run"):
        clash.compose_args("down", "-v")


@pytest.mark.parametrize("taken", ["vocabkasten", "vocabkasten-it"])
def test_an_e2e_stack_cannot_retag_another_image(taken):
    clash = dataclasses.replace(st.E2E, image=taken)

    with pytest.raises(st.StackError, match="image tag"):
        clash.compose_args("up")


def test_every_e2e_compose_call_names_its_project_env_file_and_three_files():
    args = st.E2E.compose_args("ps")

    assert args[:4] == ["docker", "compose", "-p", "vocabkasten-e2e"]
    assert args[4:6] == ["--env-file", str(st.ENV_FILE)]
    files = [args[i + 1] for i, arg in enumerate(args) if arg == "-f"]
    assert files == [str(st.BASE_COMPOSE_FILE), str(st.TEST_COMPOSE_FILE), str(st.E2E_COMPOSE_FILE)]


def test_the_stacks_differ_in_project_image_volume_port_and_variables():
    it, e2e = st.INTEGRATION, st.E2E

    assert (it.project, e2e.project) == ("vocabkasten-it", "vocabkasten-e2e")
    assert (it.image, e2e.image) == ("vocabkasten-it", "vocabkasten-e2e")
    assert e2e.volume == "vocabkasten-e2e_pgdata" != it.volume
    assert (it.default_port, e2e.default_port) == (18000, 18100)
    assert e2e.port_env == "VOCABKASTEN_E2E_PORT" and e2e.keep_env == "VOCABKASTEN_E2E_KEEP"


def test_the_e2e_port_defaults_to_18100_and_refuses_the_owner_port():
    assert st.E2E.host_port({}) == 18100
    assert st.E2E.host_port({"VOCABKASTEN_E2E_PORT": "18123"}) == 18123
    assert st.E2E.base_url({}) == "http://127.0.0.1:18100"
    with pytest.raises(st.StackError, match="VOCABKASTEN_E2E_PORT=8000.*your own app"):
        st.E2E.host_port({"VOCABKASTEN_E2E_PORT": "8000"})
    with pytest.raises(st.StackError, match="VOCABKASTEN_E2E_PORT"):
        st.E2E.host_port({"VOCABKASTEN_E2E_PORT": "localhost:18100"})


def test_exported_variables_cannot_change_the_e2e_credentials_or_project():
    shell = {
        "POSTGRES_USER": "someone",
        "POSTGRES_PASSWORD": "their-password",
        "POSTGRES_DB": "their_db",
        "COMPOSE_PROJECT_NAME": st.DEFAULT_PROJECT,
        "VOCABKASTEN_E2E_PORT": "18101",
    }

    env = st.E2E.compose_env(shell)

    assert {key: env[key] for key in st.CREDENTIALS} == st.read_env_file(st.ENV_FILE)
    assert "COMPOSE_PROJECT_NAME" not in env
    assert env["VOCABKASTEN_E2E_PORT"] == "18101"


def test_the_clock_offset_file_is_set_only_in_the_e2e_override():
    for path in (st.BASE_COMPOSE_FILE, st.TEST_COMPOSE_FILE, st.REPO_ROOT / "Dockerfile"):
        assert "VOCABKASTEN_CLOCK" not in path.read_text(), path
    e2e = st.E2E_COMPOSE_FILE.read_text()
    assert "VOCABKASTEN_CLOCK_OFFSET_FILE:" in e2e
    # Compose refuses to start without the folder, and the app only reads it.
    assert "${VOCABKASTEN_E2E_CLOCK_DIR:?" in e2e and ":/e2e-clock:ro" in e2e


def test_the_info_command_prints_the_e2e_settings(monkeypatch, capsys):
    monkeypatch.delenv("VOCABKASTEN_E2E_PORT", raising=False)

    assert st.main(["e2e", "info"]) == 0

    info = json.loads(capsys.readouterr().out)
    assert info["project"] == "vocabkasten-e2e"
    assert info["base_url"] == "http://127.0.0.1:18100"
    assert info["keep_env"] == "VOCABKASTEN_E2E_KEEP"
    assert info["removal_command"].startswith("docker compose -p vocabkasten-e2e ")
    assert info["removal_command"].endswith("-f docker-compose.e2e.yaml down -v --remove-orphans")


def test_the_info_command_refuses_port_8000_with_one_line(monkeypatch, capsys):
    monkeypatch.setenv("VOCABKASTEN_E2E_PORT", "8000")

    assert st.main(["e2e", "info"]) == 2

    output = capsys.readouterr()
    assert output.out == ""
    assert output.err.count("\n") == 1 and "VOCABKASTEN_E2E_PORT=8000" in output.err


def test_the_integration_app_has_no_clock_offset_file(stack):
    env = st.inspect(st.container_id("app"))["Config"]["Env"]

    assert not [item for item in env if item.startswith("VOCABKASTEN_CLOCK")]
