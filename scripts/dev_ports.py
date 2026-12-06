"""Pick free local dev ports and start each service on them.

`mise run dev` calls `resolve` once. It picks a free port for every service,
starting at the default and counting up, and writes the result to
`.dev-ports.json` at the repository root. Each service task then calls
`run <service>`, which reads that file and points the service at the other
services' ports. A busy port therefore never stops the stack.

Commands:
    resolve                  Pick ports for all services; write the state file.
    run backend|frontend     Start the service through Infisical with the ports.
    exec backend|frontend    Internal: runs inside Infisical, applies overrides.
    get <name>               Print one port (redis, smtp, mailpit_ui, ...).
    show                     Print the current ports.

Stdlib only: mise runs it with the backend venv Python on macOS and Windows.
"""

from __future__ import annotations

import json
import os
import shutil
import socket
import subprocess
import sys
from pathlib import Path
from urllib.parse import urlsplit, urlunsplit

ROOT = Path(__file__).resolve().parent.parent
STATE = ROOT / ".dev-ports.json"

DEFAULTS = {
    "backend": 8000,
    "frontend": 3000,
    "redis": 6379,
    "smtp": 1025,
    "mailpit_ui": 8025,
}
MAX_TRIES = 50
LOCAL_HOSTS = {"localhost", "127.0.0.1", "::1", "0.0.0.0"}  # noqa: S104 — host names to match, never bound
MAILPIT_CONTAINER = "gg-selling-ez-mailpit"
REDIS_CONTAINER = "gg-selling-ez-redis"


# --- Port probes ------------------------------------------------------------


def _listening(port: int) -> bool:
    """True when something accepts connections on the port (IPv4 or IPv6)."""
    for family, host in ((socket.AF_INET, "127.0.0.1"), (socket.AF_INET6, "::1")):
        try:
            with socket.socket(family, socket.SOCK_STREAM) as sock:
                sock.settimeout(0.3)
                if sock.connect_ex((host, port)) == 0:
                    return True
        except OSError:
            continue
    return False


def _bindable(port: int) -> bool:
    try:
        with socket.socket(socket.AF_INET, socket.SOCK_STREAM) as sock:
            sock.bind(("127.0.0.1", port))
        return True
    except OSError:
        return False


def port_free(port: int) -> bool:
    return not _listening(port) and _bindable(port)


def find_free(start: int, taken: set[int]) -> int:
    for port in range(start, start + MAX_TRIES):
        if port not in taken and port_free(port):
            return port
    raise SystemExit(f"❌ No free port found in {start}-{start + MAX_TRIES - 1}")


def _is_redis(port: int) -> bool:
    try:
        with socket.create_connection(("127.0.0.1", port), timeout=0.5) as sock:
            sock.sendall(b"PING\r\n")
            return sock.recv(16).startswith(b"+PONG")
    except OSError:
        return False


def _docker_ports(container: str) -> dict[int, int]:
    """Map container port -> host port for a running container, or {}."""
    if not shutil.which("docker"):
        return {}
    try:
        out = subprocess.run(  # noqa: S603 — fixed argv, local dev tool
            ["docker", "port", container],  # noqa: S607
            capture_output=True,
            text=True,
            timeout=5,
            check=False,
        ).stdout
    except (OSError, subprocess.SubprocessError):
        return {}
    mapping: dict[int, int] = {}
    for line in out.splitlines():
        # "1025/tcp -> 0.0.0.0:1025"
        try:
            left, right = line.split("->")
            mapping[int(left.split("/")[0])] = int(right.rsplit(":", 1)[1])
        except (ValueError, IndexError):
            continue
    return mapping


# --- State ------------------------------------------------------------------


def load() -> dict | None:
    try:
        return json.loads(STATE.read_text())
    except (OSError, ValueError):
        return None


def save(ports: dict) -> None:
    STATE.write_text(json.dumps(ports, indent=2) + "\n")


def resolve() -> dict:
    taken: set[int] = set()
    ports: dict[str, int] = {}

    # Redis: reuse a Redis that already answers (ours or a native one).
    redis_port = DEFAULTS["redis"]
    docker_redis = _docker_ports(REDIS_CONTAINER).get(6379)
    if docker_redis and _is_redis(docker_redis):
        redis_port = docker_redis
    elif not _is_redis(redis_port):
        redis_port = find_free(redis_port, taken)
    ports["redis"] = redis_port
    taken.add(redis_port)

    # Mailpit: reuse the running container's published ports.
    mailpit = _docker_ports(MAILPIT_CONTAINER)
    if mailpit.get(1025) and mailpit.get(8025):
        ports["smtp"], ports["mailpit_ui"] = mailpit[1025], mailpit[8025]
    else:
        ports["smtp"] = find_free(DEFAULTS["smtp"], taken)
        taken.add(ports["smtp"])
        ports["mailpit_ui"] = find_free(DEFAULTS["mailpit_ui"], taken)
    taken.update((ports["smtp"], ports["mailpit_ui"]))

    for name in ("backend", "frontend"):
        ports[name] = find_free(DEFAULTS[name], taken)
        taken.add(ports[name])

    save(ports)
    return ports


def current() -> dict:
    """The saved ports, or a fresh set when none are saved."""
    ports = load()
    if not ports or any(key not in ports for key in DEFAULTS):
        ports = resolve()
    return ports


def show(ports: dict) -> None:
    moved = [name for name, port in ports.items() if port != DEFAULTS.get(name)]
    print("🔌 Dev ports" + (f" (moved: {', '.join(moved)})" if moved else ""))
    print(f"   Frontend  http://localhost:{ports['frontend']}")
    print(f"   Backend   http://localhost:{ports['backend']}/docs")
    print(f"   Redis     localhost:{ports['redis']}")
    print(f"   Mailpit   SMTP localhost:{ports['smtp']} · UI http://localhost:{ports['mailpit_ui']}")


# --- Service launch ---------------------------------------------------------


def _is_local(url: str | None) -> bool:
    if not url:
        return True
    return (urlsplit(url).hostname or "") in LOCAL_HOSTS


def _with_port(url: str, port: int) -> str:
    parts = urlsplit(url)
    host = parts.hostname or "localhost"
    netloc = parts.netloc.rsplit("@", 1)[0] + "@" if "@" in parts.netloc else ""
    return urlunsplit((parts.scheme, f"{netloc}{host}:{port}", parts.path, parts.query, parts.fragment))


def _claim(ports: dict, name: str) -> int:
    """Return the service's port; move it when a stray process took it."""
    port = ports[name]
    if not port_free(port):
        others = {p for key, p in ports.items() if key != name}
        new_port = find_free(DEFAULTS[name], others)
        print(f"⚠️  Port {port} is busy — {name} moves to {new_port}")
        ports[name] = new_port
        save(ports)
    return ports[name]


def backend_env(ports: dict) -> dict:
    """Overrides applied on top of the Infisical secrets.

    Only local URLs change. A remote Redis or SMTP server keeps its address.
    """
    env: dict[str, str] = {}
    if _is_local(os.environ.get("FRONTEND_URL")):
        env["FRONTEND_URL"] = f"http://localhost:{ports['frontend']}"
    redis_url = os.environ.get("REDIS_URL")
    if _is_local(redis_url):
        env["REDIS_URL"] = _with_port(redis_url or "redis://localhost", ports["redis"])
    if os.environ.get("SMTP_HOST") in LOCAL_HOSTS:
        env["SMTP_PORT"] = str(ports["smtp"])
    return env


def frontend_env(ports: dict) -> dict:
    api_url = os.environ.get("NEXT_PUBLIC_API_URL")
    if not _is_local(api_url):
        return {}
    return {"NEXT_PUBLIC_API_URL": f"http://localhost:{ports['backend']}"}


def _exec(cmd: list[str], cwd: Path, extra_env: dict | None = None) -> None:
    env = {**os.environ, **(extra_env or {})}
    exe = shutil.which(cmd[0], path=env.get("PATH")) or cmd[0]
    os.chdir(cwd)
    if os.name == "nt":
        # Windows has no real exec: run as a child and pass the exit code on.
        raise SystemExit(subprocess.call([exe, *cmd[1:]], env=env))  # noqa: S603 — argv built here
    os.execvpe(exe, [exe, *cmd[1:]], env)  # noqa: S606 — argv built here


def run(service: str) -> None:
    """Start the service under Infisical; `exec` then applies the overrides.

    The overrides are applied after Infisical injects its secrets, so the
    resolved ports win over the static localhost URLs stored in Infisical.
    """
    ports = current()
    port = _claim(ports, service)
    print(f"🔌 {service} → http://localhost:{port}")
    path = "/Backend" if service == "backend" else "/Frontend"
    cwd = ROOT / service
    _exec(
        ["infisical", "run", "--env=dev", f"--path={path}", "--", sys.executable, __file__, "exec", service],
        cwd,
    )


def exec_service(service: str) -> None:
    ports = current()
    port = str(ports[service])
    if service == "backend":
        overrides = backend_env(ports)
        cmd = [
            "uv", "run", "uvicorn", "main:app",
            "--host", "127.0.0.1", "--port", port,
            "--reload", "--timeout-graceful-shutdown", "5",
        ]  # fmt: skip
        _exec(cmd, ROOT / "backend", overrides)
    else:
        overrides = {**frontend_env(ports), "PORT": port}
        if ports[service] != DEFAULTS[service]:
            # Another `next dev` may own `.next` (frontend/next.config.ts).
            # Its own tsconfig too: Next adds `<distDir>/types` to the
            # tsconfig `include`, and the tracked tsconfig.json must not change.
            dist = f".next/dev-{port}"
            # Kept out of the build folder: `next dev` empties it on start.
            ts_rel = f"node_modules/.cache/dev-ports/tsconfig.{port}.json"
            tsconfig = ROOT / "frontend" / ts_rel
            tsconfig.parent.mkdir(parents=True, exist_ok=True)
            tsconfig.write_text(
                json.dumps(
                    {
                        "extends": "../../../tsconfig.json",
                        # Next resolves `paths` (the `@/` alias) from here.
                        "compilerOptions": {"baseUrl": "../../.."},
                        "include": [
                            "../../../next-env.d.ts",
                            "../../../**/*.ts",
                            "../../../**/*.tsx",
                            f"../../../{dist}/types/**/*.ts",
                        ],
                        "exclude": ["../../../node_modules"],
                    },
                    indent=2,
                )
                + "\n"
            )
            overrides["NEXT_DIST_DIR"] = dist
            overrides["NEXT_TSCONFIG_PATH"] = ts_rel
        _exec(["bun", "run", "next", "dev", "--port", port], ROOT / "frontend", overrides)


def main(argv: list[str]) -> None:
    if not argv:
        raise SystemExit(__doc__)
    command, *rest = argv
    if command == "resolve":
        show(resolve())
    elif command == "show":
        show(current())
    elif command == "get" and rest:
        # Read only: `stop` must never pick new ports.
        print({**DEFAULTS, **(load() or {})}[rest[0]])
    elif command == "run" and rest and rest[0] in ("backend", "frontend"):
        run(rest[0])
    elif command == "exec" and rest and rest[0] in ("backend", "frontend"):
        exec_service(rest[0])
    else:
        raise SystemExit(__doc__)


if __name__ == "__main__":
    main(sys.argv[1:])
