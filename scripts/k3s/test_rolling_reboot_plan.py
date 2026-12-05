"""Plan order for scripts/k3s/rolling-reboot.sh. No live cluster, no SSH.

kubectl and ssh are stubs. The stub's CNPG answers are the only source of the
primary node; the node role is not.
"""

from __future__ import annotations

import json
import os
import re
import shutil
import stat
import subprocess
import tempfile
import textwrap
import unittest
from pathlib import Path

ROOT = Path(__file__).resolve().parents[2]
SCRIPT = ROOT / "scripts" / "k3s" / "rolling-reboot.sh"

NODE_RE = re.compile(r"^node \d+/\d+ (\S+) role=(\S+)\s*$", re.M)

ORDER_PRIMARY_ON_02 = [
    ("ubt-k3s-05", "general"),
    ("ubt-k3s-01", "control-plane"),
    ("ubt-k3s-04", "data"),
    ("ubt-k3s-02", "prod"),
]
ORDER_PRIMARY_ON_04 = [
    ("ubt-k3s-05", "general"),
    ("ubt-k3s-01", "control-plane"),
    ("ubt-k3s-02", "prod"),
    ("ubt-k3s-04", "data"),
]

KUBECTL_STUB = textwrap.dedent(
    '''\
    #!/usr/bin/env python3
    import json, os, sys

    args = sys.argv[1:]
    log_path = os.environ["STUB_LOG"]
    state_path = os.environ["FAKE_STATE"]
    with open(log_path, "a", encoding="utf-8") as fh:
        fh.write(" ".join(args) + "\\n")

    def initial():
        primary_pod = os.environ.get("FAKE_PRIMARY_POD", "bifrost-postgres-1")
        primary_node = os.environ["FAKE_PRIMARY_NODE"]
        replica_pod = os.environ.get("FAKE_REPLICA_POD", "bifrost-postgres-3")
        replica_node = os.environ.get("FAKE_REPLICA_NODE", "ubt-k3s-04")
        include = os.environ.get("FAKE_INCLUDE_REPLICA", "1") == "1"
        lag = float(os.environ.get("FAKE_LAG", "0"))
        pods = {primary_pod: primary_node}
        roles = {primary_pod: "primary"}
        lags = {}
        if include:
            pods[replica_pod] = replica_node
            roles[replica_pod] = "replica"
            lags[replica_pod] = lag
        return {
            "primary_pod": primary_pod,
            "target": primary_pod,
            "pods": pods,
            "roles": roles,
            "instances": int(os.environ.get("FAKE_INSTANCES", "2")),
            "ready": int(os.environ.get("FAKE_READY", "2")),
            "phase": "Cluster in healthy state",
            "lag": lags,
            "move_after_drains": int(os.environ.get("FAKE_MOVE_AFTER_DRAINS", "0")),
            "move_to": os.environ.get("FAKE_MOVE_TO", ""),
            "drains": 0,
            "node_gets": {},
        }

    def load():
        if os.path.exists(state_path) and os.path.getsize(state_path) > 0:
            with open(state_path, encoding="utf-8") as fh:
                return json.load(fh)
        state = initial()
        save(state)
        return state

    def save(state):
        tmp = state_path + ".tmp"
        with open(tmp, "w", encoding="utf-8") as fh:
            json.dump(state, fh)
        os.replace(tmp, state_path)

    def opt(flag):
        if flag in args:
            i = args.index(flag)
            if i + 1 < len(args):
                return args[i + 1]
        return ""

    def pod_items(state):
        items = []
        for name, node in state["pods"].items():
            items.append({
                "metadata": {
                    "name": name,
                    "labels": {
                        "cnpg.io/cluster": "bifrost-postgres",
                        "cnpg.io/instanceRole": state["roles"][name],
                    },
                },
                "spec": {"nodeName": node},
                "status": {
                    "phase": "Running",
                    "conditions": [{"type": "Ready", "status": "True"}],
                },
            })
        return {"items": items}

    def lag_line(value):
        number = float(value)
        shown = str(int(number)) if number.is_integer() else str(number)
        return "streaming|" + shown

    state = load()
    cmd = args[0] if args else ""

    if cmd in ("delete", "apply", "patch", "replace", "scale"):
        sys.exit(97)

    if cmd == "cordon" and os.environ.get("FAKE_FAIL_CORDON") == "1":
        sys.exit(99)

    if cmd == "cordon":
        sys.exit(0)

    if cmd == "uncordon":
        sys.exit(0)

    if cmd == "drain":
        state["drains"] = int(state.get("drains") or 0) + 1
        move_after = int(state.get("move_after_drains") or 0)
        move_to = state.get("move_to") or ""
        if move_after and state["drains"] == move_after and move_to:
            state["pods"][state["primary_pod"]] = move_to
        save(state)
        sys.exit(0)

    if cmd == "cnpg" and "promote" in args:
        inst = args[-1]
        if inst not in state["pods"]:
            sys.exit(1)
        state["primary_pod"] = inst
        state["target"] = inst
        for name in list(state["roles"]):
            if name == inst:
                state["roles"][name] = "primary"
                state["lag"].pop(name, None)
            else:
                state["roles"][name] = "replica"
                state["lag"][name] = 0
        save(state)
        sys.exit(0)

    if cmd == "exec":
        sql = args[-1]
        if "application_name = '" in sql:
            name = sql.split("application_name = '", 1)[1].split("'", 1)[0]
            if state["roles"].get(name) == "replica" and name in state["lag"]:
                print(lag_line(state["lag"][name]))
        else:
            for name in sorted(n for n, role in state["roles"].items() if role == "replica"):
                print(lag_line(state["lag"].get(name, 0)))
        sys.exit(0)

    # Running CI pods on a node (rolling-reboot.sh wait_cicd_pods): FAKE_CICD_RUNNING
    # pods for the first FAKE_CICD_POLLS polls, then none.
    if cmd == "get" and len(args) > 1 and args[1] == "pods" and "cicd" in args:
        polls = int(state.get("cicd_polls") or 0) + 1
        state["cicd_polls"] = polls
        save(state)
        if polls <= int(os.environ.get("FAKE_CICD_POLLS", "0")):
            for i in range(int(os.environ.get("FAKE_CICD_RUNNING", "0"))):
                print("pod/ci-run-%d" % i)
        sys.exit(0)

    if cmd == "get" and len(args) > 1 and args[1] == "pods" and "-A" in args:
        polls = int(state.get("pod_polls") or 0) + 1
        state["pod_polls"] = polls
        save(state)
        want = ""
        for a in args:
            if a.startswith("spec.nodeName="):
                want = a.split("=", 1)[1]
        items = [
            pod for pod in json.loads(os.environ.get("FAKE_NODE_PODS") or "[]")
            if (pod.get("spec") or {}).get("nodeName") == want
        ]
        if polls <= int(os.environ.get("FAKE_NOT_READY_POLLS", "0")):
            items.append({
                "metadata": {"namespace": "monitoring", "name": "promtail-x"},
                "status": {"phase": "Running", "conditions": [{"type": "Ready", "status": "False"}]},
            })
        print(json.dumps({"items": items}))
        sys.exit(0)

    if cmd == "get" and len(args) > 1 and args[1] == "pdb":
        print(os.environ.get("FAKE_PDBS") or '{"items":[]}')
        sys.exit(0)

    if cmd == "get" and len(args) > 1 and args[1] == "pods":
        print(json.dumps(pod_items(state)))
        sys.exit(0)

    if cmd == "get" and len(args) > 1 and args[1] == "pod":
        name = args[2]
        node = state["pods"].get(name)
        if not node:
            sys.exit(1)
        print(node)
        sys.exit(0)

    # Node listing for the default catalog (rolling-reboot.sh reads the cluster
    # when --nodes is not given): name|pool|control-plane|ready|ip per line.
    if cmd == "get" and len(args) > 1 and args[1] == "nodes":
        if os.environ.get("FAKE_NODES_FAIL") == "1":
            sys.exit(1)
        default = "\\n".join([
            "gpu-server|compute||True|192.168.10.60",
            "ubt-k3s-01||true|True|192.168.10.73",
            "ubt-k3s-02|prod-pool||True|192.168.10.70",
            "ubt-k3s-04|data-primary||True|192.168.10.75",
            "ubt-k3s-05|general||True|192.168.10.77",
        ])
        print(os.environ.get("FAKE_NODES", default))
        sys.exit(0)

    if cmd == "get" and len(args) > 1 and args[1] == "node":
        node = args[2]
        gets = state.setdefault("node_gets", {})
        gets[node] = int(gets.get(node) or 0) + 1
        save(state)
        print("False" if gets[node] == 1 else "True")
        sys.exit(0)

    if cmd == "get" and len(args) > 1 and args[1] == "cluster":
        jp = opt("-o")
        fields = {
            "jsonpath={.status.currentPrimary}": state["primary_pod"],
            "jsonpath={.status.targetPrimary}": state["target"],
            "jsonpath={.status.phase}": state["phase"],
            "jsonpath={.status.instances}": state["instances"],
            "jsonpath={.status.readyInstances}": state["ready"],
        }
        if jp not in fields:
            sys.stderr.write("unhandled cluster field %s\\n" % jp)
            sys.exit(98)
        print(fields[jp])
        sys.exit(0)

    sys.stderr.write("unhandled kubectl: %s\\n" % " ".join(args))
    sys.exit(98)
    '''
)

SSH_STUB = textwrap.dedent(
    """\
    #!/bin/sh
    printf '%s\\n' "$*" >> "$SSH_LOG"
    # FAKE_SSH_EXITS is one exit code per call, in order; calls past the end exit 0.
    if [ -n "${FAKE_SSH_EXITS:-}" ]; then
      n=$(wc -l < "$SSH_LOG" | tr -d ' ')
      code=$(printf '%s' "$FAKE_SSH_EXITS" | cut -d, -f"$n")
      exit "${code:-0}"
    fi
    exit "${FAKE_SSH_EXIT:-0}"
    """
)

CURL_STUB = textwrap.dedent(
    '''\
    #!/usr/bin/env python3
    import os, sys
    args = sys.argv[1:]
    url = ""
    config = ""
    data = ""
    out = ""
    i = 0
    while i < len(args):
        item = args[i]
        if item in ("--config", "--url", "--data-binary", "-o", "-w", "-H") and i + 1 < len(args):
            value = args[i + 1]
            if item == "--config":
                config = value
            elif item == "--url":
                url = value
            elif item == "--data-binary":
                data = value
            elif item == "-o":
                out = value
            i += 2
            continue
        if item.startswith("http://") or item.startswith("https://"):
            url = item
        i += 1
    auth = "no"
    if config and os.path.isfile(config):
        text = open(config, encoding="utf-8").read()
        if "Authorization: Bearer viewer-test-token" in text:
            auth = "yes"
        elif "Authorization: Bearer run-test-token" in text:
            auth = "run"
    log = os.environ.get("CURL_LOG", "")
    if data.startswith("@"):
        # POST claim / heartbeat / result: body to -o, HTTP status to stdout.
        kind = url.rsplit("/", 1)[-1]
        body = open(data[1:], encoding="utf-8").read()
        if log:
            with open(log, "a", encoding="utf-8") as fh:
                fh.write("post=%s auth=%s url=%s data=%s\\n" % (kind, auth, url, body))
        with open(out, "w", encoding="utf-8") as fh:
            fh.write(os.environ.get("FAKE_%s_JSON" % kind.upper(), "{}"))
        sys.stdout.write(os.environ.get("FAKE_%s_CODE" % kind.upper(), "200"))
        sys.exit(0)
    if log:
        with open(log, "a", encoding="utf-8") as fh:
            fh.write("auth=%s url=%s\\n" % (auth, url))
    code = int(os.environ.get("FAKE_APPROVAL_CURL_EXIT", "0"))
    if code:
        sys.exit(code)
    sys.stdout.write(os.environ.get("FAKE_APPROVAL_JSON", ""))
    '''
)

VALID_APPROVAL = (
    '{"action":"rolling_reboot","status":"executed","expires_at":"2099-01-01T00:00:00Z"}'
)


def run(args: list[str], env: dict[str, str] | None = None) -> subprocess.CompletedProcess[str]:
    merged = os.environ.copy()
    merged.pop("ROLLING_REBOOT_DOW", None)
    if env:
        merged.update(env)
    return subprocess.run(
        ["bash", str(SCRIPT), *args],
        cwd=ROOT,
        env=merged,
        text=True,
        capture_output=True,
        check=False,
    )


def nodes(text: str) -> list[tuple[str, str]]:
    return NODE_RE.findall(text)


# A clock the test owns (clock=True): the script's deadlines read `date +%s`
# and its polls `sleep`, and on a real clock a 1-second timeout leaves anywhere
# from 0 to 1 s for the polls it allows, so which wait timed out depended on
# where in the second the run started (ci-infra-gbpfp, 2026-11-11). Here
# `date +%s` reads a file and `sleep N` adds N to it without waiting; any
# other `date` call goes to the real one.
REAL_DATE = shutil.which("date") or "/bin/date"

DATE_STUB = textwrap.dedent(
    f"""\
    #!/bin/sh
    if [ "$#" -eq 1 ] && [ "$1" = "+%s" ]; then
      cat "$FAKE_CLOCK"
      exit 0
    fi
    exec {REAL_DATE} "$@"
    """
)

SLEEP_STUB = textwrap.dedent(
    """\
    #!/bin/sh
    now="$(cat "$FAKE_CLOCK")"
    echo $(( now + ${1%%.*} )) > "$FAKE_CLOCK"
    """
)


def write_executable(path: Path, text: str) -> None:
    path.write_text(text, encoding="utf-8")
    path.chmod(path.stat().st_mode | stat.S_IEXEC)


class FakeCluster:
    def __init__(self, root: Path, **options: object) -> None:
        self.root = root
        self.log = root / "kubectl.log"
        self.ssh_log = root / "ssh.log"
        self.curl_log = root / "curl.log"
        self.state = root / "state.json"
        write_executable(root / "kubectl", KUBECTL_STUB)
        write_executable(root / "ssh", SSH_STUB)
        write_executable(root / "curl", CURL_STUB)
        (root / "admin.yaml").write_text("", encoding="utf-8")
        (root / "node-key").write_text("", encoding="utf-8")
        self.env = {
            "PATH": f"{root}{os.pathsep}{os.environ.get('PATH', '')}",
            "OWNER_KUBECONFIG": str(root / "admin.yaml"),
            "BIFROST_SSH_KEY": str(root / "node-key"),
            "FAKE_SSH_EXIT": str(options.get("ssh_exit", 0)),
            "FAKE_SSH_EXITS": str(options.get("ssh_exits", "")),
            # Never the real lock: a test must not block, or be blocked by, a live run.
            "ROLLING_REBOOT_LOCK": str(root / "run.lock"),
            "STUB_LOG": str(self.log),
            "SSH_LOG": str(self.ssh_log),
            "CURL_LOG": str(self.curl_log),
            "FAKE_STATE": str(self.state),
            "FAKE_PRIMARY_NODE": str(options.get("primary_node", "ubt-k3s-02")),
            "FAKE_REPLICA_NODE": str(options.get("replica_node", "ubt-k3s-04")),
            "FAKE_PRIMARY_POD": str(options.get("primary_pod", "bifrost-postgres-1")),
            "FAKE_REPLICA_POD": str(options.get("replica_pod", "bifrost-postgres-3")),
            "FAKE_INSTANCES": str(options.get("instances", 2)),
            "FAKE_READY": str(options.get("ready", 2)),
            "FAKE_LAG": str(options.get("lag", 0)),
            "FAKE_INCLUDE_REPLICA": "1" if options.get("include_replica", True) else "0",
            "FAKE_MOVE_AFTER_DRAINS": str(options.get("move_after_drains", 0)),
            "FAKE_MOVE_TO": str(options.get("move_to", "")),
            "FAKE_FAIL_CORDON": "1" if options.get("fail_cordon", False) else "0",
            "FAKE_NOT_READY_POLLS": str(options.get("not_ready_polls", 0)),
            "FAKE_PDBS": str(options.get("pdbs", "")),
            "FAKE_NODE_PODS": str(options.get("node_pods", "")),
            "FAKE_CICD_RUNNING": str(options.get("cicd_running", 0)),
            "FAKE_CICD_POLLS": str(options.get("cicd_polls", 0)),
            "READY_POLL_SECONDS": str(options.get("poll", 0)),
            "READY_TIMEOUT_SECONDS": str(options.get("timeout", 5)),
        }
        dow = options.get("dow")
        if dow is not None:
            self.env["ROLLING_REBOOT_DOW"] = str(dow)
        if options.get("clock"):
            clock = root / "clock"
            clock.write_text("1700000000\n", encoding="utf-8")
            write_executable(root / "date", DATE_STUB)
            write_executable(root / "sleep", SLEEP_STUB)
            self.env["FAKE_CLOCK"] = str(clock)

    def kubectl_text(self) -> str:
        if not self.log.exists():
            return ""
        return self.log.read_text(encoding="utf-8")

    def ssh_text(self) -> str:
        if not self.ssh_log.exists():
            return ""
        return self.ssh_log.read_text(encoding="utf-8")

    def curl_text(self) -> str:
        if not self.curl_log.exists():
            return ""
        return self.curl_log.read_text(encoding="utf-8")


def arm_approval(
    env: dict[str, str],
    body: str = VALID_APPROVAL,
    curl_exit: str = "0",
) -> dict[str, str]:
    out = dict(env)
    out["PLATFORM_PROD_VIEWER_TOKEN"] = "viewer-test-token"
    out["PLATFORM_API"] = "http://platform.test"
    out["FAKE_APPROVAL_JSON"] = body
    out["FAKE_APPROVAL_CURL_EXIT"] = curl_exit
    return out


APPROVED = (
    '{"id":"appr_7","number":7,"action":"rolling_reboot","status":"approved","runner":"owner",'
    '"execution":{"deadline":"2099-01-01T00:00:00Z"},"expires_at":"2000-01-01T00:00:00Z"}'
)


def arm_claim(env: dict[str, str], home: Path, body: str = APPROVED) -> dict[str, str]:
    out = arm_approval(env, body)
    out["HOME"] = str(home)
    out["PLATFORM_OWNER_RUN_TOKEN"] = "run-test-token"
    out["FAKE_CLAIM_JSON"] = '{"lease_id":"0a1b2c","approval":{}}'
    out["APPROVAL_RESULT_RETRY_SECONDS"] = "0"
    return out


def posts(curl: str, kind: str) -> list[dict]:
    rows = []
    for line in curl.splitlines():
        if line.startswith("post=%s " % kind):
            rows.append({"line": line, "data": json.loads(line.split(" data=", 1)[1])})
    return rows


class RollingRebootPlanTests(unittest.TestCase):
    def test_script_promotes_with_cnpg_and_ignores_the_fixed_make_target(self) -> None:
        text = SCRIPT.read_text(encoding="utf-8")
        self.assertIn("cnpg promote", text)
        self.assertNotIn("k3s-switchover-postgres-primary", text)
        self.assertNotIn("switchover-postgres-primary.sh", text)
        self.assertNotIn("ubt-k3s-04:data-primary", text)
        self.assertNotIn("|data-primary", text)

    # 2026-12-05, 6-compute/I46: the fixed default list had only 05/01/02/04, so a
    # run without --nodes left ubt-k3s-07 and ubt-k3s-08 on their old kernels.
    def test_default_nodes_are_read_from_the_cluster(self) -> None:
        rows = "\n".join([
            "gpu-server|compute||True|192.168.10.60",
            "ubt-k3s-01||true|True|192.168.10.73",
            "ubt-k3s-02|prod-pool||True|192.168.10.70",
            "ubt-k3s-04|data-primary||True|192.168.10.75",
            "ubt-k3s-07|general||True|192.168.10.80",
            "ubt-k3s-08|general||False|192.168.10.81",
        ])
        with tempfile.TemporaryDirectory() as tmp:
            fake = FakeCluster(Path(tmp), primary_node="ubt-k3s-04", replica_node="ubt-k3s-02")
            result = run(["--dry-run"], {**fake.env, "FAKE_NODES": rows})
        self.assertEqual(result.returncode, 0, result.stderr)
        self.assertEqual(
            nodes(result.stdout),
            [
                ("ubt-k3s-07", "general"),
                ("ubt-k3s-01", "control-plane"),
                ("ubt-k3s-02", "prod"),
                ("ubt-k3s-04", "data"),
            ],
        )
        self.assertIn("gpu-server(pool=compute,ready=True)", result.stdout)
        self.assertIn("ubt-k3s-08(pool=general,ready=False)", result.stdout)

    # Control for the test above: with no node list from the cluster the run
    # stops instead of falling back to a stale fixed list.
    def test_no_node_list_from_the_cluster_stops_the_run(self) -> None:
        with tempfile.TemporaryDirectory() as tmp:
            fake = FakeCluster(Path(tmp))
            result = run(["--dry-run"], {**fake.env, "FAKE_NODES_FAIL": "1"})
        self.assertEqual(result.returncode, 2)
        self.assertIn("pass --nodes", result.stderr)

    def test_primary_on_02_is_last_and_switchover_is_before_it(self) -> None:
        with tempfile.TemporaryDirectory() as tmp:
            fake = FakeCluster(Path(tmp), primary_node="ubt-k3s-02", replica_node="ubt-k3s-04")
            result = run(["--dry-run"], fake.env)
            called = fake.kubectl_text()
            ssh = fake.ssh_text()
            curl = fake.curl_text()
        self.assertEqual(result.returncode, 0, result.stderr)
        found = nodes(result.stdout)
        self.assertEqual(found, ORDER_PRIMARY_ON_02)
        self.assertEqual(found[-1][0], "ubt-k3s-02")
        self.assertIn(
            "order: ubt-k3s-05 ubt-k3s-01 ubt-k3s-04 ubt-k3s-02",
            result.stdout,
        )
        self.assertIn("switchover-before: ubt-k3s-02", result.stdout)
        self.assertIn("primary-node: ubt-k3s-02", result.stdout)
        self.assertLess(
            result.stdout.index("switchover:"),
            result.stdout.index("ubt-k3s-02 role=prod"),
        )
        self.assertIn("sole control plane", result.stdout)
        self.assertIn("about 10s", result.stdout)
        self.assertNotIn("--disable-eviction", result.stdout)
        self.assertNotIn("--force", result.stdout)
        self.assertIn("gpu-server", result.stdout)
        self.assertIn("jsonpath={.status.currentPrimary}", called)
        self.assertNotIn("cordon", called)
        self.assertNotIn("drain", called)
        self.assertNotIn("cnpg promote", called)
        self.assertNotIn("delete", called)
        self.assertNotIn("apply", called)
        self.assertEqual(ssh, "")
        self.assertEqual(curl, "")
        for name, _role in ORDER_PRIMARY_ON_02:
            self.assertIn(f"cordon {name}", result.stdout)
            self.assertIn(f"drain {name}", result.stdout)
            self.assertIn(f"reboot {name}", result.stdout)
            self.assertIn(f"uncordon {name}", result.stdout)
            self.assertIn(f"verify workloads on {name} are Ready", result.stdout)

    def test_primary_on_04_is_last(self) -> None:
        with tempfile.TemporaryDirectory() as tmp:
            fake = FakeCluster(Path(tmp), primary_node="ubt-k3s-04", replica_node="ubt-k3s-02")
            result = run(["--dry-run"], fake.env)
        self.assertEqual(result.returncode, 0, result.stderr)
        found = nodes(result.stdout)
        self.assertEqual(found, ORDER_PRIMARY_ON_04)
        self.assertEqual(found[-1], ("ubt-k3s-04", "data"))
        self.assertIn("switchover-before: ubt-k3s-04", result.stdout)
        self.assertNotIn("switchover-before: ubt-k3s-02", result.stdout)
        self.assertLess(
            result.stdout.index("switchover:"),
            result.stdout.index("ubt-k3s-04 role=data"),
        )

    def test_scrambled_node_list_still_puts_the_live_primary_last(self) -> None:
        spec = (
            "ubt-k3s-04:data,"
            "ubt-k3s-02:prod,"
            "ubt-k3s-01:control-plane,"
            "ubt-k3s-05:general"
        )
        with tempfile.TemporaryDirectory() as tmp:
            fake = FakeCluster(Path(tmp), primary_node="ubt-k3s-04")
            result = run(["--dry-run", "--nodes", spec], fake.env)
        self.assertEqual(result.returncode, 0, result.stderr)
        found = nodes(result.stdout)
        self.assertEqual(found, ORDER_PRIMARY_ON_04)
        self.assertLess(
            result.stdout.index("switchover:"),
            result.stdout.index("role=data"),
        )

    def test_role_label_does_not_decide_who_is_last(self) -> None:
        with tempfile.TemporaryDirectory() as tmp:
            fake = FakeCluster(Path(tmp), primary_node="ubt-k3s-04")
            result = run(
                ["--dry-run", "--nodes", "ubt-k3s-04:data,zzz-general:general"],
                fake.env,
            )
        self.assertEqual(result.returncode, 0, result.stderr)
        self.assertEqual(
            nodes(result.stdout),
            [("zzz-general", "general"), ("ubt-k3s-04", "data")],
        )
        self.assertLess(
            result.stdout.index("switchover:"),
            result.stdout.index("ubt-k3s-04 role=data"),
        )

    def test_data_primary_role_is_rejected(self) -> None:
        result = run(["--dry-run", "--nodes", "ubt-k3s-04:data-primary"])
        self.assertNotEqual(result.returncode, 0)
        self.assertIn("unknown role", result.stderr)
        self.assertIn("data-primary", result.stderr)

    def test_primary_outside_the_reboot_list_stops(self) -> None:
        with tempfile.TemporaryDirectory() as tmp:
            fake = FakeCluster(Path(tmp), primary_node="ubt-k3s-02")
            result = run(
                ["--dry-run", "--nodes", "ubt-k3s-05:general,ubt-k3s-01:control-plane"],
                fake.env,
            )
        self.assertNotEqual(result.returncode, 0)
        self.assertIn("ubt-k3s-02", result.stderr)
        self.assertNotIn("cordon", fake.kubectl_text())

    def test_primary_moves_mid_run_and_the_remaining_order_is_recomputed(self) -> None:
        with tempfile.TemporaryDirectory() as tmp:
            fake = FakeCluster(
                Path(tmp),
                primary_node="ubt-k3s-02",
                replica_node="ubt-k3s-04",
                move_after_drains=1,
                move_to="ubt-k3s-01",
                dow="6",
                poll=0,
                timeout=5,
            )
            result = run(["--execute", "--approval", "appr_ok"], arm_approval(fake.env))
            log = fake.kubectl_text()
            curl = fake.curl_text()
        self.assertEqual(result.returncode, 0, result.stdout + result.stderr)
        self.assertNotIn("viewer-test-token", result.stdout + result.stderr)
        self.assertIn("auth=yes url=http://platform.test/api/v1/approvals/appr_ok", curl)
        self.assertNotIn("viewer-test-token", curl)
        self.assertIn(
            "remaining-order: ubt-k3s-05 ubt-k3s-01 ubt-k3s-04 ubt-k3s-02",
            result.stdout,
        )
        self.assertIn(
            "remaining-order: ubt-k3s-02 ubt-k3s-04 ubt-k3s-01",
            result.stdout,
        )
        self.assertIn("switchover-before: ubt-k3s-01", result.stdout)
        self.assertIn("replicas caught up", result.stdout)
        cordons = [line for line in log.splitlines() if line.startswith("cordon ")]
        self.assertEqual(
            cordons,
            [
                "cordon ubt-k3s-05",
                "cordon ubt-k3s-02",
                "cordon ubt-k3s-04",
                "cordon ubt-k3s-01",
            ],
        )
        promote = "cnpg promote -n data bifrost-postgres bifrost-postgres-3"
        self.assertIn(promote, log)
        self.assertLess(log.index("cordon ubt-k3s-04"), log.index(promote))
        self.assertLess(log.index(promote), log.index("cordon ubt-k3s-01"))
        self.assertIn("rolling-reboot: complete", result.stdout)

    def test_replica_not_caught_up_stops_before_the_primary_node(self) -> None:
        spec = "ubt-k3s-04:data:192.168.10.75,ubt-k3s-02:prod:192.168.10.70"
        with tempfile.TemporaryDirectory() as tmp:
            fake = FakeCluster(
                Path(tmp),
                primary_node="ubt-k3s-02",
                replica_node="ubt-k3s-04",
                lag=30,
                dow="6",
                poll=1,
                # 2s was too tight under load: the first node's Ready wait
                # (two reads, 1s apart) timed out before the replica check ran.
                timeout=4,
            )
            result = run(
                ["--execute", "--approval", "appr_ok", "--nodes", spec],
                arm_approval(fake.env),
            )
            log = fake.kubectl_text()
            ssh = fake.ssh_text()
        self.assertNotEqual(result.returncode, 0)
        self.assertIn("not caught up", result.stderr)
        self.assertIn("ubt-k3s-02", result.stderr)
        self.assertIn("cordon ubt-k3s-04", log)
        self.assertNotIn("cordon ubt-k3s-02", log)
        self.assertNotIn("cnpg promote", log)
        self.assertNotIn("uncordon ubt-k3s-02", log)
        self.assertIn("192.168.10.75", ssh)
        self.assertNotIn("192.168.10.70", ssh)
        self.assertNotIn("rolling-reboot: complete", result.stdout)

    def test_single_instance_stops_before_the_primary_node(self) -> None:
        spec = "ubt-k3s-04:data:192.168.10.75,ubt-k3s-02:prod:192.168.10.70"
        with tempfile.TemporaryDirectory() as tmp:
            fake = FakeCluster(
                Path(tmp),
                primary_node="ubt-k3s-02",
                instances=1,
                ready=1,
                include_replica=False,
                dow="6",
                poll=0,
                timeout=5,
            )
            result = run(
                ["--execute", "--approval", "appr_ok", "--nodes", spec],
                arm_approval(fake.env),
            )
            log = fake.kubectl_text()
            ssh = fake.ssh_text()
        self.assertNotEqual(result.returncode, 0)
        self.assertIn("only 1 CNPG instance", result.stderr)
        self.assertIn("ubt-k3s-02", result.stderr)
        self.assertIn("cordon ubt-k3s-04", log)
        self.assertNotIn("cordon ubt-k3s-02", log)
        self.assertNotIn("cnpg promote", log)
        self.assertNotIn("192.168.10.70", ssh)

    def test_execute_refused_on_weekday_does_not_cordon(self) -> None:
        with tempfile.TemporaryDirectory() as tmp:
            fake = FakeCluster(Path(tmp), dow="3")
            result = run(["--execute", "--approval", "appr_ok"], arm_approval(fake.env))
            called = fake.kubectl_text()
            ssh = fake.ssh_text()
            curl = fake.curl_text()
        self.assertNotEqual(result.returncode, 0)
        self.assertIn("REFUSED", result.stderr)
        self.assertIn("Saturday and Sunday", result.stderr)
        self.assertIn("auth=yes", curl)
        self.assertNotIn("viewer-test-token", result.stdout + result.stderr + curl)
        self.assertIn("jsonpath={.status.currentPrimary}", called)
        self.assertNotIn("cordon", called)
        self.assertNotIn("drain", called)
        self.assertNotIn("cnpg promote", called)
        self.assertEqual(ssh, "")

    def test_allow_weekday_warns_and_stops_when_the_first_step_fails(self) -> None:
        with tempfile.TemporaryDirectory() as tmp:
            fake = FakeCluster(Path(tmp), dow="3", fail_cordon=True)
            result = run(
                ["--execute", "--approval", "appr_ok", "--allow-weekday"],
                arm_approval(fake.env),
            )
            called = fake.kubectl_text()
            ssh = fake.ssh_text()
        self.assertNotEqual(result.returncode, 0)
        self.assertIn("WARNING", result.stderr)
        self.assertIn("--allow-weekday", result.stderr)
        self.assertIn("cordon ubt-k3s-05", called)
        self.assertNotIn("drain", called)
        self.assertNotIn("uncordon", called)
        self.assertNotIn("cnpg promote", called)
        self.assertEqual(ssh, "")

    def test_execute_without_approval_does_not_cordon(self) -> None:
        with tempfile.TemporaryDirectory() as tmp:
            fake = FakeCluster(Path(tmp), dow="6")
            env = dict(fake.env)
            env["ENV_FILE"] = str(Path(tmp) / "no-such.env")
            result = run(["--execute"], env)
            called = fake.kubectl_text()
            curl = fake.curl_text()
        self.assertNotEqual(result.returncode, 0)
        self.assertIn("requires --approval", result.stderr)
        self.assertNotIn("cordon", called)
        self.assertEqual(curl, "")

    def test_execute_rejects_the_wrong_approval_and_does_not_cordon(self) -> None:
        cases = (
            (
                '{"action":"cordon_node","status":"executed","expires_at":"2099-01-01T00:00:00Z"}',
                "action=cordon_node",
            ),
            (
                '{"action":"rolling_reboot","status":"pending","expires_at":"2099-01-01T00:00:00Z"}',
                "status=pending",
            ),
            (
                '{"action":"rolling_reboot","status":"executed","expires_at":"2000-01-01T00:00:00Z"}',
                "expired",
            ),
        )
        for body, marker in cases:
            with self.subTest(marker=marker):
                with tempfile.TemporaryDirectory() as tmp:
                    fake = FakeCluster(Path(tmp), dow="6")
                    result = run(
                        ["--execute", "--approval", "appr_bad"],
                        arm_approval(fake.env, body),
                    )
                    called = fake.kubectl_text()
                    curl = fake.curl_text()
                self.assertNotEqual(result.returncode, 0)
                self.assertIn(marker, result.stderr)
                self.assertNotIn("cordon", called)
                self.assertNotIn("viewer-test-token", result.stdout + result.stderr + curl)

    def test_execute_rejects_an_unreadable_approval_and_does_not_cordon(self) -> None:
        with tempfile.TemporaryDirectory() as tmp:
            fake = FakeCluster(Path(tmp), dow="6")
            result = run(
                ["--execute", "--approval", "appr_missing"],
                arm_approval(fake.env, curl_exit="22"),
            )
            called = fake.kubectl_text()
        self.assertNotEqual(result.returncode, 0)
        self.assertIn("could not read approval", result.stderr)
        self.assertNotIn("cordon", called)

    # W-33 step 3: the node key has a passphrase and the default kubeconfig is
    # read-only.
    TWO_NODES = "ubt-k3s-04:data:192.168.10.75,ubt-k3s-02:prod:192.168.10.70"

    def test_reboot_ssh_asks_for_the_passphrase_and_schedules_the_reboot(self) -> None:
        with tempfile.TemporaryDirectory() as tmp:
            fake = FakeCluster(Path(tmp), dow="6")
            result = run(
                ["--execute", "--approval", "appr_ok", "--nodes", self.TWO_NODES],
                arm_approval(fake.env),
            )
            ssh = fake.ssh_text()
            fake_log = fake.kubectl_text()
        self.assertEqual(result.returncode, 0, result.stdout + result.stderr)
        lines = ssh.splitlines()
        self.assertEqual(len(lines), 2, ssh)
        for line in lines:
            self.assertIn("-F /dev/null", line)
            self.assertIn("IdentityAgent=none", line)
            self.assertIn("PreferredAuthentications=publickey", line)
            self.assertIn(f"-i {Path(tmp) / 'node-key'}", line)
            self.assertIn("sudo -n systemd-run --on-active=5 /usr/bin/systemctl reboot", line)
            self.assertNotIn("BatchMode", line)
            self.assertNotIn("apt-get", line)
        self.assertNotIn("--pod-selector", fake_log)

    # 2026-12-05 (6-compute/I46): the drain of 07 evicted about 150 CI pods
    # mid-run; after the cordon the run now waits for the running ones.
    def test_running_ci_pods_finish_before_the_drain(self) -> None:
        with tempfile.TemporaryDirectory() as tmp:
            fake = FakeCluster(Path(tmp), dow="6", clock=True, cicd_running=2, cicd_polls=2)
            result = run(
                ["--execute", "--approval", "appr_ok", "--nodes", self.TWO_NODES],
                arm_approval(fake.env),
            )
            fake_log = fake.kubectl_text()
        self.assertEqual(result.returncode, 0, result.stdout + result.stderr)
        self.assertIn("waiting for 2 running CI pod(s)", result.stdout)
        self.assertLess(fake_log.index("-n cicd"), fake_log.index("drain"))

    # Control for the test above: past CICD_WAIT the drain goes on.
    def test_ci_pods_past_the_wait_are_drained_anyway(self) -> None:
        with tempfile.TemporaryDirectory() as tmp:
            fake = FakeCluster(Path(tmp), dow="6", clock=True, cicd_running=1, cicd_polls=1000)
            env = arm_approval(fake.env)
            env["CICD_WAIT"] = "60"
            result = run(["--execute", "--approval", "appr_ok", "--nodes", self.TWO_NODES], env)
            fake_log = fake.kubectl_text()
        self.assertEqual(result.returncode, 0, result.stdout + result.stderr)
        self.assertIn("still running on", result.stdout)
        self.assertIn("drain", fake_log)

    def test_dry_run_with_upgrade_prints_the_upgrade_step(self) -> None:
        with tempfile.TemporaryDirectory() as tmp:
            fake = FakeCluster(Path(tmp))
            result = run(["--dry-run", "--upgrade"], fake.env)
            ssh = fake.ssh_text()
        self.assertEqual(result.returncode, 0, result.stderr)
        self.assertIn("upgrade: on", result.stdout)
        self.assertNotIn("--force", result.stdout)
        self.assertEqual(ssh, "")
        for name, _role in ORDER_PRIMARY_ON_02:
            self.assertLess(
                result.stdout.index(f"drain {name}"),
                result.stdout.index(f"upgrade packages on {name}"),
            )
            self.assertLess(
                result.stdout.index(f"upgrade packages on {name}"),
                result.stdout.index(f"- reboot {name}"),
            )

    def test_upgrade_runs_before_the_reboot_in_the_same_session(self) -> None:
        with tempfile.TemporaryDirectory() as tmp:
            fake = FakeCluster(Path(tmp), dow="7")
            result = run(
                ["--execute", "--approval", "appr_ok", "--upgrade", "--nodes", self.TWO_NODES],
                arm_approval(fake.env),
            )
            ssh = fake.ssh_text()
        self.assertEqual(result.returncode, 0, result.stdout + result.stderr)
        lines = ssh.splitlines()
        # One session per node: one passphrase prompt per node.
        self.assertEqual(len(lines), 2, ssh)
        for line in lines:
            self.assertIn("NEEDRESTART_MODE=l", line)
            self.assertIn("DEBIAN_FRONTEND=noninteractive", line)
            self.assertIn("--force-confold", line)
            self.assertIn("upgrade --with-new-pkgs && sudo -n systemd-run", line)
            self.assertLess(line.index("apt-get -q -o DPkg::Lock::Timeout=300 update"), line.index("upgrade --with-new-pkgs"))
            self.assertNotIn("dist-upgrade", line)
            self.assertNotIn("autoremove", line)

    def test_failed_upgrade_stops_before_the_next_node(self) -> None:
        with tempfile.TemporaryDirectory() as tmp:
            fake = FakeCluster(Path(tmp), dow="6", ssh_exit=100)
            result = run(
                ["--execute", "--approval", "appr_ok", "--upgrade", "--nodes", self.TWO_NODES],
                arm_approval(fake.env),
            )
            log = fake.kubectl_text()
            ssh = fake.ssh_text()
        self.assertNotEqual(result.returncode, 0)
        self.assertIn("upgrade or reboot failed on ubt-k3s-04 (ssh exit 100)", result.stderr)
        self.assertIn("cordon ubt-k3s-04", log)
        self.assertNotIn("uncordon", log)
        self.assertNotIn("cordon ubt-k3s-02", log)
        self.assertNotIn("192.168.10.70", ssh)
        self.assertNotIn("rolling-reboot: complete", result.stdout)

    # Live cluster 2026-10-10: ib-gateway, redis-ib and the polygon workers sit
    # under PodDisruptionBudgets with maxUnavailable 0, on all five nodes.
    ZERO_BUDGET_PDBS = json.dumps({"items": [
        {
            "metadata": {"namespace": "data", "name": "ib-gateway"},
            "spec": {"maxUnavailable": 0, "selector": {"matchLabels": {"app.kubernetes.io/name": "ib-gateway"}}},
        },
        {
            "metadata": {"namespace": "plugin-market-data", "name": "polygon-worker-options"},
            "spec": {"maxUnavailable": 0, "selector": {"matchLabels": {"app.kubernetes.io/name": "polygon-worker-options"}}},
        },
        {
            "metadata": {"namespace": "data", "name": "bifrost-postgres-primary"},
            "spec": {"minAvailable": 1, "selector": {"matchLabels": {"cnpg.io/instanceRole": "primary"}}},
        },
    ]})
    GATEWAY_ON_04 = json.dumps([{
        "metadata": {
            "namespace": "data",
            "name": "ib-gateway-abc",
            "labels": {"app.kubernetes.io/name": "ib-gateway"},
        },
        "spec": {"nodeName": "ubt-k3s-04"},
        "status": {"phase": "Running", "conditions": [{"type": "Ready", "status": "True"}]},
    }])

    def test_zero_budget_pods_are_not_evicted_and_restart_with_the_node(self) -> None:
        with tempfile.TemporaryDirectory() as tmp:
            fake = FakeCluster(Path(tmp), dow="6", pdbs=self.ZERO_BUDGET_PDBS, node_pods=self.GATEWAY_ON_04)
            result = run(
                ["--execute", "--approval", "appr_ok", "--nodes", self.TWO_NODES],
                arm_approval(fake.env),
            )
            log = fake.kubectl_text()
        self.assertEqual(result.returncode, 0, result.stdout + result.stderr)
        selector = "--pod-selector=app.kubernetes.io/name!=ib-gateway,app.kubernetes.io/name!=polygon-worker-options"
        drains = [line for line in log.splitlines() if line.startswith("drain ")]
        self.assertEqual(len(drains), 2, log)
        for line in drains:
            self.assertIn(selector, line)
            self.assertNotIn("--disable-eviction", line)
            self.assertNotIn("--force", line)
            # The primary's budget (minAvailable 1) is met by the switchover, not skipped.
            self.assertNotIn("cnpg.io/instanceRole", line)
        self.assertIn("data/ib-gateway-abc (ib-gateway)", result.stdout)
        self.assertFalse([line for line in log.splitlines() if line.startswith("delete ")], log)

    def test_dry_run_lists_the_pods_that_stay_on_each_node(self) -> None:
        with tempfile.TemporaryDirectory() as tmp:
            fake = FakeCluster(Path(tmp), pdbs=self.ZERO_BUDGET_PDBS, node_pods=self.GATEWAY_ON_04)
            result = run(["--dry-run"], fake.env)
            log = fake.kubectl_text()
        self.assertEqual(result.returncode, 0, result.stderr)
        self.assertIn(
            "stay on ubt-k3s-04 and restart with it (PodDisruptionBudget allows no eviction): data/ib-gateway-abc (ib-gateway)",
            result.stdout,
        )
        self.assertNotIn("stay on ubt-k3s-02", result.stdout)
        self.assertNotIn("drain ", log)

    def test_zero_budget_pdb_with_a_selector_the_drain_cannot_exclude_is_refused(self) -> None:
        pdbs = json.dumps({"items": [{
            "metadata": {"namespace": "data", "name": "two-labels"},
            "spec": {"maxUnavailable": 0, "selector": {"matchLabels": {"a": "1", "b": "2"}}},
        }]})
        with tempfile.TemporaryDirectory() as tmp:
            fake = FakeCluster(Path(tmp), dow="6", pdbs=pdbs)
            result = run(
                ["--execute", "--approval", "appr_ok", "--nodes", self.TWO_NODES],
                arm_approval(fake.env),
            )
            log = fake.kubectl_text()
        self.assertNotEqual(result.returncode, 0)
        self.assertIn("PodDisruptionBudget data/two-labels allows no eviction", result.stderr)
        self.assertNotIn("cordon", log)

    def test_verify_waits_for_pods_that_become_ready_after_the_node(self) -> None:
        with tempfile.TemporaryDirectory() as tmp:
            fake = FakeCluster(Path(tmp), dow="6", not_ready_polls=2)
            result = run(
                ["--execute", "--approval", "appr_ok", "--nodes", self.TWO_NODES],
                arm_approval(fake.env),
            )
            log = fake.kubectl_text()
        self.assertEqual(result.returncode, 0, result.stdout + result.stderr)
        self.assertIn("workloads recovered on ubt-k3s-04", result.stdout)
        self.assertNotIn("workloads not recovered", result.stderr)
        self.assertGreaterEqual(log.count("--field-selector spec.nodeName=ubt-k3s-04"), 3)
        self.assertIn("rolling-reboot: complete", result.stdout)

    def test_verify_times_out_and_does_not_touch_the_next_node(self) -> None:
        with tempfile.TemporaryDirectory() as tmp:
            # On the test's clock, with a 1 s poll: the node is seen not Ready at
            # t, Ready at t+1 (inside the 2 s), and the pods are still not Ready
            # when the 2 s of the workload check have passed.
            fake = FakeCluster(Path(tmp), dow="6", not_ready_polls=100000, timeout=2, poll=1, clock=True)
            result = run(
                ["--execute", "--approval", "appr_ok", "--nodes", self.TWO_NODES],
                arm_approval(fake.env),
            )
            log = fake.kubectl_text()
        self.assertNotEqual(result.returncode, 0)
        self.assertIn("workloads not recovered on ubt-k3s-04", result.stderr)
        self.assertIn("monitoring/promtail-x", result.stderr)
        self.assertIn("did not become Ready within 2s", result.stderr)
        self.assertNotIn("timed out waiting for ubt-k3s-04", result.stderr)
        self.assertIn("uncordon ubt-k3s-04", log)
        self.assertNotIn("cordon ubt-k3s-02", log)

    # First live run, 2026-10-10: sshd closed the session on the last node while
    # the passphrase prompt was open, and the command had been submitted twice.
    def test_ssh_exit_255_is_asked_again(self) -> None:
        with tempfile.TemporaryDirectory() as tmp:
            fake = FakeCluster(Path(tmp), dow="6", ssh_exits="255,0,0")
            result = run(
                ["--execute", "--approval", "appr_ok", "--nodes", self.TWO_NODES],
                arm_approval(fake.env),
            )
            ssh = fake.ssh_text()
        self.assertEqual(result.returncode, 0, result.stdout + result.stderr)
        lines = ssh.splitlines()
        self.assertEqual(len(lines), 3, ssh)
        self.assertIn("192.168.10.75", lines[0])
        self.assertIn("192.168.10.75", lines[1])
        self.assertIn("192.168.10.70", lines[2])
        self.assertIn("Asking again, attempt 2 of 3", result.stderr)
        self.assertIn("within about 2 minutes", result.stdout)

    def test_ssh_exit_255_stops_after_three_attempts_and_names_what_is_done(self) -> None:
        with tempfile.TemporaryDirectory() as tmp:
            fake = FakeCluster(Path(tmp), dow="6", ssh_exits="0,255,255,255")
            result = run(
                ["--execute", "--approval", "appr_ok", "--nodes", self.TWO_NODES],
                arm_approval(fake.env),
            )
            ssh = fake.ssh_text()
            lock_left = (Path(tmp) / "run.lock").exists()
        self.assertNotEqual(result.returncode, 0)
        self.assertEqual(len(ssh.splitlines()), 4, ssh)
        self.assertIn("could not schedule the reboot on ubt-k3s-02 (ssh exit 255)", result.stderr)
        self.assertIn("resume: finished so far: ubt-k3s-04.", result.stderr)
        self.assertIn("--done ubt-k3s-04", result.stderr)
        self.assertFalse(lock_left)

    def test_done_nodes_are_not_touched_and_the_rest_finishes(self) -> None:
        # The state the live run stopped in: 04 rebooted and now primary, 02 left.
        with tempfile.TemporaryDirectory() as tmp:
            fake = FakeCluster(
                Path(tmp),
                dow="6",
                primary_node="ubt-k3s-04",
                replica_node="ubt-k3s-02",
                primary_pod="bifrost-postgres-3",
                replica_pod="bifrost-postgres-1",
            )
            result = run(
                ["--execute", "--approval", "appr_ok", "--nodes", self.TWO_NODES, "--done", "ubt-k3s-04"],
                arm_approval(fake.env),
            )
            log = fake.kubectl_text()
            ssh = fake.ssh_text()
        self.assertEqual(result.returncode, 0, result.stdout + result.stderr)
        self.assertIn("done: ubt-k3s-04 (finished by an earlier run; not touched)", result.stdout)
        self.assertIn("order: ubt-k3s-02", result.stdout)
        self.assertIn("switchover-before: none", result.stdout)
        self.assertIn("cordon ubt-k3s-02", log)
        self.assertNotIn("cordon ubt-k3s-04", log)
        self.assertNotIn("cnpg promote", log)
        self.assertEqual(len(ssh.splitlines()), 1, ssh)
        self.assertIn("192.168.10.70", ssh)
        self.assertIn("rolling-reboot: complete", result.stdout)

    def test_done_must_name_listed_nodes_and_leave_something(self) -> None:
        with tempfile.TemporaryDirectory() as tmp:
            fake = FakeCluster(Path(tmp), dow="6")
            unknown = run(["--dry-run", "--nodes", self.TWO_NODES, "--done", "ubt-k3s-99"], fake.env)
            everything = run(["--dry-run", "--nodes", self.TWO_NODES, "--done", "ubt-k3s-04,ubt-k3s-02"], fake.env)
            called = fake.kubectl_text()
        self.assertEqual(unknown.returncode, 2)
        self.assertIn("--done names ubt-k3s-99", unknown.stderr)
        self.assertEqual(everything.returncode, 2)
        self.assertIn("nothing is left to reboot", everything.stderr)
        self.assertEqual(called, "")

    def test_a_second_run_is_refused_while_the_first_holds_the_lock(self) -> None:
        with tempfile.TemporaryDirectory() as tmp:
            fake = FakeCluster(Path(tmp), dow="6")
            lock = Path(tmp) / "run.lock"
            lock.mkdir()
            (lock / "pid").write_text(str(os.getpid()), encoding="utf-8")
            result = run(
                ["--execute", "--approval", "appr_ok", "--nodes", self.TWO_NODES],
                arm_approval(fake.env),
            )
            log = fake.kubectl_text()
            still_there = lock.exists()
        self.assertNotEqual(result.returncode, 0)
        self.assertIn("another rolling-reboot run is in progress", result.stderr)
        self.assertNotIn("cordon", log)
        self.assertNotIn("resume:", result.stderr)
        # The refused run must not remove the lock of the run that holds it.
        self.assertTrue(still_there)

    def test_a_lock_left_by_a_dead_run_is_taken_over(self) -> None:
        with tempfile.TemporaryDirectory() as tmp:
            fake = FakeCluster(Path(tmp), dow="6")
            lock = Path(tmp) / "run.lock"
            lock.mkdir()
            dead = subprocess.Popen(["true"])
            dead.wait()
            (lock / "pid").write_text(str(dead.pid), encoding="utf-8")
            result = run(
                ["--execute", "--approval", "appr_ok", "--nodes", self.TWO_NODES],
                arm_approval(fake.env),
            )
            left = lock.exists()
        self.assertEqual(result.returncode, 0, result.stdout + result.stderr)
        self.assertIn("rolling-reboot: complete", result.stdout)
        self.assertFalse(left)

    def test_dry_run_takes_no_lock(self) -> None:
        with tempfile.TemporaryDirectory() as tmp:
            fake = FakeCluster(Path(tmp))
            lock = Path(tmp) / "run.lock"
            lock.mkdir()
            (lock / "pid").write_text(str(os.getpid()), encoding="utf-8")
            result = run(["--dry-run"], fake.env)
            still_there = lock.exists()
        self.assertEqual(result.returncode, 0, result.stderr)
        self.assertTrue(still_there)

    def test_failed_reboot_ssh_stops_with_the_node_still_cordoned(self) -> None:
        with tempfile.TemporaryDirectory() as tmp:
            fake = FakeCluster(Path(tmp), dow="6", ssh_exit=255)
            result = run(
                ["--execute", "--approval", "appr_ok", "--nodes", self.TWO_NODES],
                arm_approval(fake.env),
            )
            log = fake.kubectl_text()
            ssh = fake.ssh_text()
        self.assertNotEqual(result.returncode, 0)
        self.assertIn("could not schedule the reboot on ubt-k3s-04 (ssh exit 255)", result.stderr)
        self.assertIn("cordon ubt-k3s-04", log)
        self.assertNotIn("uncordon", log)
        self.assertNotIn("get node", log)
        self.assertNotIn("cordon ubt-k3s-02", log)
        self.assertNotIn("192.168.10.70", ssh)
        self.assertNotIn("rolling-reboot: complete", result.stdout)

    def test_execute_without_the_owner_kubeconfig_is_refused(self) -> None:
        with tempfile.TemporaryDirectory() as tmp:
            fake = FakeCluster(Path(tmp), dow="6")
            env = arm_approval(fake.env)
            env["OWNER_KUBECONFIG"] = str(Path(tmp) / "missing.yaml")
            env["KUBECONFIG"] = str(Path(tmp) / "admin.yaml")
            result = run(["--execute", "--approval", "appr_ok"], env)
            called = fake.kubectl_text()
        self.assertNotEqual(result.returncode, 0)
        self.assertIn("REFUSED: --execute needs the Owner kubeconfig", result.stderr)
        self.assertEqual(called, "")

    def test_execute_without_the_node_key_is_refused(self) -> None:
        with tempfile.TemporaryDirectory() as tmp:
            fake = FakeCluster(Path(tmp), dow="6")
            env = arm_approval(fake.env)
            env["BIFROST_SSH_KEY"] = str(Path(tmp) / "missing-key")
            result = run(["--execute", "--approval", "appr_ok"], env)
            called = fake.kubectl_text()
        self.assertNotEqual(result.returncode, 0)
        self.assertIn("REFUSED: --execute needs the node key", result.stderr)
        self.assertEqual(called, "")

    # W-48: an approved rolling_reboot is claimed once and gets its result.
    def test_approved_run_claims_once_and_posts_the_result(self) -> None:
        with tempfile.TemporaryDirectory() as tmp:
            fake = FakeCluster(Path(tmp), dow="6")
            home = Path(tmp) / "home"
            result = run(
                ["--execute", "--approval", "#7", "--nodes", self.TWO_NODES],
                arm_claim(fake.env, home),
            )
            curl = fake.curl_text()
            output = home / ".bifrost-owner" / "run-output" / "appr_7.log"
            mode = stat.S_IMODE(output.stat().st_mode)
        self.assertEqual(result.returncode, 0, result.stdout + result.stderr)
        self.assertIn("auth=yes url=http://platform.test/api/v1/approvals/7", curl)
        claims = posts(curl, "claim")
        self.assertEqual(len(claims), 1, curl)
        self.assertIn("auth=run", claims[0]["line"])
        self.assertEqual(claims[0]["data"]["id"], "appr_7")
        self.assertEqual(claims[0]["data"]["runners"], ["owner"])
        results = posts(curl, "result")
        self.assertEqual(len(results), 1, curl)
        self.assertIn("/api/v1/approvals/appr_7/result", results[0]["line"])
        posted = results[0]["data"]
        self.assertEqual(posted["lease_id"], "0a1b2c")
        self.assertTrue(posted["started"])
        self.assertEqual(posted["exit_code"], 0)
        self.assertRegex(posted["output_sha256"], r"^[0-9a-f]{64}$")
        self.assertLessEqual(len(posted["output_tail"].encode()), 2048)
        self.assertEqual(mode, 0o600)
        self.assertNotIn("run-test-token", result.stdout + result.stderr)
        self.assertNotIn("run-test-token", curl)

    def test_claim_held_elsewhere_does_not_cordon(self) -> None:
        with tempfile.TemporaryDirectory() as tmp:
            fake = FakeCluster(Path(tmp), dow="6")
            env = arm_claim(fake.env, Path(tmp) / "home")
            env["FAKE_CLAIM_CODE"] = "409"
            env["FAKE_CLAIM_JSON"] = '{"error":"not claimable","status":"running"}'
            result = run(["--execute", "--approval", "appr_7", "--nodes", self.TWO_NODES], env)
            called = fake.kubectl_text()
            curl = fake.curl_text()
        self.assertNotEqual(result.returncode, 0)
        self.assertIn("could not claim approval appr_7 (HTTP 409)", result.stderr)
        self.assertNotIn("cordon", called)
        self.assertEqual(posts(curl, "result"), [])

    def test_weekday_refusal_does_not_use_up_the_approval(self) -> None:
        with tempfile.TemporaryDirectory() as tmp:
            fake = FakeCluster(Path(tmp), dow="3")
            result = run(
                ["--execute", "--approval", "#7"],
                arm_claim(fake.env, Path(tmp) / "home"),
            )
            curl = fake.curl_text()
        self.assertNotEqual(result.returncode, 0)
        self.assertIn("Saturday and Sunday", result.stderr)
        self.assertEqual(posts(curl, "claim"), [])

    def test_failed_claimed_run_posts_the_exit_and_asks_for_a_new_approval(self) -> None:
        with tempfile.TemporaryDirectory() as tmp:
            fake = FakeCluster(Path(tmp), dow="6", fail_cordon=True)
            result = run(
                ["--execute", "--approval", "#7", "--nodes", self.TWO_NODES],
                arm_claim(fake.env, Path(tmp) / "home"),
            )
            curl = fake.curl_text()
        self.assertNotEqual(result.returncode, 0)
        self.assertIn("request a new rolling_reboot approval", result.stderr)
        results = posts(curl, "result")
        self.assertEqual(len(results), 1, curl)
        self.assertNotEqual(results[0]["data"]["exit_code"], 0)

    def test_running_unknown_and_host_records_are_refused(self) -> None:
        cases = (
            (APPROVED.replace('"status":"approved"', '"status":"running"'), "status=running"),
            (APPROVED.replace('"status":"approved"', '"status":"unknown"'), "status=unknown"),
            (APPROVED.replace('"runner":"owner"', '"runner":"host"'), "runner=host"),
            (APPROVED.replace("2099-01-01", "2000-01-01"), "past its execution deadline"),
        )
        for body, marker in cases:
            with self.subTest(marker=marker):
                with tempfile.TemporaryDirectory() as tmp:
                    fake = FakeCluster(Path(tmp), dow="6")
                    result = run(
                        ["--execute", "--approval", "appr_7"],
                        arm_claim(fake.env, Path(tmp) / "home", body),
                    )
                    called = fake.kubectl_text()
                    curl = fake.curl_text()
                self.assertNotEqual(result.returncode, 0)
                self.assertIn(marker, result.stderr)
                self.assertNotIn("cordon", called)
                self.assertEqual(posts(curl, "claim"), [])


if __name__ == "__main__":
    unittest.main()
