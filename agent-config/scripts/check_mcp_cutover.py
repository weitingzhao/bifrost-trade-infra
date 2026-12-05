#!/usr/bin/env python3
"""MCP cutover ratchet.

- Only the server named bifrost-local may point at 127.0.0.1 / localhost.
- bifrost-approve is registered only on the Claude side (.mcp.json).
- bifrost-platform and bifrost-kubernetes must set MCP_WRITES=on (the at-merge state).
  Any other server that sets MCP_WRITES must also be on.
- Token env values stay interpolations. This script never prints those values.
- An entry with type http is a shared local server (2026-12-05): its url must be
  http://127.0.0.1:<port>/mcp with headersHelper shared/headers.sh <same port>, and
  the rules above apply to the env of the same-named entry in
  bifrost-platform/mcp/platform/shared/servers.json (the server keeps its token).

The default check reads .mcp.json. The workspace Cursor template
(cursor/mcp.servers.json) was deleted in cleanup wave 2 (2026-11-12); --cursor
still checks any other Cursor config by the same rules.

    python3 agent-config/scripts/check_mcp_cutover.py
    python3 agent-config/scripts/check_mcp_cutover.py --self-test
    python3 agent-config/scripts/check_mcp_cutover.py --cursor ~/.cursor/mcp.json
"""

from __future__ import annotations

import argparse
import json
import re
import sys
import tempfile
from pathlib import Path

PROD = "http://192.168.10.100:30876"
LOOPBACK = ("127.0.0.1", "localhost", "[::1]")
WRITE_SWITCH = ("bifrost-platform", "bifrost-kubernetes")
AGENT_CONFIG = Path(__file__).resolve().parents[1]
SHARED = AGENT_CONFIG.parents[1] / "bifrost-platform" / "mcp" / "platform" / "shared" / "servers.json"
SHARED_URL = re.compile(r"^http://127\.0\.0\.1:(\d{2,5})/mcp$")


def shared_env(path: Path, name: str, spec: dict, shared: dict | None, errors: list[str]) -> dict | None:
    """The env a type-http entry runs with: its shared server's, after checking the entry points at it."""
    m = SHARED_URL.match(str(spec.get("url") or ""))
    if not m:
        errors.append(f"{path}: {name} url must be http://127.0.0.1:<port>/mcp")
        return None
    port = m.group(1)
    helper = str(spec.get("headersHelper") or "").split()
    if len(helper) != 2 or not helper[0].endswith("/shared/headers.sh") or helper[1] != port:
        errors.append(f"{path}: {name} headersHelper must be shared/headers.sh {port}")
    if "env" in spec:
        errors.append(f"{path}: {name} is shared: its env lives in shared/servers.json")
    if shared is None:
        errors.append(f"{path}: {name} is shared but {SHARED} is missing")
        return None
    entry = shared.get(name)
    if not isinstance(entry, dict):
        errors.append(f"{path}: {name} is shared but has no entry in shared/servers.json")
        return None
    if str(entry.get("port")) != port:
        errors.append(f"{path}: {name} port {port} differs from shared/servers.json ({entry.get('port')})")
    env = entry.get("env") or {}
    return env if isinstance(env, dict) else None


def blob(server: dict) -> str:
    parts: list[str] = []
    command = server.get("command")
    if command is not None:
        parts.append(str(command))
    for arg in server.get("args") or []:
        parts.append(str(arg))
    env = server.get("env") or {}
    if isinstance(env, dict):
        for key, value in env.items():
            parts.append(f"{key}={value}")
    return "\n".join(parts)


def check_servers(path: Path, role: str, data: dict, shared: dict | None = None) -> list[str]:
    errors: list[str] = []
    servers = data.get("mcpServers")
    if not isinstance(servers, dict):
        return [f"{path}: mcpServers missing"]
    names = set(servers)
    if role == "claude":
        if "bifrost-approve" not in names:
            errors.append(f"{path}: Claude config is missing bifrost-approve")
        if "bifrost-local" not in names:
            errors.append(f"{path}: Claude config is missing bifrost-local")
    elif "bifrost-approve" in names:
        errors.append(f"{path}: bifrost-approve is Claude-only")

    for name, spec in servers.items():
        if not isinstance(spec, dict):
            errors.append(f"{path}: {name} is not an object")
            continue
        if spec.get("type") == "http":
            env = shared_env(path, name, spec, shared, errors)
            if env is None:
                continue
            spec = {"env": env}
        text = blob(spec)
        loopback = any(host in text for host in LOOPBACK)
        if loopback and name != "bifrost-local":
            errors.append(f"{path}: {name} points at loopback")
        if name == "bifrost-local" and "127.0.0.1" not in text:
            errors.append(f"{path}: bifrost-local must point at 127.0.0.1")
        env = spec.get("env") or {}
        if not isinstance(env, dict):
            errors.append(f"{path}: {name} env is not an object")
            continue
        url = env.get("PLATFORM_API_URL")
        if isinstance(url, str):
            if name == "bifrost-local":
                if url.rstrip("/") != "http://127.0.0.1:8780":
                    errors.append(f"{path}: bifrost-local PLATFORM_API_URL must be http://127.0.0.1:8780")
            elif url.rstrip("/") != PROD:
                errors.append(f"{path}: {name} PLATFORM_API_URL must be {PROD}")
        for key, value in env.items():
            if not str(key).endswith("_TOKEN"):
                continue
            if not isinstance(value, str) or not value.startswith("${"):
                errors.append(f"{path}: {name} {key} must be an env interpolation, not a literal")
        if name == "bifrost-approve":
            if env.get("PLATFORM_TOKEN_ENV_KEY") != "PLATFORM_ADMIN_TOKEN":
                errors.append(f"{path}: bifrost-approve must pin PLATFORM_TOKEN_ENV_KEY=PLATFORM_ADMIN_TOKEN")
            if env.get("MCP_BRIDGE_FOCUS") != "approve":
                errors.append(f"{path}: bifrost-approve must set MCP_BRIDGE_FOCUS=approve")
        writes = env.get("MCP_WRITES")
        if name in WRITE_SWITCH and writes != "on":
            errors.append(f"{path}: {name} MCP_WRITES must be on")
        elif writes is not None and writes != "on":
            errors.append(f"{path}: {name} MCP_WRITES must be on")
    return errors


def load(path: Path) -> dict:
    return json.loads(path.read_text())


def check_paths(pairs: list[tuple[Path, str]], shared_path: Path = SHARED) -> list[str]:
    errors: list[str] = []
    shared = load(shared_path) if shared_path.is_file() else None
    for path, role in pairs:
        if not path.is_file():
            errors.append(f"missing {path}")
            continue
        try:
            data = load(path)
        except json.JSONDecodeError as exc:
            errors.append(f"{path}: invalid json ({exc})")
            continue
        errors.extend(check_servers(path, role, data, shared))
    return errors


def default_pairs(extra_cursor: list[Path]) -> list[tuple[Path, str]]:
    pairs = [(AGENT_CONFIG / ".mcp.json", "claude")]
    pairs.extend((path, "cursor") for path in extra_cursor)
    return pairs


def self_test() -> int:
    with tempfile.TemporaryDirectory() as tmp:
        root = Path(tmp)
        good_claude = {
            "mcpServers": {
                "bifrost-platform": {
                    "command": "npx",
                    "args": ["tsx", "index.ts"],
                    "env": {
                        "PLATFORM_API_URL": PROD,
                        "PLATFORM_OPERATOR_TOKEN": "${PLATFORM_OPERATOR_TOKEN:-}",
                        "MCP_WRITES": "on",
                    },
                },
                "bifrost-local": {
                    "command": "npx",
                    "args": ["tsx", "index.ts"],
                    "env": {"PLATFORM_API_URL": "http://127.0.0.1:8780"},
                },
                "bifrost-approve": {
                    "command": "npx",
                    "args": ["tsx", "index.ts"],
                    "env": {
                        "PLATFORM_API_URL": PROD,
                        "PLATFORM_ADMIN_TOKEN": "${PLATFORM_ADMIN_TOKEN:-}",
                        "PLATFORM_TOKEN_ENV_KEY": "PLATFORM_ADMIN_TOKEN",
                        "MCP_BRIDGE_FOCUS": "approve",
                    },
                },
            }
        }
        good_cursor = {
            "mcpServers": {
                "bifrost-platform": good_claude["mcpServers"]["bifrost-platform"],
                "bifrost-local": good_claude["mcpServers"]["bifrost-local"],
            }
        }
        claude = root / "claude.json"
        cursor = root / "cursor.json"
        claude.write_text(json.dumps(good_claude))
        cursor.write_text(json.dumps(good_cursor))
        ok = check_paths([(claude, "claude"), (cursor, "cursor")])
        if ok:
            print("self-test failed on the good fixture:", ok)
            return 1

        bad_cursor = json.loads(json.dumps(good_cursor))
        bad_cursor["mcpServers"]["bifrost-approve"] = good_claude["mcpServers"]["bifrost-approve"]
        cursor.write_text(json.dumps(bad_cursor))
        bad = check_paths([(cursor, "cursor")])
        if not any("Claude-only" in item for item in bad):
            print("self-test did not catch bifrost-approve on the cursor side:", bad)
            return 1

        bad_loop = json.loads(json.dumps(good_claude))
        bad_loop["mcpServers"]["bifrost-platform"]["env"]["PLATFORM_API_URL"] = "http://127.0.0.1:8780"
        claude.write_text(json.dumps(bad_loop))
        looped = check_paths([(claude, "claude")])
        if not any("loopback" in item for item in looped):
            print("self-test did not catch loopback on a non-local server:", looped)
            return 1

        leaked = json.loads(json.dumps(good_claude))
        leaked["mcpServers"]["bifrost-approve"]["env"]["PLATFORM_ADMIN_TOKEN"] = "not-an-interpolation"
        claude.write_text(json.dumps(leaked))
        leak = check_paths([(claude, "claude")])
        if not any("interpolation" in item for item in leak):
            print("self-test did not catch a literal token:", leak)
            return 1

        writes_off = json.loads(json.dumps(good_claude))
        writes_off["mcpServers"]["bifrost-platform"]["env"]["MCP_WRITES"] = "off"
        claude.write_text(json.dumps(writes_off))
        off = check_paths([(claude, "claude")])
        if not any("MCP_WRITES" in item for item in off):
            print("self-test did not catch MCP_WRITES=off:", off)
            return 1

        missing = json.loads(json.dumps(good_claude))
        del missing["mcpServers"]["bifrost-platform"]["env"]["MCP_WRITES"]
        claude.write_text(json.dumps(missing))
        gone = check_paths([(claude, "claude")])
        if not any("MCP_WRITES" in item for item in gone):
            print("self-test did not catch a missing MCP_WRITES:", gone)
            return 1

        bridge = json.loads(json.dumps(good_cursor))
        bridge["mcpServers"]["bifrost-kubernetes-bridge"] = {
            "command": "npx",
            "args": ["tsx", "index.ts"],
            "env": {
                "PLATFORM_API_URL": PROD,
                "PLATFORM_OPERATOR_TOKEN": "${PLATFORM_OPERATOR_TOKEN:-}",
                "MCP_BRIDGE_FOCUS": "kubernetes",
                "MCP_WRITES": "off",
            },
        }
        cursor.write_text(json.dumps(bridge))
        bridged = check_paths([(cursor, "cursor")])
        if not any("MCP_WRITES" in item for item in bridged):
            print("self-test did not catch MCP_WRITES=off on a bridge server:", bridged)
            return 1
        # 2026-12-05 shared servers: an http entry is checked against shared/servers.json.
        servers = root / "servers.json"
        servers.write_text(json.dumps({"bifrost-platform": {"port": 8801, "env": {"PLATFORM_API_URL": PROD, "MCP_WRITES": "on", "PLATFORM_TOKEN_ENV_KEY": "PLATFORM_OPERATOR_TOKEN"}},
                                       "bifrost-local": {"port": 8807, "env": {"PLATFORM_API_URL": "http://127.0.0.1:8780"}}}))
        shared_ok = json.loads(json.dumps(good_claude))
        for name, port in (("bifrost-platform", 8801), ("bifrost-local", 8807)):
            shared_ok["mcpServers"][name] = {"type": "http", "url": f"http://127.0.0.1:{port}/mcp", "headersHelper": f"${{BIFROST_WORKSPACE:-.}}/bifrost-platform/mcp/platform/shared/headers.sh {port}"}
        claude.write_text(json.dumps(shared_ok))
        fine = check_paths([(claude, "claude")], servers)
        if fine:
            print("self-test failed on the shared fixture:", fine)
            return 1
        servers.write_text(json.dumps({"bifrost-platform": {"port": 8801, "env": {"PLATFORM_API_URL": PROD, "MCP_WRITES": "off"}},
                                       "bifrost-local": {"port": 8807, "env": {"PLATFORM_API_URL": PROD}}}))
        shared_bad = check_paths([(claude, "claude")], servers)
        if not any("MCP_WRITES" in item for item in shared_bad) or not any("bifrost-local" in item for item in shared_bad):
            print("self-test did not check the shared server's env:", shared_bad)
            return 1
        wrong_port = json.loads(json.dumps(shared_ok))
        wrong_port["mcpServers"]["bifrost-platform"]["headersHelper"] = "x/shared/headers.sh 8802"
        claude.write_text(json.dumps(wrong_port))
        if not any("headersHelper" in item for item in check_paths([(claude, "claude")], servers)):
            print("self-test did not catch a headersHelper on another port")
            return 1
    print("self-test ok")
    return 0


def main() -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--self-test", action="store_true")
    parser.add_argument("--cursor", action="append", default=[], type=Path, help="a Cursor MCP config to check as well")
    args = parser.parse_args()
    if args.self_test:
        return self_test()
    errors = check_paths(default_pairs(args.cursor))
    if errors:
        print(f"mcp cutover check failed ({len(errors)})")
        for item in errors:
            print(f"  - {item}")
        return 1
    print("mcp cutover check ok")
    return 0


if __name__ == "__main__":
    sys.exit(main())
