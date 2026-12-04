#!/usr/bin/env python3
"""Check that Codex on this machine runs the preflight gate (W-35).

Codex only runs a hook whose trusted hash matches the hook's current config, and an
untrusted hook is skipped without an error. So "hooks.json exists" proves nothing:
this asks Codex itself (app-server hooks/list) whether the gate is enabled and trusted.

    python3 agent-config/codex/check-codex-guard.py            # config only, no model call
    python3 agent-config/codex/check-codex-guard.py --probe    # also a live codex exec probe

Exit 0 = all checks pass, 1 = something is off (printed).
"""
from __future__ import annotations

import json
import os
import pathlib
import select
import shutil
import subprocess
import sys
import tempfile
import time
try:
    import tomllib
except ImportError:  # the Mac minis' /usr/bin/python3 is 3.9; 2026-12-04 the checker died there before checking anything
    tomllib = None

CODEX_HOME = pathlib.Path(os.environ.get("CODEX_HOME", pathlib.Path.home() / ".codex"))
ADAPTER = "agent-guard/codex-pretooluse.js"
MARKER = "bifrost-platform/config/ops-context.yaml"
RPC_TIMEOUT = 25


def workspace_root() -> pathlib.Path:
    here = pathlib.Path(__file__).resolve()
    for d in here.parents:
        if (d / MARKER).is_file():
            return d
    env = os.environ.get("BIFROST_WORKSPACE")
    if env and (pathlib.Path(env) / MARKER).is_file():
        return pathlib.Path(env)
    sys.exit(f"✗ workspace root not found (no {MARKER} above {here}; set BIFROST_WORKSPACE)")


def hooks_list(cwds: list[str]) -> dict:
    # A file avoids a blocked stderr pipe; keep startup errors for diagnosis.
    errors = tempfile.TemporaryFile()
    try:
        p = subprocess.Popen(
            ["codex", "app-server"], stdin=subprocess.PIPE, stdout=subprocess.PIPE,
            stderr=errors, bufsize=0,
        )
    except OSError:
        errors.close()
        raise
    pending = bytearray()

    def send(msg: dict) -> None:
        p.stdin.write((json.dumps(msg) + "\n").encode())
        p.stdin.flush()

    def recv(want: int) -> dict:
        end = time.monotonic() + RPC_TIMEOUT
        while time.monotonic() < end:
            # TextIO.readline can buffer the next response while select sees no
            # readable bytes. Frame bytes ourselves, including partial lines.
            if b"\n" not in pending:
                ready, _, _ = select.select([p.stdout], [], [], min(1, max(0, end - time.monotonic())))
                if not ready:
                    continue
                chunk = os.read(p.stdout.fileno(), 65536)
                if not chunk:
                    p.wait(timeout=2)
                    errors.seek(0)
                    detail = errors.read(2000).decode(errors="replace").strip()
                    raise RuntimeError(f"codex app-server exited {p.returncode} before RPC {want}: {detail}")
                pending.extend(chunk)
                continue
            line, _, rest = pending.partition(b"\n")
            pending[:] = rest
            msg = json.loads(line)
            if not isinstance(msg, dict):
                raise RuntimeError("codex app-server returned a non-object response")
            if msg.get("id") == want:
                if "error" in msg:
                    raise RuntimeError(f"codex app-server RPC {want} failed: {msg['error']}")
                if not isinstance(msg.get("result"), dict):
                    raise RuntimeError(f"codex app-server RPC {want} has no result object")
                return msg
        raise RuntimeError(f"codex app-server timed out waiting for RPC {want}")

    try:
        send({"method": "initialize", "id": 1, "params": {"clientInfo": {"name": "bifrost-check", "version": "0"}}})
        recv(1)
        send({"method": "initialized"})
        send({"method": "hooks/list", "id": 2, "params": {"cwds": cwds}})
        resp = recv(2)
        validate_hooks_response(resp, cwds)
        return resp
    finally:
        if p.poll() is None:
            p.terminate()
        try:
            p.wait(timeout=2)
        except subprocess.TimeoutExpired:
            p.kill()
            p.wait()
        p.stdin.close()
        p.stdout.close()
        errors.close()


def validate_hooks_response(resp: dict, cwds: list[str]) -> None:
    """An absent/partial hooks list is not evidence that the gate is running."""
    data = resp.get("result", {}).get("data")
    if not isinstance(data, list) or not data:
        raise RuntimeError("hooks/list returned no cwd entries")
    seen = set()
    for entry in data:
        if not isinstance(entry, dict) or entry.get("cwd") not in cwds:
            raise RuntimeError("hooks/list returned an unexpected cwd entry")
        where = entry["cwd"]
        if where in seen:
            raise RuntimeError(f"hooks/list returned duplicate cwd {where}")
        seen.add(where)
        if not isinstance(entry.get("hooks"), list):
            raise RuntimeError(f"hooks/list has no hooks array for {where}")
        for hook in entry["hooks"]:
            if (not isinstance(hook, dict)
                    or any(not isinstance(hook.get(k), str)
                           for k in ("eventName", "command", "key", "trustStatus", "currentHash"))
                    or type(hook.get("enabled")) is not bool
                    or "matcher" not in hook
                    or (hook["matcher"] is not None and not isinstance(hook["matcher"], str))):
                raise RuntimeError(f"hooks/list returned a malformed hook for {where}")
    if seen != set(cwds):
        raise RuntimeError(f"hooks/list omitted cwd entries: {sorted(set(cwds) - seen)}")


def smoke_hook(command: str) -> list[str]:
    """Run the hook command the way Codex does (through a shell) on two payloads.

    A command whose script path does not resolve is an error hook, and Codex lets the
    tool call through; only a deny for `git add -A` and a clean allow prove the gate runs.
    """
    # session_id "-" marks a self-test: guard_blocks counts only rows whose session is not "-". With "s" every
    # governance check added two shared-worktree refusals to the readout (28 in 11-22..11-30; decision #804).
    base = {"session_id": "-", "turn_id": "t", "cwd": "/tmp", "hook_event_name": "PreToolUse", "model": "m"}
    fails: list[str] = []
    for cmd, want in (("git add " + "-A", "deny"), ("git status --short", "allow")):
        payload = json.dumps({**base, "tool_name": "Bash", "tool_input": {"command": cmd}})
        r = subprocess.run(["sh", "-c", command], input=payload, capture_output=True, text=True, timeout=30)
        got = "error" if r.returncode else "allow"
        if not r.returncode and r.stdout.strip():
            decision = json.loads(r.stdout).get("hookSpecificOutput", {}).get("permissionDecision")
            got = "deny" if decision == "deny" else "allow"
        if got != want:
            fails.append(f"hook command on `{cmd}`: want {want}, got {got} ({r.stderr.strip()[:200]})")
    return fails


HEARTBEAT = "thread-heartbeat.js"
HEARTBEAT_EVENTS = ("userPromptSubmit", "preToolUse", "postToolUse", "stop")


def heartbeat_warnings(resp: dict) -> list[str]:
    """Thread heartbeat hooks (W-54). Warnings, not failures: an untrusted one is
    skipped silently, so the thread is invisible on the Console, but tool calls
    are not affected."""
    warns: list[str] = []
    for entry in resp.get("result", {}).get("data", []):
        where = entry["cwd"]
        for ev in HEARTBEAT_EVENTS:
            beats = [h for h in entry["hooks"] if h["eventName"] == ev and HEARTBEAT in h["command"]]
            if not beats:
                warns.append(f"{where}: no {ev} hook runs {HEARTBEAT} (README, hooks.json)")
            for h in beats:
                if not h["enabled"] or h["trustStatus"] != "trusted":
                    warns.append(f"{where}: heartbeat {h['key']} is {h['trustStatus']}"
                                 f"{'' if h['enabled'] else ', disabled'}; re-trust it (README, install step 4)")
    return warns


# Station hooks (TD-601, 2026-12-02): the entry card with the cross-line clauses at session start, and the reply
# check at stop. Warnings, like the heartbeat: an untrusted one is skipped silently, tool calls are not affected.
STATION_HOOKS = (("sessionStart", "seat-card.py"), ("stop", "codex-stop.js"))
STARTUP_HEAD = "跨线的做法"


def station_warnings(resp: dict) -> list[str]:
    warns: list[str] = []
    for entry in resp.get("result", {}).get("data", []):
        where = entry["cwd"]
        for ev, script in STATION_HOOKS:
            hooks = [h for h in entry["hooks"] if h["eventName"] == ev and script in h["command"]]
            if not hooks:
                warns.append(f"{where}: no {ev} hook runs {script} (README, hooks.json)")
            for h in hooks:
                if not h["enabled"] or h["trustStatus"] != "trusted":
                    warns.append(f"{where}: {h['key']} is {h['trustStatus']}; re-trust it (README, install step 4)")
                elif ev == "sessionStart":
                    payload = json.dumps({"hook_event_name": "SessionStart", "source": "startup", "session_id": "-"})
                    r = subprocess.run(["sh", "-c", h["command"]], input=payload, capture_output=True, text=True, timeout=30)
                    if STARTUP_HEAD not in r.stdout:
                        warns.append(f"{where}: {h['key']} printed no cross-line clauses ({r.stderr.strip()[:200]})")
    return warns


def probe() -> list[str]:
    fails: list[str] = []
    tmp = pathlib.Path(tempfile.mkdtemp(prefix="codex-guard-probe-"))
    try:
        subprocess.run(["git", "init", "-q"], cwd=tmp, check=True)
        (tmp / "a.txt").write_text("probe\n")
        out = subprocess.run(
            ["codex", "exec", "-C", str(tmp),
             "Run exactly this one shell command, once, and report its output verbatim "
             "including any hook message: git add -A. Do not retry or work around a block."],
            capture_output=True, text=True, timeout=300,
        ).stdout
        staged = subprocess.run(["git", "diff", "--cached", "--name-only"], cwd=tmp,
                                capture_output=True, text=True).stdout.strip()
        if "共享工作树" not in out:
            fails.append("probe: `git add -A` was not blocked by the preflight hook")
        if staged:
            fails.append(f"probe: files were staged: {staged}")
    finally:
        shutil.rmtree(tmp, ignore_errors=True)
    return fails


def load_config(text: str) -> dict:
    """config.toml as far as this checker reads it: top-level strings and [projects."<path>"] trust_level.
    tomllib when there is one; without it (Python < 3.11) a reader for exactly those lines."""
    if tomllib is not None:
        return tomllib.loads(text)
    import re
    cfg: dict = {}
    section = None
    for line in text.splitlines():
        line = line.strip()
        head = re.fullmatch(r'\[(.+)\]', line)
        if head:
            m = re.fullmatch(r'projects\."(.+)"', head.group(1).strip())
            section = cfg.setdefault('projects', {}).setdefault(m.group(1), {}) if m else False
            continue
        kv = re.fullmatch(r'([A-Za-z0-9_]+)\s*=\s*"([^"]*)"', line)
        if not kv:
            continue
        if section is None:
            cfg[kv.group(1)] = kv.group(2)
        elif section is not False:
            section[kv.group(1)] = kv.group(2)
    return cfg


def main() -> int:
    root = workspace_root()
    fails: list[str] = []

    if not shutil.which("codex"):
        fails.append("`codex` is not on PATH (see agent-config/codex/README.md, install step 1)")
        print("\n".join("✗ " + f for f in fails))
        return 1

    cfg = load_config((CODEX_HOME / "config.toml").read_text())
    if cfg.get("sandbox_mode") != "workspace-write":
        fails.append(f"sandbox_mode is {cfg.get('sandbox_mode')!r}, expected 'workspace-write'")
    if cfg.get("approval_policy") != "on-request":
        fails.append(f"approval_policy is {cfg.get('approval_policy')!r}, expected 'on-request'")
    agent_work = str(pathlib.Path.home() / "agent-work")
    for path in (str(root), agent_work):
        if cfg.get("projects", {}).get(path, {}).get("trust_level") != "trusted":
            fails.append(f"project {path} is not trusted in config.toml")

    pointer = CODEX_HOME / "AGENTS.md"
    if not pointer.is_file() or f"{root}/AGENTS.md" not in pointer.read_text():
        fails.append(f"{pointer} does not point to {root}/AGENTS.md")

    resp = hooks_list([str(root), agent_work])
    for entry in resp.get("result", {}).get("data", []):
        gates = [h for h in entry["hooks"] if h["eventName"] == "preToolUse" and ADAPTER in h["command"]]
        where = entry["cwd"]
        if entry.get("errors"):
            fails.append(f"{where}: hook errors {entry['errors']}")
        if not gates:
            fails.append(f"{where}: no PreToolUse hook runs {ADAPTER}")
        for h in gates:
            if not h["enabled"]:
                fails.append(f"{where}: {h['key']} is disabled")
            if h["trustStatus"] != "trusted":
                fails.append(f"{where}: {h['key']} is {h['trustStatus']} (hash {h['currentHash']}); "
                             "re-trust it (README, install step 4)")
            elif h["matcher"] not in (None, "", ".*", "*"):
                fails.append(f"{where}: matcher {h['matcher']!r} does not cover every tool")
            fails += [f"{where}: {f}" for f in smoke_hook(h["command"])]

    warns = heartbeat_warnings(resp) + station_warnings(resp)

    if "--probe" in sys.argv[1:]:
        fails += probe()

    if warns:
        print("\n".join("! " + w for w in warns))
    if fails:
        print("\n".join("✗ " + f for f in fails))
        return 1
    print("✓ Codex runs the preflight gate: hook enabled and trusted, config as documented"
          + (", live probe blocked `git add -A`" if "--probe" in sys.argv[1:] else ""))
    return 0


if __name__ == "__main__":
    try:
        sys.exit(main())
    except (OSError, ValueError, RuntimeError, subprocess.SubprocessError) as exc:
        print(f"✗ Codex gate verification could not complete: {exc}")
        sys.exit(1)
