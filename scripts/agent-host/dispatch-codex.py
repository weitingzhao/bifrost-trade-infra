#!/usr/bin/env python3
"""Register, observe and submit a codex exec run; never assert completion.

Run with --run-key, --session, --root, --node, --description JSON,
--report PATH, --state-dir DIR, --url URL, then -- CODEX_EXEC_ARGUMENTS.
Authentication is read from BIFROST_DISPATCH_TOKEN (never persisted or sent
as payload). Re-run the same invocation after a crash to observe the same
child and replay a durable pending event. A lost child is never relaunched
implicitly: its run remains Unconfirmed until explicitly reconciled with
`reconcile` and the same --url, --session, --run-key and --state-dir.

Collector mode (R5:5.5-12 S1-5; PLATFORM_COLLECTOR_TOKEN or
~/.config/bifrost/collector.token): registered as codex / <run key> / epoch 1,
every event naming it; local state keyed by that identity, not --session.
This file stays self-contained: it is copied and run alone. The child gets no
credential (child_env); Codex holds the child lock and is recorded in codex.json.
"""

from __future__ import annotations

import argparse
import fcntl
import hashlib
import json
import os
import re
import subprocess
import sys
import time
import urllib.error
import urllib.parse
import urllib.request
from pathlib import Path

# Kept here, not imported, as this file runs alone: the platform's session
# shape; credential-shaped names and the coordinator's namespaces never reach the child.
SESSION_RE = re.compile(r"[A-Za-z0-9][A-Za-z0-9._:-]{0,127}")
SECRET_NAME = re.compile(
    r"TOKEN|SECRET|PASSWORD|PASSWD|CREDENTIAL|COOKIE|PASSFILE|(^|_)(API_?)?KEY(_ID)?$|(^|_)AUTH($|_)|^KUBECONFIG$", re.I)
COORDINATOR_PREFIXES = ("AGENTRT_", "HANDIN_", "BIFROST_DISPATCH_")


def collector_token() -> str:
    """The collector token (collector_auth.collector_token, repeated so this file stands alone)."""
    if os.environ.get("PLATFORM_COLLECTOR_TOKEN", "").strip():
        return os.environ["PLATFORM_COLLECTOR_TOKEN"].strip()
    home = Path(os.environ.get("BIFROST_HOME_OVERRIDE") or Path.home())
    try:
        return (home / ".config" / "bifrost" / "collector.token").read_text(encoding="utf-8").split("\n")[0].strip()
    except (OSError, UnicodeDecodeError):
        return ""


def child_env(environ) -> dict:
    """The caller's environment minus credential-shaped names and the coordinator's namespaces;
    configuration (PLATFORM_HEARTBEAT_URL…) stays. Codex logs in from CODEX_HOME, not a variable."""
    return {k: v for k, v in environ.items() if not SECRET_NAME.search(k) and not k.startswith(COORDINATOR_PREFIXES)}


def process_start(pid: int) -> str:
    """Start time of the process under pid: /proc field 22, else ps; '' when none can be read."""
    try:
        stat = Path(f"/proc/{pid}/stat").read_text()
        return "proc:" + stat[stat.rindex(")") + 2:].split()[19]
    except (OSError, ValueError, IndexError):
        try:
            out = subprocess.run(["/bin/ps", "-o", "lstart=", "-p", str(pid)], capture_output=True, text=True, timeout=2)
        except (OSError, subprocess.TimeoutExpired):
            return ""
        return "ps:" + " ".join(out.stdout.split()) if out.returncode == 0 and out.stdout.strip() else ""


def digest(data: bytes) -> str:
    return "sha256:" + hashlib.sha256(data).hexdigest()


def atomic(path: Path, value: dict) -> None:
    tmp = path.with_suffix(".tmp")
    with tmp.open("w", encoding="utf-8") as stream:
        os.chmod(tmp, 0o600)
        json.dump(value, stream, sort_keys=True)
        stream.flush()
        os.fsync(stream.fileno())
    os.replace(tmp, path)
    fd = os.open(path.parent, os.O_RDONLY)
    try:
        os.fsync(fd)
    finally:
        os.close(fd)


class Client:
    def __init__(self, url: str, session: str, token: str):
        parsed = urllib.parse.urlsplit(url)
        if (
            parsed.scheme not in ("http", "https")
            or parsed.username
            or parsed.password
            or parsed.query
            or parsed.fragment
        ):
            raise ValueError(
                "url must be an HTTP(S) origin without credentials or query"
            )
        self.base = url.rstrip("/") + "/api/v1/agentrt"
        self.headers = {
            "Authorization": "Bearer " + token,
            "X-Bifrost-Session": session,
        }

        # Never forward the bearer token to a redirect target.
        class NoRedirect(urllib.request.HTTPRedirectHandler):
            def redirect_request(self, req, fp, code, msg, headers, newurl):
                return None

        self.opener = urllib.request.build_opener(NoRedirect)

    def request(self, method: str, path: str, body=None, *, raw=False):
        data = (
            body if raw else (json.dumps(body).encode() if body is not None else None)
        )
        headers = {**self.headers, "Content-Type": "application/json"}
        if raw:
            headers["X-Artifact-Kind"] = "other"
        req = urllib.request.Request(
            self.base + path, data=data, headers=headers, method=method
        )
        try:
            with self.opener.open(req, timeout=10) as reply:
                return json.load(reply)
        except urllib.error.HTTPError as exc:
            # A response can echo data; do not print it or the request headers.
            raise RuntimeError(
                f"platform refused {method} with HTTP {exc.code}"
            ) from None
        except (urllib.error.URLError, TimeoutError, OSError):
            raise RuntimeError("platform unavailable") from None


class EventJournal:
    """Persist an event before POST and replay its exact key/sequence on retry."""

    def __init__(self, client: Client, path: Path, state: dict, run_key: str, identity=None):
        self.client, self.path, self.state, self.run_key = client, path, state, run_key
        # A collector's events each name the identity the work was registered with.
        self.identity = dict(identity or {})
        self.route = "/external-work/" + urllib.parse.quote(state["id"], safe="")

    def deliver_pending(self):
        if "pending" not in self.state:
            return
        result = self.client.request("POST", self.route + "/events", self.state["pending"])
        self.state["seq"] = result["seq"]
        self.state.pop("pending")
        atomic(self.path, self.state)
        return result

    def event(self, kind, **fields):
        self.deliver_pending()
        seq = self.state["seq"] + 1
        self.state["pending"] = {
            "idempotency_key": f"{self.run_key}:{seq}",
            "seq": seq,
            "type": kind,
            **self.identity,
            **fields,
        }
        atomic(self.path, self.state)
        return self.deliver_pending()


def git(repo: str, *args: str) -> str:
    result = subprocess.run(
        ["git", "-C", repo, *args], capture_output=True, text=True, check=False
    )
    return result.stdout.strip() if result.returncode == 0 else ""


def child_active(directory: Path) -> bool:
    with (directory / "child.lock").open("a") as stream:
        try:
            fcntl.flock(stream, fcntl.LOCK_EX | fcntl.LOCK_NB)
        except BlockingIOError:
            return True
    return False


def supervise(directory: Path, lock_fd: int, repo: str, args: list[str]) -> int:
    # The lock is acquired by the parent and inherited across exec. No
    # resumed wrapper can race the launch before this durable receipt.
    try:
        # v 2: codex.json follows, its "pid" null until Codex is running.
        atomic(directory / "child.json", {"pid": os.getpid(), "v": 2})
        atomic(directory / "codex.json", {"pid": None})
        try:
            # Codex inherits the child lock: it stays held while Codex lives,
            # even if this supervisor is killed (reconcile reads it).
            child = subprocess.Popen(["codex", "exec", *args], cwd=repo, pass_fds=(lock_fd,))
        except OSError as exc:
            print(f"dispatch: cannot start codex (errno={exc.errno}): {exc.strerror}", file=sys.stderr, flush=True)
            code = 127
        else:
            atomic(directory / "codex.json", {"pid": child.pid, "started": process_start(child.pid)})
            code = child.wait()
        atomic(directory / "exit.json", {"exit_code": code})
        return code
    finally:
        os.close(lock_fd)


def codex_gone(directory: Path) -> tuple[bool, str]:
    """Whether the run's Codex process is provably gone, and why not when it is not."""
    if not (directory / "child.json").exists():
        return True, ""  # the supervisor never started, so neither did Codex
    if json.loads((directory / "child.json").read_text()).get("v") != 2:
        return False, "an older wrapper started the run and recorded no Codex process"
    if not (directory / "codex.json").exists():
        return True, ""  # written before Codex is started
    codex = json.loads((directory / "codex.json").read_text())
    pid, started = codex.get("pid"), codex.get("started", "")
    if not isinstance(pid, int):
        return False, "the supervisor died while starting Codex; whether it started cannot be told"
    now = process_start(pid)
    if started and now:
        return now != started, "Codex is still running"
    try:
        os.kill(pid, 0)
    except ProcessLookupError:
        return True, ""
    except PermissionError:  # alive under another user: not provably gone
        pass
    return False, "a process has Codex's pid and its start time cannot be compared"


def launch(directory: Path, args: list[str], repo: str) -> subprocess.Popen:
    with (directory / "child.lock").open("a") as child_lock:
        fcntl.flock(child_lock, fcntl.LOCK_EX | fcntl.LOCK_NB)
        env = child_env(os.environ)  # no token reaches Codex, in either mode
        return subprocess.Popen(
            [
                sys.executable,
                str(Path(__file__).resolve()),
                "--supervise",
                str(directory),
                str(child_lock.fileno()),
                repo,
                *args,
            ],
            pass_fds=(child_lock.fileno(),),
            start_new_session=True,
            env=env,
        )


def credentials(run_key: str):
    """The token and, in collector mode, the identity every write names."""
    collector = collector_token()
    if collector:
        if not SESSION_RE.fullmatch(run_key):
            raise ValueError("in collector mode the run key is the session: 1-128 of [A-Za-z0-9._:-]")
        return collector, {"vendor": "codex", "session": run_key, "epoch": 1}
    token = os.environ.get("BIFROST_DISPATCH_TOKEN", "")
    if not token:
        raise ValueError("BIFROST_DISPATCH_TOKEN is required")
    return token, None


def run_directory(options, identity=None) -> Path:
    # A collector's work is (platform, codex, run key, 1) whatever --session says, so its lock
    # and state are too: two callers cannot both launch it, nor two platforms share one.
    if identity:
        u = urllib.parse.urlsplit(options.url.strip())
        scope = f"{u.scheme.lower()}://{(u.hostname or '').lower()}:{u.port or {'https': 443}.get(u.scheme.lower(), 80)}"
        key = "collector\0" + scope + "\0" + identity["vendor"] + "\0" + identity["session"] + "\0" + str(identity["epoch"])
    else:
        key = options.session + "\0" + options.run_key
    return Path(options.state_dir) / hashlib.sha256(key.encode()).hexdigest()


def dispatch(options, args: list[str], *, interval=30.0, poll=0.2) -> int:
    token, identity = credentials(options.run_key)
    client = Client(options.url, options.session, token)
    run_dir = run_directory(options, identity)
    run_dir.mkdir(parents=True, exist_ok=True, mode=0o700)
    with (run_dir / "wrapper.lock").open("a") as wrapper_lock:
        try:
            fcntl.flock(wrapper_lock, fcntl.LOCK_EX | fcntl.LOCK_NB)
        except BlockingIOError:
            raise RuntimeError("another wrapper owns this run") from None
        path = run_dir / "state.json"
        description = Path(options.description).read_bytes()
        # Closed server schema is the payload allowlist. Command arguments,
        # environment, credentials and report contents are never uploaded.
        parsed = json.loads(description)
        allowed = {
            "v",
            "kind",
            "task",
            "executor",
            "provider",
            "repo",
            "branch",
            "acceptance_refs",
            "estimate_minutes",
        }
        if set(parsed) != allowed:
            raise ValueError(
                "description must contain exactly the external-work schema fields"
            )
        registration = registration_for(options.run_key, options.root, options.node, digest(description))
        if identity:
            # The server fixes a collector's run key to its identity (store.IdentityRunKey).
            registration["source_run_key"] = "codex:" + options.run_key + ":1"
            registration.update(identity)
        report = str(Path(options.report).resolve())
        repo = str(Path(options.repo).resolve())
        if path.exists():
            state = json.loads(path.read_text())
            if (
                state["registration"] != registration
                or state["report"] != report
                or state["repo"] != repo
            ):
                raise ValueError("run key already belongs to different content")
        else:
            state = {
                "registration": registration,
                "report": report,
                "repo": repo,
                "base_commit": git(repo, "rev-parse", "HEAD"),
                "seq": 0,
            }
            atomic(path, state)
        client.request(
            "PUT", "/artifacts/" + registration["artifact_id"], description, raw=True
        )
        out = client.request("POST", "/external-work", registration)
        state["id"] = out["external_work_id"]
        if identity and out.get("registered_at"):
            state["registered_at"] = out["registered_at"]
        atomic(path, state)
        journal = EventJournal(client, path, state, options.run_key, identity)
        event = journal.event
        journal.deliver_pending()
        current = client.request("GET", journal.route)
        state["seq"] = current["seq"]
        atomic(path, state)
        if current["state"] in ("Submitted", "Cancelled"):
            return int(state.get("exit_code", 0))
        if current["state"] == "Registered":
            event("started")
        child = None
        if not (run_dir / "exit.json").exists() and not child_active(run_dir):
            if state.get("launch_attempted") or (run_dir / "child.json").exists():
                raise RuntimeError(
                    "child disappeared without an exit receipt; run stays Unconfirmed; reconcile this run, do not relaunch"
                )
            # Persist intent before spawning: a crash before the supervisor's
            # receipt must not permit an implicit second launch on resume.
            state["launch_attempted"] = True
            atomic(path, state)
            child = launch(run_dir, args, repo)
        next_heartbeat = time.monotonic() + interval
        while not (run_dir / "exit.json").exists():
            if (
                (
                    (child is not None and child.poll() is not None)
                    or not child_active(run_dir)
                )
                and not (run_dir / "exit.json").exists()
            ):
                raise RuntimeError(
                    "child disappeared without an exit receipt; run stays Unconfirmed"
                )
            # Heartbeats require a durable startup acknowledgement. A stuck
            # or dead supervisor before child.json is not confirmed running.
            if (run_dir / "child.json").exists() and time.monotonic() >= next_heartbeat:
                try:
                    event("heartbeat")
                except RuntimeError as exc:
                    print(str(exc), file=sys.stderr)
                next_heartbeat = time.monotonic() + interval
            time.sleep(poll)
        if child is not None:
            child.wait()
        receipt = json.loads((run_dir / "exit.json").read_text())
        state["exit_code"] = receipt["exit_code"]
        atomic(path, state)
        result = {
            "exit_code": receipt["exit_code"],
            "report_path_digest": digest(report.encode()),
            "commit_shas": [],
        }
        if Path(report).is_file():
            result["report_digest"] = digest(Path(report).read_bytes())
        if state["base_commit"]:
            result["commit_shas"] = git(
                repo, "rev-list", "--max-count=100", state["base_commit"] + "..HEAD"
            ).splitlines()
        event("submitted", **result)
        return receipt["exit_code"]


def reconcile(options) -> int:
    """End, as cancelled and once, a run whose child vanished without exit.json: only when
    no wrapper holds it, nothing holds the child lock and its Codex is provably gone
    (codex_gone). Anything undecidable stays Unconfirmed. Uses the registration's token."""
    mine = {"vendor": "codex", "session": options.run_key, "epoch": 1}
    run_dir = run_directory(options, mine) if collector_token() and SESSION_RE.fullmatch(options.run_key) else None
    run_dir = run_dir if run_dir and (run_dir / "state.json").is_file() else run_directory(options)
    path = run_dir / "state.json"
    if not path.is_file():
        raise ValueError("no run with this session, run key and state dir")
    with (run_dir / "wrapper.lock").open("a") as wrapper_lock:
        try:
            fcntl.flock(wrapper_lock, fcntl.LOCK_EX | fcntl.LOCK_NB)
        except BlockingIOError:
            raise RuntimeError("a wrapper owns this run; it is not lost") from None
        state = json.loads(path.read_text())
        if state.get("reconciled") and "pending" not in state:
            print("reconcile: already ended; nothing sent", file=sys.stderr)
            return 0
        if "id" not in state:
            raise ValueError("the run was never registered; nothing to reconcile")
        if (run_dir / "exit.json").exists():
            raise ValueError("the run has an exit receipt; re-run the wrapper to submit it")
        if child_active(run_dir):
            raise RuntimeError("the child still holds its lock; it is running")
        gone, why = codex_gone(run_dir)
        if not gone:
            raise RuntimeError(why + "; the run stays Unconfirmed")
        registration = state["registration"]
        identity = {k: registration[k] for k in ("vendor", "session", "epoch") if k in registration} or None
        token = collector_token() if identity else os.environ.get("BIFROST_DISPATCH_TOKEN", "")
        if not token:
            raise ValueError("the token this run was registered with is not configured")
        client = Client(options.url, options.session, token)
        journal = EventJournal(client, path, state, options.run_key, identity)
        journal.deliver_pending()
        current = client.request("GET", journal.route)
        state["seq"] = current["seq"]
        atomic(path, state)
        if current["state"] not in ("Submitted", "Cancelled"):
            journal.event("cancelled")
        state["reconciled"] = True
        atomic(path, state)
        print("reconcile: run ended as cancelled", file=sys.stderr)
        return 0


def registration_for(run_key: str, root: str, node: str, artifact: str) -> dict:
    """The external-work registration body. A work id (TD-n, W-n, LANE-...) registers without a plan node
    (platform fa14d4c1); anything else is a plan node under root, as before."""
    out = {"idempotency_key": "register:" + run_key, "source_run_key": run_key, "artifact_id": artifact}
    if re.fullmatch(r"(TD|W)-\d+|LANE-[A-Za-z0-9_-]+", node):
        out["work_id"] = node
    else:
        out["root"], out["plan_node_id"] = root, node
    return out


def main_reconcile(argv) -> int:
    parser = argparse.ArgumentParser(prog="dispatch-codex.py reconcile", description=reconcile.__doc__)
    for name in ("url", "session", "run-key", "state-dir"):
        parser.add_argument("--" + name, required=True)
    options = parser.parse_args(argv)
    try:
        return reconcile(options)
    except (RuntimeError, ValueError, OSError) as exc:
        print(f"reconcile failed: {exc}", file=sys.stderr)
        return 1


def main() -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    for name in (
        "url",
        "session",
        "run-key",
        "root",
        "node",
        "description",
        "report",
        "state-dir",
    ):
        parser.add_argument("--" + name, required=True)
    parser.add_argument("--repo", default=".")
    parser.add_argument("args", nargs=argparse.REMAINDER)
    options = parser.parse_args()
    args = options.args[1:] if options.args[:1] == ["--"] else options.args
    try:
        return dispatch(options, args)
    except (RuntimeError, ValueError, OSError) as exc:
        print(f"dispatch failed: {exc}", file=sys.stderr)
        return 1


if __name__ == "__main__":
    if len(sys.argv) > 1 and sys.argv[1] == "--supervise":
        sys.exit(
            supervise(Path(sys.argv[2]), int(sys.argv[3]), sys.argv[4], sys.argv[5:])
        )
    if len(sys.argv) > 1 and sys.argv[1] == "reconcile":
        sys.exit(main_reconcile(sys.argv[2:]))
    sys.exit(main())
