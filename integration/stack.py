"""The compose test stacks: docker-compose.yaml plus test overrides, each under its own project.

Two stacks are defined at the bottom of this file:

- `INTEGRATION`: docker-compose.yaml + docker-compose.test.yaml, project `vocabkasten-it`, used by the
  integration tests in this folder (`make test-integration`).
- `E2E`: the same two files + docker-compose.e2e.yaml, project `vocabkasten-e2e`, started and removed by
  the Playwright suite in e2e/ through the command line below (`make test-e2e`).

Every `docker compose` call goes through `ComposeStack.compose()`, which always passes the stack's
project name, the committed test env file and the stack's compose files, and sets the test credentials
in the environment so neither your `.env` nor exported POSTGRES_* variables can change them.

Adding a stack means adding an override file and one `ComposeStack(...)` below; the lifecycle code
stays as it is.

Command line (used by e2e/support/global-setup.ts and global-teardown.ts):

    uv run --project integration python integration/stack.py <stack> info|check|up|verify|down|logs

`info` and `verify` print JSON on stdout. Errors are one line on stderr; the exit code is 2 for a
check that failed before anything started, 1 for a failed `up` or `down`, 130 after Ctrl-C.
"""

from __future__ import annotations

import argparse
import json
import os
import signal
import socket
import subprocess
import sys
import time
from collections.abc import Callable, Mapping, Sequence
from dataclasses import dataclass, field
from pathlib import Path
from typing import TypeVar

REPO_ROOT = Path(__file__).resolve().parent.parent
INTEGRATION_DIR = REPO_ROOT / "integration"
BASE_COMPOSE_FILE = REPO_ROOT / "docker-compose.yaml"
TEST_COMPOSE_FILE = REPO_ROOT / "docker-compose.test.yaml"
E2E_COMPOSE_FILE = REPO_ROOT / "docker-compose.e2e.yaml"
ENV_FILE = INTEGRATION_DIR / "compose-test.env"

# The project docker compose uses for this repo by default (the directory name): the owner's stack.
DEFAULT_PROJECT = "vocab-kasten"
# The owner's image tag, volume and port, which a test run must never change or use.
OWNER_IMAGE = "vocabkasten"
OWNER_VOLUME = f"{DEFAULT_PROJECT}_pgdata"
OWNER_PORT = 8000

# Deadlines for the polls. Generous, because CI runners are slower than a Codespace.
UP_TIMEOUT_S = 180
HEALTHY_TIMEOUT_S = 90
COMMAND_TIMEOUT_S = 120
BUILD_TIMEOUT_S = 900
POLL_INTERVAL_S = 0.25

T = TypeVar("T")


class StackError(Exception):
    """The stack could not be prepared; the message says why and what to do."""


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


def run(args: list[str], *, timeout: float = COMMAND_TIMEOUT_S, env: Mapping[str, str] | None = None):
    return subprocess.run(
        args,
        cwd=REPO_ROOT,
        env=dict(env) if env is not None else None,
        capture_output=True,
        text=True,
        timeout=timeout,
        # Its own process group, so Ctrl-C reaches only the test runner, which then stops the command
        # and removes the stack, instead of interrupting docker compose halfway.
        start_new_session=True,
    )


@dataclass
class Stack:
    """A started stack, as `ComposeStack.start()` returns it."""

    base_url: str
    port: int
    up_returncode: int
    owner_image_before: str | None
    owner_volume_existed: bool


@dataclass(frozen=True)
class ComposeStack:
    """One test stack: everything that differs between two stacks, and the lifecycle they share."""

    # The name on the command line and in messages, e.g. "e2e".
    name: str
    # The compose project. Containers, network and volume are named after it.
    project: str
    compose_files: tuple[Path, ...]
    # The app's image tag (set in the stack's override file), never the owner's `vocabkasten`.
    image: str
    # The variable that picks the app's host port on 127.0.0.1, and its default.
    port_env: str
    default_port: int
    # The variable that keeps the stack after the run for debugging.
    keep_env: str
    # The command that runs this stack's tests, for messages.
    command: str
    # Ports this stack refuses to publish the app on (for example the owner's 8000).
    refused_ports: tuple[int, ...] = field(default=())

    @property
    def volume(self) -> str:
        return f"{self.project}_pgdata"

    # Settings

    def check_names(self) -> None:
        check_project_name(self.project, self)
        taken = {OWNER_IMAGE} | {other.image for other in STACKS.values() if other.name != self.name}
        if self.image in taken:
            raise StackError(
                f"Refusing to run: the image tag '{self.image}' of the {self.name} stack belongs to your own "
                f"image or another test stack, so a build would retag it. Give the stack its own tag."
            )

    def host_port(self, environ: Mapping[str, str] = os.environ) -> int:
        raw = environ.get(self.port_env, "").strip()
        if not raw:
            return self.default_port
        try:
            port = int(raw)
        except ValueError:
            port = 0
        if not 1 <= port <= 65535:
            raise StackError(
                f"{self.port_env}={raw!r} is not a port number; set it to a free port such as {self.default_port}"
            )
        if port in self.refused_ports:
            raise StackError(
                f"Refusing to run: {self.port_env}={port} is the port of your own app (make run, make compose-up), "
                f"and the {self.name} tests delete every entry. Pick another port such as {self.default_port}."
            )
        return port

    def base_url(self, environ: Mapping[str, str] = os.environ) -> str:
        return f"http://127.0.0.1:{self.host_port(environ)}"

    def keep(self, environ: Mapping[str, str] = os.environ) -> bool:
        return environ.get(self.keep_env, "").strip() not in ("", "0")

    # Running docker compose

    def compose_env(self, environ: Mapping[str, str] = os.environ) -> dict[str, str]:
        """The environment for `docker compose`: the caller's, with the test credentials and port forced.

        Variables exported in the shell win over env files in compose, so the test values are set here
        rather than only in the env file. COMPOSE_* variables are dropped, so none can add files or
        change the project.
        """
        env = {key: value for key, value in environ.items() if not key.startswith("COMPOSE_")}
        env.update(CREDENTIALS)
        env[self.port_env] = str(self.host_port(environ))
        return env

    def compose_args(self, *args: str) -> list[str]:
        self.check_names()
        files = [part for path in self.compose_files for part in ("-f", str(path))]
        return ["docker", "compose", "-p", self.project, "--env-file", str(ENV_FILE), *files, *args]

    def compose(self, *args: str, timeout: float = COMMAND_TIMEOUT_S) -> subprocess.CompletedProcess[str]:
        return run(self.compose_args(*args), timeout=timeout, env=self.compose_env())

    def compose_ok(self, *args: str, timeout: float = COMMAND_TIMEOUT_S) -> str:
        """Run a compose command that must succeed; return its stdout."""
        result = self.compose(*args, timeout=timeout)
        if result.returncode != 0:
            raise AssertionError(
                f"`docker compose {' '.join(args)}` exited {result.returncode}:\n{result.stdout}\n{result.stderr}"
            )
        return result.stdout

    def removal_command(self) -> str:
        files = " ".join(f"-f {path.relative_to(REPO_ROOT)}" for path in self.compose_files)
        return (
            f"docker compose -p {self.project} --env-file {ENV_FILE.relative_to(REPO_ROOT)} "
            f"{files} down -v --remove-orphans"
        )

    # Checks before anything starts

    def check_port_free(self, port: int) -> None:
        with socket.socket(socket.AF_INET, socket.SOCK_STREAM) as probe:
            # SO_REUSEADDR: connections from the last run (TIME_WAIT) don't count, only a listener does.
            probe.setsockopt(socket.SOL_SOCKET, socket.SO_REUSEADDR, 1)
            try:
                probe.bind(("127.0.0.1", port))
            except OSError:
                raise StackError(
                    f"Port {port} on 127.0.0.1 is already in use, so the test stack can't publish the app there. "
                    f"Stop whatever uses it, or pick another port: {self.port_env}=<port> {self.command}"
                ) from None

    # Reading the stack's state

    def logs(self, *services: str, tail: str = "100") -> str:
        result = self.compose("logs", "--no-color", "--tail", tail, *services)
        return (result.stdout + result.stderr).strip() or "(no logs)"

    def services_state(self) -> dict[str, dict]:
        """`docker compose ps` per service: {"db": {"State": "running", "Health": "healthy", ...}, ...}."""
        output = self.compose_ok("ps", "--all", "--format", "json")
        rows = [json.loads(line) for line in output.splitlines() if line.strip()]
        return {row["Service"]: row for row in rows}

    def container_id(self, service: str) -> str:
        container = self.compose_ok("ps", "--all", "-q", service).strip()
        if not container:
            raise AssertionError(f"No container for service {service} in project {self.project}")
        return container

    def started_at(self, service: str) -> str:
        return inspect(self.container_id(service))["State"]["StartedAt"]

    def wait_for(self, what: str, check: Callable[[], T | None], services: tuple[str, ...], timeout: float) -> T:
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
                    f"--- docker compose logs {' '.join(services)} ---\n{self.logs(*services)}"
                )
            time.sleep(POLL_INTERVAL_S)

    def wait_healthy(self, *services: str, timeout: float = HEALTHY_TIMEOUT_S) -> None:
        def all_healthy() -> bool:
            state = self.services_state()
            return all(
                state.get(service, {}).get("State") == "running" and state[service].get("Health") == "healthy"
                for service in services
            )

        self.wait_for(f"{', '.join(services)} to be running and healthy", all_healthy, services, timeout)

    def project_leftovers(self) -> list[str]:
        """Containers and volumes of the project that still exist (expected: none after `down -v`)."""
        label = f"label=com.docker.compose.project={self.project}"
        containers = run(["docker", "ps", "-a", "-q", "--filter", label]).stdout.split()
        volumes = run(["docker", "volume", "ls", "-q", "--filter", label]).stdout.split()
        return containers + volumes

    # Starting and removing

    def remove(self) -> subprocess.CompletedProcess[str]:
        return self.compose("down", "-v", "--remove-orphans", timeout=COMMAND_TIMEOUT_S)

    def remove_completely(
        self, timeout: float = HEALTHY_TIMEOUT_S
    ) -> tuple[subprocess.CompletedProcess[str], list[str]]:
        """`down -v` until nothing of the project is left, for example a container that an
        interrupted `up` was still creating. Ctrl-C is ignored meanwhile, so a second one can't stop
        the cleanup halfway. Returns the last `down` and whatever is still left."""
        previous = signal.signal(signal.SIGINT, signal.SIG_IGN)
        try:
            deadline = time.monotonic() + timeout
            while True:
                result = self.remove()
                leftovers = self.project_leftovers()
                if not leftovers or time.monotonic() >= deadline:
                    return result, leftovers
                time.sleep(POLL_INTERVAL_S)
        finally:
            signal.signal(signal.SIGINT, previous)

    def start(self, before_up: Callable[[], None] | None = None) -> Stack:
        """Remove a leftover stack, check the port, then build and start the stack and wait for it.
        `before_up` is called after the checks, right before `up` (for a progress line)."""
        port = self.host_port()
        leftover = self.remove()
        if leftover.returncode != 0:
            raise StackError(f"Could not remove a leftover {self.project} stack: {leftover.stderr.strip()}")
        self.check_port_free(port)
        owner_image_before = image_id(OWNER_IMAGE)
        owner_volume_existed = volume_exists(OWNER_VOLUME)
        if before_up is not None:
            before_up()
        up = self.compose(
            "up", "-d", "--build", "--wait", "--wait-timeout", str(UP_TIMEOUT_S), timeout=BUILD_TIMEOUT_S + UP_TIMEOUT_S
        )
        if up.returncode != 0:
            raise AssertionError(
                f"`docker compose up --build --wait` exited {up.returncode} while waiting for db and app to be "
                f"healthy (deadline {UP_TIMEOUT_S} s):\n{up.stderr[-4000:]}\n"
                f"--- docker compose logs db app ---\n{self.logs('db', 'app')}"
            )
        return Stack(
            base_url=f"http://127.0.0.1:{port}",
            port=port,
            up_returncode=up.returncode,
            owner_image_before=owner_image_before,
            owner_volume_existed=owner_volume_existed,
        )


def check_project_name(name: str, stack: ComposeStack | None = None) -> None:
    """Refuse the owner's default project and every other test stack's project, so `down -v` can never
    remove a stack or volume that isn't this one's. `stack` is the stack the name is for (default: the
    integration stack)."""
    own = stack.name if stack is not None else "integration"
    if name == DEFAULT_PROJECT:
        raise StackError(
            f"Refusing to run: the test project name is '{name}', the default project of this repo, "
            f"which holds your own stack and volume {OWNER_VOLUME}. Use a separate name for the {own} stack."
        )
    for other in STACKS.values():
        if other.name != own and name == other.project:
            raise StackError(
                f"Refusing to run: the project name '{name}' belongs to the {other.name} test stack "
                f"({other.command}), and its `down -v` would remove that stack. Use a separate name."
            )


# Docker, independent of a stack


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


def inspect(container: str) -> dict:
    result = run(["docker", "inspect", container])
    assert result.returncode == 0, result.stderr
    return json.loads(result.stdout)[0]


def image_id(tag: str) -> str | None:
    result = run(["docker", "image", "inspect", "--format", "{{.Id}}", tag])
    return result.stdout.strip() if result.returncode == 0 else None


def volume_exists(name: str) -> bool:
    return run(["docker", "volume", "inspect", name]).returncode == 0


# The stacks. Their project names, image tags and ports must all differ from each other and from the
# owner's (`vocab-kasten`, `vocabkasten`, 8000); `check_names()` refuses a clash before any command runs.

INTEGRATION = ComposeStack(
    name="integration",
    project="vocabkasten-it",
    compose_files=(BASE_COMPOSE_FILE, TEST_COMPOSE_FILE),
    image="vocabkasten-it",
    port_env="VOCABKASTEN_IT_PORT",
    default_port=18000,
    keep_env="VOCABKASTEN_IT_KEEP",
    command="make test-integration",
)

E2E = ComposeStack(
    name="e2e",
    project="vocabkasten-e2e",
    compose_files=(BASE_COMPOSE_FILE, TEST_COMPOSE_FILE, E2E_COMPOSE_FILE),
    image="vocabkasten-e2e",
    port_env="VOCABKASTEN_E2E_PORT",
    default_port=18100,
    keep_env="VOCABKASTEN_E2E_KEEP",
    command="make test-e2e",
    # The suite deletes every entry and moves the clock, so never next to the owner's app port.
    refused_ports=(OWNER_PORT,),
)

STACKS: dict[str, ComposeStack] = {stack.name: stack for stack in (INTEGRATION, E2E)}

for _stack in STACKS.values():
    _stack.check_names()


# The integration tests' names for the integration stack (integration/tests/), kept as module names.

PROJECT = INTEGRATION.project
COMPOSE_FILES = INTEGRATION.compose_files
TEST_IMAGE = INTEGRATION.image
TEST_VOLUME = INTEGRATION.volume
PORT_ENV = INTEGRATION.port_env
DEFAULT_PORT = INTEGRATION.default_port
KEEP_ENV = INTEGRATION.keep_env

host_port = INTEGRATION.host_port
compose_env = INTEGRATION.compose_env
compose_args = INTEGRATION.compose_args
compose = INTEGRATION.compose
compose_ok = INTEGRATION.compose_ok
removal_command = INTEGRATION.removal_command
check_port_free = INTEGRATION.check_port_free
logs = INTEGRATION.logs
services_state = INTEGRATION.services_state
container_id = INTEGRATION.container_id
started_at = INTEGRATION.started_at
wait_for = INTEGRATION.wait_for
wait_healthy = INTEGRATION.wait_healthy
project_leftovers = INTEGRATION.project_leftovers
remove = INTEGRATION.remove
remove_completely = INTEGRATION.remove_completely
start = INTEGRATION.start


# Command line


def info(stack: ComposeStack) -> dict:
    """The stack's settings after the checks: project, port, base URL, image and the removal command."""
    stack.check_names()
    return {
        "project": stack.project,
        "port": stack.host_port(),
        "base_url": stack.base_url(),
        "image": stack.image,
        "keep_env": stack.keep_env,
        "removal_command": stack.removal_command(),
    }


def verify(stack: ComposeStack) -> dict:
    """What the running stack really publishes, and the names (not values) of the app's env variables."""
    published = stack.compose_ok("port", "app", "8000").strip()
    env = inspect(stack.container_id("app"))["Config"]["Env"]
    return {
        "project": stack.project,
        "published": published,
        "app_env_names": sorted(item.split("=", 1)[0] for item in env),
    }


def cli_up(stack: ComposeStack) -> int:
    """Check Docker, start the stack, and on a failure or Ctrl-C remove it again (unless kept)."""
    try:
        check_docker()
        stack.start(
            before_up=lambda: print(
                f"Building the image {stack.image} and starting {stack.project} (docker compose up --build --wait) ...",
                file=sys.stderr,
                flush=True,
            )
        )
    except StackError as error:
        # Before `up`: nothing of this run to remove.
        print(error, file=sys.stderr)
        return 2
    except BaseException as error:  # `up` failed or timed out, or Ctrl-C while it ran
        interrupted = isinstance(error, KeyboardInterrupt)
        message = "Interrupted while starting the stack." if interrupted else str(error)
        print(message, file=sys.stderr)
        if stack.keep():
            print(f"{stack.keep_env} is set, so {stack.project} is kept.", file=sys.stderr)
        else:
            cli_down(stack)
        return 130 if interrupted else 1
    return 0


def cli_down(stack: ComposeStack) -> int:
    result, leftovers = stack.remove_completely()
    if result.returncode != 0 or leftovers:
        print(
            f"Could not fully remove the stack {stack.project} (exit {result.returncode}, left: {leftovers}): "
            f"{result.stderr.strip()}\nRemove it with: {stack.removal_command()}",
            file=sys.stderr,
        )
        return 1
    return 0


def main(argv: Sequence[str] | None = None) -> int:
    parser = argparse.ArgumentParser(prog="stack.py", description="Start, check and remove a compose test stack.")
    parser.add_argument("stack", choices=sorted(STACKS))
    parser.add_argument("command", choices=["info", "check", "up", "verify", "down", "logs"])
    args = parser.parse_args(argv)
    stack = STACKS[args.stack]
    try:
        if args.command == "info":
            print(json.dumps(info(stack)))
        elif args.command == "check":
            check_docker()
        elif args.command == "verify":
            print(json.dumps(verify(stack)))
        elif args.command == "up":
            return cli_up(stack)
        elif args.command == "down":
            return cli_down(stack)
        elif args.command == "logs":
            print(stack.logs(tail="all"))
    except StackError as error:
        print(error, file=sys.stderr)
        return 2
    except AssertionError as error:
        print(error, file=sys.stderr)
        return 1
    return 0


if __name__ == "__main__":
    sys.exit(main())
