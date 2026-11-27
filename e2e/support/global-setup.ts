// Starts this run's own compose stack (project vocabkasten-e2e) before the first test, and checks
// that the base URL really is that stack before any test may delete entries (#56).
//
// The lifecycle lives in integration/stack.py (the `E2E` stack), called through `uv run`:
//   info    the project and base URL after the checks (port 8000 is refused there)
//   check   Docker, Docker Compose and the daemon
//   up      removes a leftover stack, checks the port, `up --build --wait`; cleans up itself on a
//           failure or Ctrl-C
//   verify  the published port and the app's env variable names, for the guard below
//   down    `down -v --remove-orphans` until nothing of the project is left
// Global teardown removes the stack and the clock folder again (removeStackAndClock).
import { spawnSync, type SpawnSyncReturns } from "node:child_process";
import { chmodSync, mkdtempSync, rmSync, writeFileSync } from "node:fs";
import { tmpdir } from "node:os";
import { join } from "node:path";
import {
  BASE_URL,
  CLOCK_DIR_ENV,
  CLOCK_FILE_NAME,
  REPO_ROOT,
  STACK_CONFIRMED_ENV,
  STACK_NAME,
} from "./env";

const INTEGRATION_DIR = join(REPO_ROOT, "integration");
const STACK_PY = join(INTEGRATION_DIR, "stack.py");
// Only the E2E stack's app has it (docker-compose.e2e.yaml).
const CLOCK_VARIABLE = "VOCABKASTEN_CLOCK_OFFSET_FILE";

export type StackInfo = {
  project: string;
  port: number;
  base_url: string;
  keep_env: string;
  removal_command: string;
};

/**
 * Runs `stack.py e2e <command>`. With `capture`, stdout and stderr are returned; otherwise they go
 * to the terminal (used for `up`, which can take minutes).
 */
export function runStack(command: string, capture = true): SpawnSyncReturns<string> {
  const result = spawnSync(
    "uv",
    ["run", "--quiet", "--project", INTEGRATION_DIR, "python", STACK_PY, STACK_NAME, command],
    { cwd: REPO_ROOT, encoding: "utf8", stdio: capture ? ["ignore", "pipe", "pipe"] : "inherit" },
  );
  if ((result.error as NodeJS.ErrnoException | undefined)?.code === "ENOENT") {
    fail("uv is not installed: no `uv` command found. Install it as described in backend/README.md (Setup).");
  }
  return result;
}

/** Like runStack, but fails the run with the command's own one-line message unless it succeeded. */
function stackOk(command: string): string {
  const result = runStack(command);
  if (result.status !== 0) {
    fail(result.stderr.trim() || `\`stack.py ${STACK_NAME} ${command}\` exited ${result.status}`);
  }
  return result.stdout;
}

/** The stack's settings; the same in setup and teardown. */
export function stackInfo(): StackInfo {
  return JSON.parse(stackOk("info"));
}

export function keepStack(info: StackInfo): boolean {
  return !["", "0"].includes((process.env[info.keep_env] ?? "").trim());
}

/** The command that removes the kept stack and the clock folder. */
export function removalCommand(info: StackInfo, clockDir: string): string {
  return `${CLOCK_DIR_ENV}=${clockDir} ${info.removal_command} && rm -rf ${clockDir}`;
}

/** Removes the stack and then the clock folder, or keeps both with the keep variable. */
export function removeStackAndClock(info: StackInfo): boolean {
  const clockDir = process.env[CLOCK_DIR_ENV];
  if (keepStack(info)) {
    console.log(
      `${info.keep_env} is set, so the stack ${info.project} and the clock folder ${clockDir} are kept.\n` +
        `From the repo root, remove both with: ${removalCommand(info, clockDir ?? "")}`,
    );
    return true;
  }
  const down = runStack("down");
  if (down.status !== 0) console.error(down.stderr.trim());
  if (clockDir) rmSync(clockDir, { recursive: true, force: true });
  return down.status === 0;
}

/** Stops the run with only `message`: no stack trace, since nothing in the tests went wrong. */
function fail(message: string): never {
  const error = new Error(message);
  error.stack = message;
  throw error;
}

/** A new clock folder 0755 with the file 0644 at 0 seconds, set explicitly, not left to the umask. */
function createClockDir(): string {
  const dir = mkdtempSync(join(tmpdir(), "vocabkasten-e2e-clock-"));
  // mkdtemp makes it 0700, which the app's user (uid 1000) can't read when the host user is
  // another uid, as on GitHub's runners (1001).
  chmodSync(dir, 0o755);
  const file = join(dir, CLOCK_FILE_NAME);
  writeFileSync(file, "0", { mode: 0o644 });
  chmodSync(file, 0o644);
  return dir;
}

/** The guard: BASE_URL must be the port the vocabkasten-e2e app publishes, and its app the E2E app. */
function verifyStack(info: StackInfo): void {
  const actual = JSON.parse(stackOk("verify")) as { published: string; app_env_names: string[] };
  const expected = new URL(BASE_URL).host;
  if (actual.published !== expected) {
    fail(
      `Refusing to run: the base URL ${BASE_URL} is not the port the ${info.project} app publishes ` +
        `(\`docker compose -p ${info.project} port app 8000\` says ${actual.published || "nothing"}). No entry was deleted.`,
    );
  }
  if (!actual.app_env_names.includes(CLOCK_VARIABLE)) {
    fail(
      `Refusing to run: the ${info.project} app has no ${CLOCK_VARIABLE}, so it is not the E2E stack ` +
        `(docker-compose.e2e.yaml missing?). No entry was deleted.`,
    );
  }
}

export default function globalSetup() {
  // Only values this setup sets count: teardown removes the clock folder named here.
  delete process.env[STACK_CONFIRMED_ENV];
  delete process.env[CLOCK_DIR_ENV];
  const info = stackInfo();
  if (info.base_url !== BASE_URL) {
    fail(`Refusing to run: stack.py publishes the app on ${info.base_url}, but the tests would use ${BASE_URL}.`);
  }
  console.log(`E2E stack: ${info.project} on ${BASE_URL}`);
  stackOk("check");

  process.env[CLOCK_DIR_ENV] = createClockDir();
  try {
    const up = runStack("up", false);
    if (up.status !== 0) {
      // stack.py has printed why and removed the stack (or kept it with the keep variable).
      fail(`Could not start the E2E stack ${info.project} (stack.py exited ${up.status}); no tests ran.`);
    }
    verifyStack(info);
  } catch (error) {
    // Teardown doesn't run when global setup fails, so remove the stack and the clock folder here.
    removeStackAndClock(info);
    // Playwright still runs global teardown after a failed setup: nothing is left for it to do.
    delete process.env[CLOCK_DIR_ENV];
    throw error;
  }
  process.env[STACK_CONFIRMED_ENV] = BASE_URL;
}
