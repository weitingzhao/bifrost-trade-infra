"""scripts/cicd/repo_lists.py and the scripts that take their repository lists from it.

Origin of every test here: 决定 2026-12-01：新仓库 CI 照模板生成（R0C）. new_repo_ci.py's
checklist still sent lists to be edited by hand for a new repository, each its own copy of the
registry (k8s/cicd/repositories.yaml): ensure-push-webhooks.sh read
agent-config/gitea-primary.txt (public repositories only, so bifrost-engine's webhook was not
in it), install-ci-webhooks.sh named eleven repositories, and install-ci-triggers.sh three of
the five CI pipelines. The cases check that each list is the registry's
(read against the triggers), follows a repository added to it with the CI new_repo_ci.py
renders, and leaves out one the registry lacks or retires.

Loopback only (the fake Gitea API of the webhook scripts); no cluster, kubectl is a stub.
"""
from __future__ import annotations

import importlib.util
import json
import os
import shutil
import subprocess
import sys
import tempfile
import threading
import unittest
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from pathlib import Path

import yaml

HERE = Path(__file__).resolve().parent
ROOT = HERE.parents[1]


def load(name, path):
    spec = importlib.util.spec_from_file_location(name, path)
    module = importlib.util.module_from_spec(spec)
    sys.modules[name] = module  # dataclasses look their module up there
    spec.loader.exec_module(module)
    return module


lists = load("repo_lists", ROOT / "scripts/cicd/repo_lists.py")
gen = load("new_repo_ci", ROOT / "scripts/cicd/new_repo_ci.py")

# What the reader is expected to give on the real files, by name: the registry's active rows.
ACTIVE = [r["name"] for r in yaml.safe_load((ROOT / lists.REGISTRY).read_text())["repositories"]
          if r.get("tier") != "retired"]


# Reference reading with PyYAML -------------------------------------------------------------------

LOADER = getattr(yaml, "CSafeLoader", yaml.SafeLoader)


def yaml_docs(path):
    return [d for d in yaml.load_all(path.read_text(), Loader=LOADER) if isinstance(d, dict)]


def yaml_tekton(root):
    triggers, templates, pipelines = [], {}, {}
    for path in sorted((root / lists.TEKTON).glob("*.yaml")):
        for d in yaml_docs(path):
            name = (d.get("metadata") or {}).get("name")
            if d.get("kind") == "Pipeline":
                pipelines.setdefault(name, []).append(path.relative_to(root).as_posix())
            elif d.get("kind") == "TriggerTemplate":
                runs = [r for r in d["spec"].get("resourcetemplates", []) if r.get("kind") == "PipelineRun"]
                run = runs[0] if runs else {}
                templates[name] = ((run.get("spec") or {}).get("pipelineRef") or {}).get("name", ""), \
                    ((run.get("metadata") or {}).get("labels") or {}).get("bifrost.io/repo", "")
            elif d.get("kind") == "EventListener" and name == lists.LISTENER:
                for t in d["spec"]["triggers"]:
                    cel = " && ".join(p["value"] for i in t.get("interceptors", []) for p in i.get("params", [])
                                      if p.get("name") == "filter")
                    triggers.append((t["name"], " ".join(cel.split()), (t.get("template") or {}).get("ref", "")))
    return triggers, templates, pipelines


def yaml_lists(root):
    """The four lists computed from PyYAML's reading, by the rules repo_lists.py states."""
    rows = yaml.safe_load((root / lists.REGISTRY).read_text())["repositories"]
    triggers, templates, _ = yaml_tekton(root)
    routed, own = set(), {}
    for _, cel, tt in triggers:
        names = lists.named(cel)
        routed |= names
        pipeline, label = templates.get(tt, ("", ""))
        if pipeline.startswith("bifrost-ci-"):
            for n in names:
                if label == n or label.startswith("$("):
                    own.setdefault(n, set()).add(pipeline)
    lands = any(templates.get(tt, ("",))[0] == "bifrost-land" for _, _, tt in triggers)
    live = [r for r in rows if r.get("tier") != "retired"]
    return {
        "webhook": [r["name"] for r in live if r["name"] in routed or r.get("public") is True
                    or (lands and r.get("ready") is True)],
        "ci": [r["name"] for r in live if r["name"] in own],
        "pipelines": sorted({p for r in live if r["name"] in own for p in own[r["name"]]}),
    }


# A copy of the parts of the checkout the scripts read, to change the registry in -----------------

def infra_tree(dst: Path, scripts=()) -> Path:
    """dst holding the registry, the Tekton files, the reader and the given scripts (relative)."""
    (dst / "k8s/cicd").mkdir(parents=True, exist_ok=True)
    shutil.copy(ROOT / lists.REGISTRY, dst / lists.REGISTRY)
    shutil.copytree(ROOT / lists.TEKTON, dst / lists.TEKTON)
    for rel in ("scripts/cicd/repo_lists.py", *scripts):
        (dst / rel).parent.mkdir(parents=True, exist_ok=True)
        shutil.copy(ROOT / rel, dst / rel)
    return dst


def add_repo(root: Path, repo: str, register=True, ci=True, tier="experiment", public=False, ready=False):
    """A repository as new_repo_ci.py makes it: its rendered pipeline file and trigger (ci), and
    the registry row Foundation adds (register)."""
    if ci:
        out = gen.render("node", repo)
        (root / out["path"]).write_text(out["pipeline"])
        trigger = root / gen.TRIGGER
        trigger.write_text(gen.add_trigger(trigger.read_text(), out["trigger"], out["trigger_name"], repo))
    if register:
        row = (f"  - {{name: {repo}, tier: {tier}, domain: payload, public: {str(public).lower()}, "
               f"ready: {str(ready).lower()}, purpose: \"fixture, test_repo_lists.py\"}}\n")
        with (root / lists.REGISTRY).open("a") as f:
            f.write(row)


def every_list(root):
    return {"webhook": lists.webhook_repos(root), "ci": lists.ci_repos(root),
            "pipelines": lists.ci_pipelines(root), "files": lists.ci_pipeline_files(root)}


class Reader(unittest.TestCase):
    def setUp(self):
        self._tmp = tempfile.TemporaryDirectory()
        self.tmp = Path(self._tmp.name)

    def tearDown(self):
        self._tmp.cleanup()

    def test_it_reads_the_real_files_as_pyyaml_does(self):
        rows = yaml.safe_load((ROOT / lists.REGISTRY).read_text())["repositories"]
        self.assertEqual(lists.registry(ROOT), rows)
        triggers, templates, pipelines = lists.tekton(ROOT)
        y_triggers, y_templates, y_pipelines = yaml_tekton(ROOT)
        self.assertEqual([(t.name, " ".join(t.filter.split()), t.template) for t in triggers], y_triggers)
        self.assertEqual({k: (v.pipeline, v.repo_label) for k, v in templates.items()}, y_templates)
        self.assertEqual(pipelines, y_pipelines)

    def test_the_lists_on_the_real_files_are_the_registrys(self):
        self.assertEqual({k: v for k, v in every_list(ROOT).items() if k != "files"}, yaml_lists(ROOT))
        got = every_list(ROOT)
        for name in got["webhook"] + got["ci"]:
            self.assertIn(name, ACTIVE)
        # the case that started R0C: engine has a trigger and is ready, so it gets a webhook and its pipeline is installed
        self.assertIn("bifrost-engine", got["webhook"])
        self.assertIn("bifrost-engine", got["ci"])
        self.assertIn("bifrost-ci-engine", got["pipelines"])
        # ui's push runs the frontend's and the platform's CI, recorded under those: none of its own
        self.assertIn("bifrost-ui", got["webhook"])
        self.assertNotIn("bifrost-ui", got["ci"])
        # no trigger, not public, not ready: no webhook (a delivery nothing routes looks wired)
        for name in ("bifrost-finance", "repo-template", "primary-probe"):
            self.assertNotIn(name, got["webhook"])
        # retired: in no list
        self.assertNotIn("bifrost-analytics", got["webhook"] + got["ci"])
        self.assertEqual(got["files"], sorted(f"k8s/cicd/tekton/pipeline-ci-{p[len('bifrost-ci-'):]}.yaml"
                                              for p in got["pipelines"]))
        self.assertNotIn("bifrost-trade-infra", lists.ci_repos(ROOT, ("bifrost-trade-infra",)))
        self.assertNotIn("bifrost-ci-infra", lists.ci_pipelines(ROOT, ("bifrost-trade-infra",)))

    def test_a_registered_repository_with_its_ci_is_in_every_list(self):
        root = infra_tree(self.tmp / "infra")
        before = every_list(root)
        add_repo(root, "bifrost-foo")
        after = every_list(root)
        self.assertEqual(after["webhook"], before["webhook"] + ["bifrost-foo"])
        self.assertEqual(after["ci"], before["ci"] + ["bifrost-foo"])
        self.assertEqual(after["pipelines"], sorted(before["pipelines"] + ["bifrost-ci-foo"]))
        self.assertEqual(after["files"], sorted(before["files"] + ["k8s/cicd/tekton/pipeline-ci-foo.yaml"]))
        self.assertEqual({k: v for k, v in after.items() if k != "files"}, yaml_lists(root))

    def test_a_repository_the_registry_lacks_or_retires_is_in_none(self):
        root = infra_tree(self.tmp / "infra")
        before = every_list(root)
        add_repo(root, "bifrost-foo", register=False)  # its trigger and pipeline, no row
        add_repo(root, "bifrost-bar", tier="retired")
        self.assertEqual(every_list(root), before)

    def test_a_row_alone_is_a_webhook_only_when_public_or_ready(self):
        root = infra_tree(self.tmp / "infra")
        before = every_list(root)
        add_repo(root, "bifrost-quiet", ci=False)
        add_repo(root, "bifrost-open", ci=False, public=True)
        add_repo(root, "bifrost-lands", ci=False, ready=True)
        after = every_list(root)
        self.assertEqual(after["webhook"], before["webhook"] + ["bifrost-open", "bifrost-lands"])
        self.assertEqual(after["ci"], before["ci"])

    def test_a_block_style_row_reads_as_a_flow_one(self):
        root = infra_tree(self.tmp / "infra")
        with (root / lists.REGISTRY).open("a") as f:
            f.write("  - name: bifrost-block\n    tier: payload  # a comment\n    public: true\n    ready: false\n")
        self.assertEqual(lists.registry(root), yaml.safe_load((root / lists.REGISTRY).read_text())["repositories"])
        self.assertIn("bifrost-block", lists.webhook_repos(root))

    def test_what_it_cannot_place_is_refused(self):
        root = infra_tree(self.tmp / "infra")
        reg = root / lists.REGISTRY
        good = reg.read_text()
        reg.write_text(good + "  - {tier: payload}\n")
        with self.assertRaisesRegex(lists.Unreadable, "no name"):
            lists.registry(root)
        reg.write_text(good + "  - {name: bifrost-platform, tier: payload}\n")
        with self.assertRaisesRegex(lists.Unreadable, "listed twice"):
            lists.registry(root)
        reg.write_text("other: []\n")
        with self.assertRaisesRegex(lists.Unreadable, "no repositories"):
            lists.registry(root)
        reg.write_text(good)
        trigger = root / gen.TRIGGER
        trigger.write_text(trigger.read_text().replace("name: bifrost-ci\n", "name: bifrost-other\n"))
        with self.assertRaisesRegex(lists.Unreadable, "0 EventListener bifrost-ci"):
            lists.tekton(root)
        r = subprocess.run([sys.executable, "-I", str(root / "scripts/cicd/repo_lists.py"), "--root", str(root),
                            "ci-repos"], capture_output=True, text=True)
        self.assertEqual((r.returncode, r.stdout), (2, ""))
        self.assertIn("EventListener bifrost-ci", r.stderr)

    def test_the_command_line(self):
        r = subprocess.run([sys.executable, "-I", str(ROOT / "scripts/cicd/repo_lists.py"), "ci-repos",
                            "--except", "bifrost-trade-infra"], capture_output=True, text=True)
        self.assertEqual(r.returncode, 0, r.stderr)
        self.assertEqual(r.stdout.split(), lists.ci_repos(ROOT, ("bifrost-trade-infra",)))


# The webhook scripts ------------------------------------------------------------------------------

class FakeHooks:
    """GET/POST/PATCH /api/v1/repos/<org>/<repo>/hooks[/<id>]: every repository has a right hook
    already unless it is in `missing`; calls are kept."""

    def __init__(self, el_url, missing=()):
        self.calls, outer = [], self
        hook = {"id": 1, "type": "gitea", "active": True, "events": ["push"],
                "config": {"url": el_url, "content_type": "json", "http_method": "post"}}
        made = set()

        class H(BaseHTTPRequestHandler):
            def _go(self):
                n = int(self.headers.get("Content-Length") or 0)
                if n:
                    self.rfile.read(n)
                outer.calls.append(f"{self.command} {self.path}")
                parts = self.path.split("/")
                repo = parts[5] if len(parts) > 5 else ""
                if self.path.endswith("/version"):
                    body = {"version": "1.21"}
                elif self.command == "POST":
                    made.add(repo)
                    body = hook
                elif self.command == "GET":
                    body = [] if repo in missing and repo not in made else [hook]
                else:
                    body = hook
                data = json.dumps(body).encode()
                self.send_response(200)
                self.send_header("Content-Type", "application/json")
                self.send_header("Content-Length", str(len(data)))
                self.end_headers()
                self.wfile.write(data)

            do_GET = do_POST = do_PATCH = _go

            def log_message(self, *a):
                pass

        self.server = ThreadingHTTPServer(("127.0.0.1", 0), H)
        threading.Thread(target=self.server.serve_forever, daemon=True).start()

    @property
    def port(self):
        return self.server.server_address[1]

    def repos(self, method="GET"):
        return [c.split("/")[5] for c in self.calls if c.startswith(method + " ") and "/hooks" in c]

    def close(self):
        self.server.shutdown()
        self.server.server_close()


EL = "http://el-bifrost-ci.cicd.svc.cluster.local:8080"


def real_env(**more):
    """os.environ without scripts/gitea/file_http_fixture.py's process-wide stand-ins (a curl and
    a sitecustomize answering from files, put on PATH and PYTHONPATH when test_gitea_scripts.py is
    imported in the same pytest process): these scripts talk to the loopback server here."""
    env = dict(os.environ)
    fixture = env.pop("GITEA_TEST_HTTP_DIR", None)
    if fixture:
        for key in ("PATH", "PYTHONPATH"):
            env[key] = os.pathsep.join(p for p in env.get(key, "").split(os.pathsep) if p and p != fixture)
    env.update(more)
    return env


class WebhookScripts(unittest.TestCase):
    def setUp(self):
        self._tmp = tempfile.TemporaryDirectory()
        self.tmp = Path(self._tmp.name)
        self.api = FakeHooks(EL, missing=("bifrost-foo",))
        self.addCleanup(self.api.close)

    def tearDown(self):
        self._tmp.cleanup()

    def ensure(self, root, *args, extra=None):
        env = real_env()
        env.update({"GITEA_TOKEN": "fixture-admin-token", "GITEA_API": f"http://127.0.0.1:{self.api.port}/api/v1",
                    "GITEA_GIT_BASE": f"http://127.0.0.1:{self.api.port}", "HOME": str(self.tmp)})
        env.pop("PRIMARY_LIST", None)
        env.update(extra or {})
        return subprocess.run(["bash", str(root / "scripts/gitea/ensure-push-webhooks.sh"), *args],
                              env=env, capture_output=True, text=True, timeout=120)

    def install(self, root, extra=None):
        """install-ci-webhooks.sh with a kubectl that only stays up as the port-forward would."""
        bin_dir = self.tmp / "bin"
        bin_dir.mkdir(exist_ok=True)
        (bin_dir / "kubectl").write_text("#!/bin/sh\nexec sleep 30\n")
        (bin_dir / "kubectl").chmod(0o755)
        env = real_env()
        env.update({"GITEA_ADMIN_TOKEN": "fixture-admin-token", "GITEA_LOCAL_PORT": str(self.api.port),
                    "KUBECONFIG": str(self.tmp / "kubeconfig"), "PATH": f"{bin_dir}:{env['PATH']}",
                    "NO_PROXY": "*", "no_proxy": "*"})
        env.pop("REPOS", None)
        env.update(extra or {})
        return subprocess.run(["bash", str(root / "scripts/k3s/install-ci-webhooks.sh")],
                              env=env, capture_output=True, text=True, timeout=120)

    def tree(self):
        return infra_tree(self.tmp / "infra", ("scripts/gitea/ensure-push-webhooks.sh", "scripts/gitea/lib.sh",
                                               "scripts/k3s/install-ci-webhooks.sh"))

    def test_ensure_takes_the_registrys_repositories_by_default(self):
        r = self.ensure(ROOT)
        self.assertEqual(r.returncode, 0, r.stdout + r.stderr)
        self.assertEqual(self.api.repos("GET"), lists.webhook_repos(ROOT))
        self.assertIn("bifrost-engine", self.api.repos("GET"))  # not public: gitea-primary.txt never had it
        self.assertEqual(self.api.repos("POST"), [])

    def test_ensure_follows_a_repository_added_to_the_registry(self):
        root = self.tree()
        add_repo(root, "bifrost-foo")
        add_repo(root, "bifrost-gone", register=False)
        r = self.ensure(root)
        self.assertEqual(r.returncode, 0, r.stdout + r.stderr)
        self.assertEqual(self.api.repos("GET").count("bifrost-foo"), 2)  # read, created, read back
        self.assertEqual(self.api.repos("POST"), ["bifrost-foo"])
        self.assertIn("bifrost-foo: push webhook created and read back", r.stdout)
        self.assertNotIn("bifrost-gone", self.api.repos("GET"))

    def test_ensure_still_takes_arguments_and_a_list_file(self):
        r = self.ensure(ROOT, "bifrost-ui")
        self.assertEqual((r.returncode, self.api.repos("GET")), (0, ["bifrost-ui"]), r.stderr)
        listing = self.tmp / "list.txt"
        listing.write_text("# a list\nbifrost-research\n\nbifrost-platform  # main\n")
        self.api.calls.clear()
        r = self.ensure(ROOT, extra={"PRIMARY_LIST": str(listing)})
        self.assertEqual((r.returncode, self.api.repos("GET")), (0, ["bifrost-research", "bifrost-platform"]), r.stderr)

    def test_ensure_refuses_an_unreadable_registry(self):
        root = self.tree()
        (root / lists.REGISTRY).write_text("other: []\n")
        r = self.ensure(root)
        self.assertEqual(r.returncode, 1)
        self.assertIn("cannot read the repositories from the registry", r.stderr)
        self.assertEqual(self.api.calls, [])

    def test_install_takes_the_registrys_repositories_by_default(self):
        root = self.tree()
        add_repo(root, "bifrost-foo")
        add_repo(root, "bifrost-gone", register=False)
        r = self.install(root)
        self.assertEqual(r.returncode, 0, r.stdout + r.stderr)
        self.assertEqual(self.api.repos("GET"), lists.webhook_repos(root))
        self.assertIn("bifrost-foo", self.api.repos("GET"))
        self.assertNotIn("bifrost-gone", self.api.repos("GET"))
        self.assertEqual(self.api.repos("POST"), ["bifrost-foo"])
        self.assertEqual(sorted(self.api.repos("PATCH")), sorted(n for n in lists.webhook_repos(root) if n != "bifrost-foo"))

    def test_install_still_takes_repos(self):
        r = self.install(ROOT, extra={"REPOS": "bifrost-ui bifrost-research"})
        self.assertEqual(r.returncode, 0, r.stdout + r.stderr)
        self.assertEqual(self.api.repos("GET"), ["bifrost-ui", "bifrost-research"])

    def test_install_refuses_an_unreadable_registry(self):
        root = self.tree()
        (root / lists.REGISTRY).write_text("other: []\n")
        r = self.install(root)
        self.assertEqual(r.returncode, 1)
        self.assertIn("Cannot read the repositories", r.stderr)
        self.assertEqual(self.api.calls, [])


# install-ci-triggers.sh ---------------------------------------------------------------------------

class TriggersScript(unittest.TestCase):
    def setUp(self):
        self._tmp = tempfile.TemporaryDirectory()
        self.tmp = Path(self._tmp.name)
        self.log = self.tmp / "kubectl.log"
        bin_dir = self.tmp / "bin"
        bin_dir.mkdir()
        (bin_dir / "kubectl").write_text(f'#!/bin/sh\necho "$*" >> "{self.log}"\n')
        (bin_dir / "kubectl").chmod(0o755)
        (self.tmp / "kubeconfig").write_text("")
        self.env = real_env()
        self.env.update({"KUBECONFIG": str(self.tmp / "kubeconfig"), "SKIP_TRIGGERS_INSTALL": "1",
                         "PATH": f"{bin_dir}:{self.env['PATH']}"})

    def tearDown(self):
        self._tmp.cleanup()

    def tree(self):
        return infra_tree(self.tmp / "infra", ("scripts/k3s/install-ci-triggers.sh", "scripts/k3s/versions.env"))

    def applied(self, root):
        prefix = f"apply -f {root}/"
        return [line[len(prefix):] for line in self.log.read_text().splitlines()
                if line.startswith(prefix) and "/pipeline-ci-" in line]

    def run_script(self, root):
        return subprocess.run(["bash", str(root / "scripts/k3s/install-ci-triggers.sh")], env=self.env,
                              capture_output=True, text=True, timeout=120)

    def test_it_applies_every_registered_repositorys_ci_pipeline(self):
        root = self.tree()
        add_repo(root, "bifrost-foo")
        add_repo(root, "bifrost-gone", register=False)
        r = self.run_script(root)
        self.assertEqual(r.returncode, 0, r.stdout + r.stderr)
        self.assertEqual(self.applied(root), lists.ci_pipeline_files(root))
        self.assertIn("k8s/cicd/tekton/pipeline-ci-foo.yaml", self.applied(root))
        self.assertIn("k8s/cicd/tekton/pipeline-ci-engine.yaml", self.applied(root))
        self.assertNotIn("k8s/cicd/tekton/pipeline-ci-gone.yaml", self.applied(root))
        self.assertIn("bifrost-foo", r.stdout.splitlines()[-3])  # the webhook reminder's Repos: line

    def test_an_unreadable_registry_applies_nothing(self):
        root = self.tree()
        (root / lists.REGISTRY).write_text("other: []\n")
        r = self.run_script(root)
        self.assertEqual(r.returncode, 1)
        self.assertIn("Cannot read the CI pipelines", r.stderr)
        self.assertFalse(self.log.exists() and "apply" in self.log.read_text())


class Checklist(unittest.TestCase):
    def test_the_lists_that_follow_the_registry_are_not_to_do_by_hand(self):
        manual = "\n".join(gen.MANUAL)
        self.assertNotIn("ensure-push-webhooks.sh <repo>", manual)
        self.assertIn("ci_gate.py CI_PIPELINES", manual)


if __name__ == "__main__":
    unittest.main()
