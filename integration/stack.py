"""The integration test stack: docker-compose.yaml plus docker-compose.test.yaml, under its own project.

Every `docker compose` call goes through `compose()`, which always passes the test project name, the
committed test env file and both compose files, and sets the test credentials in the environment so
neither your `.env` nor exported POSTGRES_* variables can change them.
"""

from __future__ import annotations

import json
import os
import signal
import socket
import subprocess
import time
from collections.abc import Callable, Mapping
from dataclasses import dataclass
from pathlib import Path
from typing import TypeVar

REPO_ROOT = Path(__file__).resolve().parent.parent
INTEGRATION_DIR = REPO_ROOT / "integration"
COMPOSE_FILES = (REPO_ROOT / "docker-compose.yaml", REPO_ROOT / "docker-compose.test.yaml")
ENV_FILE = INTEGRATION_DIR / "compose-test.env"

# The one test project name. Containers, network and volume are named after it.
PROJECT = "vocabkasten-it"
# The project docker compose uses for this repo by default (the directory name): the owner's stack.
DEFAULT_PROJECT = "vocab-kasten"
# The owner's image tag and volume, which a test run must never change.
OWNER_IMAGE = "vocabkasten"
OWNER_VOLUME = f"{DEFAULT_PROJECT}_pgdata"
TEST_IMAGE = "vocabkasten-it"
TEST_VOLUME = f"{PROJECT}_pgdata"

PORT_ENV = "VOCABKASTEN_IT_PORT"
DEFAULT_PORT = 18000
KEEP_ENV = "VOCABKASTEN_IT_KEEP"

# Deadlines for the polls. Generous, because CI runners are slower than a Codespace.
UP_TIMEOUT_S = 180
HEALTHY_TIMEOUT_S = 90
COMMAND_TIMEOUT_S = 120
BUILD_TIMEOUT_S = 900
POLL_INTERVAL_S = 0.25

T = TypeVar("T")


class StackError(Exception):
    """The stack could not be prepared; the message says why and what to do."""


def check_project_name(name: str) -> None:
    """Refuse the owner's default project, so `down -v` can never remove their stack or volume."""
    if name == DEFAULT_PROJECT:
        raise StackError(
            f"Refusing to run: the test project name is '{name}', the default project of this repo, "
            f"which holds your own stack and volume {OWNER_VOLUME}. Use a separate name such as '{PROJECT}'."
        )


check_project_name(PROJECT)


def read_env_file(path: Path = ENV_FILE) -> dict[str, str]:
    values: dict[str, str] = {}
    for line in path.read_text().splitlines():
        line = line.strip()
        if line and not line.startswith("#"):
            key, _, value = line.partition("=")
            values[key.strip()] = value.strip()
    return values


CREDENTIALS = read_env_file()
POSTGRES_USER = CREDENTIALS["POSTGRES_USER"]
POSTGRES_DB = CREDENTIALS["POSTGRES_DB"]


def host_port(environ: Mapping[str, str] = os.environ) -> int:
    raw = environ.get(PORT_ENV, "").strip()
    if not raw:
        return DEFAULT_PORT
    try:
        port = int(raw)
    except ValueError:
        port = 0
    if not 1 <= port <= 65535:
        raise StackError(f"{PORT_ENV}={raw!r} is not a port number; set it to a free port such as {DEFAULT_PORT}")
    return port


def compose_env(environ: Mapping[str, str] = os.environ) -> dict[str, str]:
    """The environment for `docker compose`: the caller's, with the test credentials and port forced.

    Variables exported in the shell win over env files in compose, so the test values are set here
    rather than only in the env file. COMPOSE_* variables are dropped, so none can add files or
    change the project.
    """
    env = {key: value for key, value in environ.items() if not key.startswith("COMPOSE_")}
    env.update(CREDENTIALS)
    env[PORT_ENV] = str(host_port(environ))
    return env


def compose_args(*args: str) -> list[str]:
    check_project_name(PROJECT)
    files = [part for path in COMPOSE_FILES for part in ("-f", str(path))]
    return ["docker", "compose", "-p", PROJECT, "--env-file", str(ENV_FILE), *files, *args]


def run(args: list[str], *, timeout: float = COMMAND_TIMEOUT_S, env: Mapping[str, str] | None = None):
    return subprocess.run(
        args,
        cwd=REPO_ROOT,
        env=dict(env) if env is not None else None,
        capture_output=True,
        text=True,
        timeout=timeout,
        # Its own process group, so Ctrl-C reaches only pytest, which then stops the command and
        # removes the stack, instead of interrupting docker compose halfway.
        start_new_session=True,
    )


def compose(*args: str, timeout: float = COMMAND_TIMEOUT_S) -> subprocess.CompletedProcess[str]:
    return run(compose_args(*args), timeout=timeout, env=compose_env())


def compose_ok(*args: str, timeout: float = COMMAND_TIMEOUT_S) -> str:
    """Run a compose command that must succeed; return its stdout."""
    result = compose(*args, timeout=timeout)
    if result.returncode != 0:
        raise AssertionError(
            f"`docker compose {' '.join(args)}` exited {result.returncode}:\n{result.stdout}\n{result.stderr}"
        )
    return result.stdout


def removal_command() -> str:
    return (
        f"docker compose -p {PROJECT} --env-file integration/compose-test.env "
        f"-f docker-compose.yaml -f docker-compose.test.yaml down -v --remove-orphans"
    )


# Checks before anything starts


def check_docker() -> None:
    """Fail with one line when Docker, Docker Compose or the daemon is missing."""
    try:
        if run(["docker", "--version"]).returncode != 0:
            raise StackError("Docker is not working: `docker --version` failed. Install Docker.")
    except FileNotFoundError:
        raise StackError("Docker is not installed: no `docker` command found. Install Docker.") from None
    if run(["docker", "compose", "version"]).returncode != 0:
        raise StackError("Docker Compose is not installed: `docker compose version` failed. Install the compose plugin.")
    if run(["docker", "info", "--format", "{{.ServerVersion}}"], timeout=30).returncode != 0:
        raise StackError("The Docker daemon is not reachable: `docker info` failed. Start Docker and try again.")


def check_port_free(port: int) -> None:
    with socket.socket(socket.AF_INET, socket.SOCK_STREAM) as probe:
        # SO_REUSEADDR: connections from the last run (TIME_WAIT) don't count, only a listener does.
        probe.setsockopt(socket.SOL_SOCKET, socket.SO_REUSEADDR, 1)
        try:
            probe.bind(("127.0.0.1", port))
        except OSError:
            raise StackError(
                f"Port {port} on 127.0.0.1 is already in use, so the test stack can't publish the app there. "
                f"Stop whatever uses it, or pick another port: {PORT_ENV}=<port> make test-integration"
            ) from None


# Reading the stack's state


def logs(*services: str) -> str:
    result = compose("logs", "--no-color", "--tail", "100", *services)
    return (result.stdout + result.stderr).strip() or "(no logs)"


def services_state() -> dict[str, dict]:
    """`docker compose ps` per service: {"db": {"State": "running", "Health": "healthy", ...}, ...}."""
    output = compose_ok("ps", "--all", "--format", "json")
    rows = [json.loads(line) for line in output.splitlines() if line.strip()]
    return {row["Service"]: row for row in rows}


def container_id(service: str) -> str:
    container = compose_ok("ps", "--all", "-q", service).strip()
    if not container:
        raise AssertionError(f"No container for service {service} in project {PROJECT}")
    return container


def inspect(container: str) -> dict:
    result = run(["docker", "inspect", container])
    assert result.returncode == 0, result.stderr
    return json.loads(result.stdout)[0]


def started_at(service: str) -> str:
    return inspect(container_id(service))["State"]["StartedAt"]


def wait_for(what: str, check: Callable[[], T | None], services: tuple[str, ...], timeout: float) -> T:
    """Poll `check` until it returns something truthy; on the deadline fail with the services' logs."""
    deadline = time.monotonic() + timeout
    last_error: Exception | None = None
    while True:
        try:
            value = check()
            if value:
                return value
        except Exception as error:  # noqa: BLE001  (kept for the failure message)
            last_error = error
        if time.monotonic() >= deadline:
            detail = f"\nLast error: {last_error!r}" if last_error else ""
            raise AssertionError(
                f"Timed out after {timeout:.0f} s waiting for {what}.{detail}\n"
                f"--- docker compose logs {' '.join(services)} ---\n{logs(*services)}"
            )
        time.sleep(POLL_INTERVAL_S)


def wait_healthy(*services: str, timeout: float = HEALTHY_TIMEOUT_S) -> None:
    def all_healthy() -> bool:
        state = services_state()
        return all(
            state.get(service, {}).get("State") == "running" and state[service].get("Health") == "healthy"
            for service in services
        )

    wait_for(f"{', '.join(services)} to be running and healthy", all_healthy, services, timeout)


@dataclass
class Stack:
    base_url: str
    port: int
    up_returncode: int
    owner_image_before: str | None
    owner_volume_existed: bool


def image_id(tag: str) -> str | None:
    result = run(["docker", "image", "inspect", "--format", "{{.Id}}", tag])
    return result.stdout.strip() if result.returncode == 0 else None


def volume_exists(name: str) -> bool:
    return run(["docker", "volume", "inspect", name]).returncode == 0


def project_leftovers() -> list[str]:
    """Containers and volumes of the test project that still exist (expected: none after `down -v`)."""
    label = f"label=com.docker.compose.project={PROJECT}"
    containers = run(["docker", "ps", "-a", "-q", "--filter", label]).stdout.split()
    volumes = run(["docker", "volume", "ls", "-q", "--filter", label]).stdout.split()
    return containers + volumes


def remove() -> subprocess.CompletedProcess[str]:
    return compose("down", "-v", "--remove-orphans", timeout=COMMAND_TIMEOUT_S)


def remove_completely(timeout: float = HEALTHY_TIMEOUT_S) -> tuple[subprocess.CompletedProcess[str], list[str]]:
    """`down -v` until nothing of the test project is left, for example a container that an
    interrupted `up` was still creating. Ctrl-C is ignored meanwhile, so a second one can't stop
    the cleanup halfway. Returns the last `down` and whatever is still left."""
    previous = signal.signal(signal.SIGINT, signal.SIG_IGN)
    try:
        deadline = time.monotonic() + timeout
        while True:
            result = remove()
            leftovers = project_leftovers()
            if not leftovers or time.monotonic() >= deadline:
                return result, leftovers
            time.sleep(POLL_INTERVAL_S)
    finally:
        signal.signal(signal.SIGINT, previous)


def start() -> Stack:
    """Remove a leftover test stack, check the port, then build and start the stack and wait for it."""
    leftover = remove()
    if leftover.returncode != 0:
        raise StackError(f"Could not remove a leftover test stack: {leftover.stderr.strip()}")
    port = host_port()
    check_port_free(port)
    owner_image_before = image_id(OWNER_IMAGE)
    owner_volume_existed = volume_exists(OWNER_VOLUME)
    up = compose(
        "up", "-d", "--build", "--wait", "--wait-timeout", str(UP_TIMEOUT_S), timeout=BUILD_TIMEOUT_S + UP_TIMEOUT_S
    )
    if up.returncode != 0:
        raise AssertionError(
            f"`docker compose up --build --wait` exited {up.returncode} while waiting for db and app to be "
            f"healthy (deadline {UP_TIMEOUT_S} s):\n{up.stderr[-4000:]}\n"
            f"--- docker compose logs db app ---\n{logs('db', 'app')}"
        )
    return Stack(
        base_url=f"http://127.0.0.1:{port}",
        port=port,
        up_returncode=up.returncode,
        owner_image_before=owner_image_before,
        owner_volume_existed=owner_volume_existed,
    )
