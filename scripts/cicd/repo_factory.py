#!/usr/bin/env python3
"""Make the repositories the registry lists, change their rows, and retire the ones it retires.

The request is a row of k8s/cicd/repositories.yaml with ci: repo; nothing else has to be done:

  request   run by whoever wants the repository (agents through MCP request_repository), in an infra
            checkout: adds the row, changes it or makes it tier: retired, with the repository's line in
            AGENT_FACTS.md, and pushes that to infra's ready/ with the caller's own Git access.
              repo_factory.py request --op add --name bifrost-x --tier shared --domain ui --purpose "what it is for"
              repo_factory.py request --op change --name bifrost-x --purpose "another line"
              repo_factory.py request --op retire --name bifrost-x     (read get_repo_users first)
            change of a retired one brings it back. One request lands at a time. --check says what would
            be done and everything that stands against it, and pushes nothing (MCP check_repository).
            Both answer one JSON object.
  reconcile run by Pipeline bifrost-repo-factory (k8s/cicd/tekton/pipeline-repo-factory.yaml) when
            infra's main moves. For a row not made yet: the repository,
            private, with its first commit from templates/repo-<kind>, main's rule and the CI
            webhook; then one commit of its own through ready/ to main, which proves push, CI and
            landing. For a retired row: the repository is archived (read-only, nothing deleted); a
            row no longer retired takes it out of the archive. What is there already is read and left alone, so a run
            that stopped half way is finished by the next one (start_pipeline_run, no parameters).

The registry is the request because a pipeline started through the platform takes commit ids only,
and because a row is wanted anyway: one change, judged by infra's CI, with its author in git.

The Gitea account bifrost-repo-factory administers only the repositories it made (a Gitea
organisation member who creates a repository becomes its administrator), so reconcile cannot change
or archive any other.

A row made here says ci: repo: its CI is the one Pipeline bifrost-ci-repo, which a push reaches by
the webhook's path (/factory) and the landing by the row, so a new repository adds no Tekton object.

Not done: the tag rule (Gitea 1.21 has no API for it), a public copy on GitHub (the Owner's card),
tier: foundation (the Owner's card, check_repo_registry.py CONDITIONS).
"""
from __future__ import annotations

import argparse
import base64
import json
import os
import re
import subprocess
import sys
import tempfile
import time
import urllib.error
import urllib.parse
import urllib.request
import uuid
from pathlib import Path

import yaml

ROOT = Path(__file__).resolve().parents[2]
TEMPLATES = Path(__file__).resolve().parent / "templates"
GITEA = "http://gitea.cicd.svc.cluster.local:3000"
ORG = "bifrost"
INFRA = "bifrost-trade-infra"
REGISTRY = "k8s/cicd/repositories.yaml"
FACTS = "agent-config/AGENT_FACTS.md"
HOOK_URL = "http://el-bifrost-ci.cicd.svc.cluster.local:8080/factory"
OWNER = "weitingzhao"
MERGER = "bifrost-merger"
TEAM = "maintainers"
CI = "repo"
MARK = "made by bifrost-repo-factory"
WORK = "LANE-FDNREPOFACTORY"
NAME = re.compile(r"bifrost-[a-z0-9]([a-z0-9-]{0,58}[a-z0-9])?")
DOMAIN = re.compile(r"[a-z][a-z0-9-]{1,31}")
TIERS = ("experiment", "payload", "shared")
KIND = "node"  # the one first-commit template; a second kind is a field of the row
AREA = {"experiment": "试验", "payload": "载荷", "shared": "共享"}


class Refused(Exception):
    """A request that is not carried out, or a step that did not end well; the message says why."""


def wrong(name, tier, domain, purpose, domains=None):
    """Everything wrong with a row, each with what would be right."""
    out = []
    if not NAME.fullmatch(name):
        out.append(f"name {name!r}: bifrost- and then lower case letters, digits and dashes, at most 60 more characters "
                   "(bifrost-price-charts)")
    if tier not in TIERS:
        out.append(f"tier {tier!r}: experiment (temporary), payload (a business application or plugin) or shared (several "
                   "repositories depend on it); foundation is the Owner's card")
    if not DOMAIN.fullmatch(domain) or (domains and domain not in domains):
        out.append(f"domain {domain!r}: whose it is, one of {', '.join(sorted(domains)) if domains else 'the domain ids'}")
    if not 10 <= len(purpose) <= 200 or not purpose.isprintable() or re.search(r'["\\|`#{}]', purpose):
        out.append('purpose: one line of 10 to 200 characters saying what it is for, none of " \\ | ` # { }')
    return out


def checked(name, tier, domain, purpose):
    bad = wrong(name, tier, domain, purpose)
    if bad:
        raise Refused("; ".join(bad))


# The registry's text ------------------------------------------------------------------------------

def rows(text):
    return {r["name"]: r for r in (yaml.safe_load(text) or {}).get("repositories") or []}


def registry_with(text, name, tier, domain, purpose):
    """The registry with the repository's row last; unchanged when the same row is there."""
    want = {"name": name, "tier": tier, "domain": domain, "public": False, "ready": True, "ci": CI, "purpose": purpose}
    before = rows(text)
    if name in before:
        if before[name] != want:
            raise Refused(f"{REGISTRY} has another row for {name}; change it there")
        return text
    out = text.rstrip("\n") + (f"\n  - {{name: {name}, tier: {tier}, domain: {domain}, public: false, ready: true, "
                               f'ci: {CI}, purpose: "{purpose}"}}\n')
    if rows(out) != {**before, name: want}:
        raise Refused(f"{REGISTRY}: the new row did not parse back")
    return out


def registry_changed(text, name, **fields):
    """The registry with fields of the repository's row set to others."""
    before = rows(text)
    row = before.get(name)
    if row is None or row.get("ci") != CI:
        raise Refused(f"{name} is not a repository this pipeline made ({REGISTRY})")
    want = {**row, **fields}
    if want == row:
        return text
    lines = text.splitlines(keepends=True)
    (at,) = [i for i, line in enumerate(lines) if re.match(r"\s*- \{name: %s," % re.escape(name), line)]
    for key, value in fields.items():
        new = {True: "true", False: "false"}.get(value, f'"{value}"' if key == "purpose" else value)
        lines[at] = re.sub(r'\b%s: ("[^"]*"|[^,}]*)' % key, lambda m: f"{key}: {new}", lines[at], count=1)
    out = "".join(lines)
    if rows(out) != {**before, name: want}:
        raise Refused(f"{REGISTRY}: the changed row did not parse back")
    return out


def registry_retired(text, name):
    return registry_changed(text, name, tier="retired", ready=False)


SECTION = re.compile(r"(^## 2\. [^\n]*?)(\d+)( 个，另列 )(\d+)( 个已归档)", re.M)


def facts_with(text, name, tier, purpose):
    if f"| `{name}` |" in text:
        return text
    table = [m for m in re.finditer(r"^\| `bifrost-analytics` \|.*\n", text, re.M)]
    if not table or not SECTION.search(text):
        raise Refused(f"{FACTS}: section 2's table is not where it was; add {name} by hand")
    at = table[0].start()
    out = text[:at] + f"| `{name}` | — | {AREA[tier]} | {purpose}；私有 |\n" + text[at:]
    return SECTION.sub(lambda m: f"{m[1]}{int(m[2]) + 1}{m[3]}{m[4]}{m[5]}", out, count=1)


def facts_changed(text, name, tier, purpose):
    """The fact table with the repository's line as its row says; the counts follow it in or out of retirement."""
    line = re.search(r"^\| `%s` \|.*\n" % re.escape(name), text, re.M)
    if line is None:
        return text
    new = f"| `{name}` | — | **已归档** | 只读 |\n" if tier == "retired" else f"| `{name}` | — | {AREA[tier]} | {purpose}；私有 |\n"
    out = text[:line.start()] + new + text[line.end():]
    n = ("已归档" in line[0]) - (tier == "retired")
    return SECTION.sub(lambda m: f"{m[1]}{int(m[2]) + n}{m[3]}{int(m[4]) - n}{m[5]}", out, count=1)


def facts_retired(text, name):
    return facts_changed(text, name, "retired", "")


def template(kind, values):
    """{path: text} of the first commit."""
    base = TEMPLATES / f"repo-{kind}"
    out = {}
    for path in sorted(base.rglob("*.tmpl")):
        rel = path.relative_to(base).as_posix()[:-len(".tmpl")]
        rel = ".gitignore" if rel == "gitignore" else rel
        out[rel] = re.sub(r"\{\{(\w+)\}\}", lambda m: values[m.group(1)], path.read_text())
    return out


def main_rule():
    """protection_policy.py's main rule of a repository that takes ready/ and push-main.sh, plus
    the lander of ready/ (bifrost-merger) by name: in a new repository no other rule admits it."""
    users = [OWNER, MERGER]
    return {"rule_name": "main", "enable_push": True, "enable_push_whitelist": True,
            "push_whitelist_teams": [TEAM], "push_whitelist_usernames": users,
            "push_whitelist_deploy_keys": False, "unprotected_file_patterns": "",
            "enable_merge_whitelist": True, "merge_whitelist_teams": [TEAM], "merge_whitelist_usernames": users}


def commit_message(subject, who="", body=""):
    trailers = [f"Change-Id: I{uuid.uuid4().hex}{uuid.uuid4().hex[:8]}", f"Work: {WORK}"]
    session = re.fullmatch(r"(?:thread:)?local_([0-9a-f-]{36})", who or "")
    if session:
        trailers.append(f"Claude-Session: {session[1]}")
    return "\n\n".join(p for p in (subject, body, "\n".join(trailers)) if p) + "\n"


# Gitea --------------------------------------------------------------------------------------------

class NoRedirect(urllib.request.HTTPRedirectHandler):
    def redirect_request(self, *a, **k):
        return None


class Gitea:
    def __init__(self, user, token, base=GITEA, sleep=time.sleep, polls=180, pause=10):
        self.user, self.token, self.base, self.sleep = user, token, base, sleep
        self.polls, self.pause = polls, pause
        self.opener = urllib.request.build_opener(urllib.request.ProxyHandler({}), NoRedirect)

    def call(self, method, path, body=None, ok=(200, 201, 204), missing=False):
        """The answer's JSON; None for a 404 when missing is allowed. An error names the call and
        the status, never the answer's text (it may repeat the request)."""
        req = urllib.request.Request(self.base + "/api/v1" + path, method=method,
                                     data=None if body is None else json.dumps(body).encode(),
                                     headers={"Authorization": "token " + self.token, "Content-Type": "application/json"})
        try:
            with self.opener.open(req, timeout=30) as answer:
                code, text = answer.status, answer.read()
        except urllib.error.HTTPError as e:
            code, text = e.code, b""
        except OSError as e:
            raise Refused(f"{method} {path}: Gitea not reached ({type(e).__name__})") from None
        if code == 404 and missing:
            return None
        if code not in ok:
            raise Refused(f"{method} {path}: Gitea answered {code}")
        return json.loads(text) if text else {}

    def git(self, *args, cwd):
        auth = base64.b64encode(f"{self.user}:{self.token}".encode()).decode()
        env = {"PATH": os.environ.get("PATH", ""), "HOME": str(cwd), "GIT_CONFIG_NOSYSTEM": "1",
               "GIT_CONFIG_GLOBAL": "/dev/null", "GIT_TERMINAL_PROMPT": "0", "GIT_CONFIG_COUNT": "3",
               "GIT_CONFIG_KEY_0": f"http.{self.base}/.extraHeader", "GIT_CONFIG_VALUE_0": "Authorization: Basic " + auth,
               "GIT_CONFIG_KEY_1": "http.followRedirects", "GIT_CONFIG_VALUE_1": "false",
               "GIT_CONFIG_KEY_2": "credential.helper", "GIT_CONFIG_VALUE_2": "",
               "GIT_AUTHOR_NAME": self.user, "GIT_AUTHOR_EMAIL": self.user + "@bifrost.lan",
               "GIT_COMMITTER_NAME": self.user, "GIT_COMMITTER_EMAIL": self.user + "@bifrost.lan"}
        done = subprocess.run(["git", *args], cwd=cwd, env=env, capture_output=True, text=True)
        if done.returncode:
            raise Refused(f"git {args[0]} failed: {done.stderr.strip()[-400:].replace(auth, '***').replace(self.token, '***')}")
        return done.stdout.strip()

    def url(self, repo):
        return f"{self.base}/{ORG}/{repo}.git"

    def repo(self, name):
        return self.call("GET", f"/repos/{ORG}/{name}", missing=True)

    def branch(self, repo, name):
        got = self.call("GET", f"/repos/{ORG}/{repo}/branches/{urllib.parse.quote(name, safe='')}", missing=True)
        return got["commit"]["id"] if got else None

    def file(self, repo, path):
        got = self.call("GET", f"/repos/{ORG}/{repo}/contents/{path}?ref=main", missing=True)
        return base64.b64decode(got["content"]).decode() if got else None

    def wait(self, what, ready):
        for _ in range(self.polls):
            if ready():
                return
            self.sleep(self.pause)
        raise Refused(f"{what}: not within {self.polls * self.pause // 60} minutes; start bifrost-repo-factory again once it is through")


def ours(repo):
    """Whether this account made the repository: it administers it and the description says so."""
    return bool((repo.get("permissions") or {}).get("admin")) and repo.get("description", "").endswith(MARK)


def say(text):
    print(text, flush=True)


SEATS = "agent-config/charters/seats.yaml"
TAKES_BACK = {"add": "retire it", "change": "change it back", "retire": "change it with a tier, which brings it back"}


def domain_ids(text):
    """The domains the seats sit."""
    out = set()
    for one, several in re.findall(r"domain_id: ([a-z0-9-]+)|also_domain_ids: \[([^]]*)\]", text):
        out |= {one} | {d.strip() for d in several.split(",")}
    return out - {"", "null"}


def against(op, name, tier, domain, purpose, reason, registry, domains):
    """Everything that stands against a request, by the rules and the registry."""
    row = registry.get(name)
    out = []
    if len(reason) > 300 or not reason.isprintable():
        out.append("reason: one line of at most 300 characters (it goes into a commit others read)")
    if op == "add":
        if row and row.get("tier") == "retired":
            out.append(f"name {name}: an archived repository has it; take another name, or bring that one back with change and a tier")
        elif row:
            out.append(f"name {name}: taken, it is there ({row['purpose']}); take another name, or use that one")
        return out + wrong(name, tier, domain, purpose, domains)
    if row is None:
        return out + [f"name {name}: no such repository; they are {', '.join(registry)}"]
    if row.get("ci") != CI:
        return out + [f"{name} was not made this way; its row is changed by hand in infra {REGISTRY}"]
    if op == "change":
        if not (tier or domain or purpose):
            out.append("nothing to change: give purpose, domain or tier")
        new = tier or row["tier"], domain or row["domain"], purpose or row["purpose"]
        if not tier and row["tier"] == "retired":
            out.append("it is archived; give a tier too and it comes back")
        else:
            out += wrong(name, *new, domains)
    return out


def git_in(root, *args):
    done = subprocess.run(["git", *args], cwd=root, capture_output=True, text=True, env={**os.environ, "GIT_TERMINAL_PROMPT": "0"})
    if done.returncode:
        raise Refused(f"git {args[0]}: {done.stderr.strip()[-400:]}")
    return done.stdout.strip()


REQUEST = re.compile(r"ready/repo-(?:add|change|retire)-(.+)-[0-9a-f]{8}")


def fetch(root, *what):
    """git fetch, tried again: the checkout is shared, and two fetches at once fail on the ref's lock."""
    for left in (4, 3, 2, 1, 0):
        try:
            return git_in(root, "fetch", "-q", "origin", *what)
        except Refused:
            if not left:
                raise
            time.sleep(1)


def landing(root):
    """{repository: (branch, minutes since)} of the requests not on main yet. A branch whose Change-Id main has is
    on main, though landing clears the branch later (2026-12-10: twelve minutes later, the request behind it
    held up); one of over an hour ago was refused and holds up nobody."""
    out = {}
    for line in git_in(root, "ls-remote", "origin", "refs/heads/ready/repo-*").splitlines():
        sha, branch = line.split("\trefs/heads/")
        asked = REQUEST.fullmatch(branch)
        if not asked:
            continue
        try:
            fetch(root, sha)
        except Refused:  # cleared since it was listed
            continue
        minutes = (time.time() - int(git_in(root, "log", "-1", "--format=%ct", sha))) / 60
        change = re.search(r"^Change-Id: \S+$", git_in(root, "log", "-1", "--format=%B", sha), re.M)
        if minutes < 60 and not (change and git_in(root, "log", "-1", "--format=%h", "--fixed-strings", f"--grep={change[0]}", "origin/main")):
            out[asked[1]] = branch, round(minutes)
    return out


def state(root, name, row, waiting):
    """Where a repository is, and the address it is cloned from."""
    url = git_in(root, "remote", "get-url", "origin")
    url = f"{url.rpartition(INFRA)[0]}{name}.git" if INFRA in url else ""
    if name in waiting:
        return "a request for it is landing", url
    if row is None:
        return "not there", url
    if row.get("tier") == "retired":
        return "archived", url
    try:
        refs = git_in(root, "ls-remote", url) if url else ""
    except Refused:
        refs = ""
    if "refs/heads/main" not in refs or "refs/heads/ready/first-" in refs:
        return "being made", url
    return "ready", url


def request(root, op, name, tier="", domain="", purpose="", who="", reason="", check=False):
    """Say what stands against a request; with check off and nothing against it, push the registry's
    change to infra's ready/. Works in a worktree of root's origin/main, so the checkout it is run
    from is not touched."""
    fetch(root, "main")
    main = lambda path: git_in(root, "show", f"origin/main:{path}") + "\n"  # noqa: E731
    registry = rows(main(REGISTRY))
    waiting = landing(root)
    row = registry.get(name)
    where, url = state(root, name, row, waiting)
    out = {"name": name, "state": where, "clone": url, **({"row": row} if row else {})}
    if not op:
        return out
    if op == "add":
        tier = tier or "experiment"
    bad = against(op, name, tier, domain, purpose, reason, registry, domain_ids(main(SEATS)))
    queue = [f"{branch}, asked for {minutes} minutes ago" for branch, minutes in waiting.values()]
    if queue and not bad and not check:
        bad.append(f"another request is landing ({'; '.join(queue)}); one lands at a time, usually in about five "
                   "minutes: ask again then")
    out |= {"op": op, "ok": not bad, "against": bad}
    if queue and check:
        out["first"] = f"another request lands before this one could be asked for: {'; '.join(queue)}"
    if bad or check:
        return out
    with tempfile.TemporaryDirectory() as tmp:
        tree = Path(tmp) / "infra"
        git_in(root, "worktree", "add", "-q", "--detach", str(tree), "origin/main")
        try:
            old = (tree / REGISTRY).read_text(), (tree / FACTS).read_text()
            if op == "add":
                new = registry_with(old[0], name, tier, domain, purpose), facts_with(old[1], name, tier, purpose)
            else:
                want = {"tier": "retired"} if op == "retire" else {k: v for k, v in
                        (("tier", tier), ("domain", domain), ("purpose", purpose)) if v}
                now = {**row, **want}
                new = (registry_changed(old[0], name, **want, ready=now["tier"] != "retired"),
                       facts_changed(old[1], name, now["tier"], now["purpose"]))
            if new[0] == old[0]:
                return out | {"done": "main's registry says this already"}
            (tree / REGISTRY).write_text(new[0])
            (tree / FACTS).write_text(new[1])
            git_in(tree, "add", REGISTRY, FACTS)
            body = "\n".join(line for line in (f"Asked for: {reason}" if reason else "",
                             "Checked: the name, the row's fields and that no other request was landing.",
                             f"To take it back: {TAKES_BACK[op]}.") if line)
            git_in(tree, "commit", "-q", "-m", commit_message(f"repos: {op} {name}", who, body))
            branch = f"ready/repo-{op}-{name}-{git_in(tree, 'rev-parse', 'HEAD')[:8]}"
            git_in(tree, "push", "-q", "origin", f"HEAD:refs/heads/{branch}")
            return out | {"done": f"pushed {branch}", "commit": git_in(tree, "rev-parse", "HEAD"), "take_back": TAKES_BACK[op]}
        finally:
            git_in(root, "worktree", "remove", "--force", str(tree))


def create(g, name, purpose):
    made = g.repo(name)
    if made is None:
        g.call("POST", f"/orgs/{ORG}/repos", {"name": name, "private": True, "auto_init": False,
                                              "default_branch": "main", "description": f"{purpose} - {MARK}"})
        say(f"{name}: created, private")
    elif not ours(made):
        raise Refused(f"{name} is there and this pipeline did not make it")
    elif made.get("archived"):
        g.call("PATCH", f"/repos/{ORG}/{name}", {"archived": False})
        say(f"{name}: out of the archive")
    elif g.branch(name, "main") and len(g.call("GET", f"/repos/{ORG}/{name}/commits?sha=main&limit=2&stat=false")) > 1:
        say(f"{name}: made")
        return
    if g.branch(name, "main") is None:
        with tempfile.TemporaryDirectory() as tmp:
            for path, text in template(KIND, {"repo": name, "purpose": purpose}).items():
                (Path(tmp) / path).parent.mkdir(parents=True, exist_ok=True)
                (Path(tmp) / path).write_text(text)
            g.git("init", "-q", "-b", "main", cwd=tmp)
            g.git("add", ".", cwd=tmp)
            g.git("commit", "-q", "-m", commit_message(f"{name}: the first commit"), cwd=tmp)
            g.git("push", "-q", g.url(name), "HEAD:refs/heads/main", cwd=tmp)
        say(f"{name}: first commit on main")
    g.call("PUT", f"/repos/{ORG}/{name}/collaborators/{MERGER}", {"permission": "write"})
    rules = g.call("GET", f"/repos/{ORG}/{name}/branch_protections")
    if not any(r.get("rule_name") == "main" for r in rules):
        g.call("POST", f"/repos/{ORG}/{name}/branch_protections", main_rule())
    rule = [r for r in g.call("GET", f"/repos/{ORG}/{name}/branch_protections") if r.get("rule_name") == "main"]
    want = main_rule()
    if len(rule) != 1 or any((sorted(rule[0].get(k) or []) if isinstance(v, list) else rule[0].get(k)) !=
                             (sorted(v) if isinstance(v, list) else v) for k, v in want.items()):
        raise Refused(f"{name}: main's rule reads back otherwise than set")
    hooks = g.call("GET", f"/repos/{ORG}/{name}/hooks")
    if not any((h.get("config") or {}).get("url") == HOOK_URL and h.get("active") for h in hooks):
        g.call("POST", f"/repos/{ORG}/{name}/hooks", {"type": "gitea", "active": True, "events": ["push"], "config": {
            "url": HOOK_URL, "content_type": "json", "http_method": "post"}})
    say(f"{name}: main's rule and the CI webhook are set")
    prove(g, name)


def prove(g, name):
    """One commit of this account's own through ready/ to main: push, CI and landing work."""
    with tempfile.TemporaryDirectory() as tmp:
        tree = Path(tmp) / "repo"
        g.git("clone", "-q", "--branch", "main", g.url(name), str(tree), cwd=tmp)
        if g.git("rev-list", "--count", "HEAD", cwd=tree) != "1":
            say(f"{name}: a commit has landed on main already")
            return
        with open(tree / "README.md", "a") as out:
            out.write("\nThe first change that landed here was this line (the repository factory's own check).\n")
        g.git("add", "README.md", cwd=tree)
        g.git("commit", "-q", "-m", commit_message(f"{name}: the first landing"), cwd=tree)
        head = g.git("rev-parse", "--short=8", "HEAD", cwd=tree)
        g.git("push", "-q", "origin", f"HEAD:refs/heads/ready/first-{head}", cwd=tree)
        before = g.git("rev-parse", "HEAD~1", cwd=tree)
    say(f"{name}: pushed ready/first-{head}; waiting for it on main")
    g.wait(f"{name}: ready/first-{head} on main", lambda: g.branch(name, "main") not in (None, before))
    say(f"{name}: landed; ready to use")


def retire(g, name):
    made = g.repo(name)
    if made is None or made.get("archived"):
        return
    if not ours(made):
        raise Refused(f"{name}: its row is retired and this pipeline did not make it")
    g.call("PATCH", f"/repos/{ORG}/{name}", {"archived": True})
    if not g.repo(name).get("archived"):
        raise Refused(f"{name}: Gitea does not read it as archived")
    say(f"{name}: archived (read-only; nothing deleted)")


def reconcile(g, registry):
    """Every ci: repo row made or archived; one that fails does not stop the others. Returns the failures."""
    failed = []
    for row in rows(registry).values():
        if row.get("ci") != CI:
            continue
        try:
            if row.get("tier") == "retired":
                retire(g, row["name"])
            else:
                checked(row["name"], row.get("tier"), row.get("domain") or "", row.get("purpose") or "")
                create(g, row["name"], row["purpose"])
        except Refused as e:
            failed.append(f"{row['name']}: {e}")
    return failed


def main(argv=None):
    ap = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    sub = ap.add_subparsers(dest="do", required=True)
    ask = sub.add_parser("request", help="add, change or retire a repository's row, through infra's ready/")
    ask.add_argument("--op", choices=("add", "change", "retire"), help="left out: only where the repository is")
    for field in ("name", "tier", "domain", "purpose", "reason"):
        ask.add_argument("--" + field, required=field == "name", default="")
    ask.add_argument("--check", action="store_true", help="say what stands against it; push nothing")
    ask.add_argument("--who", default=os.environ.get("CLAUDE_SESSION_ID", ""), help="the caller's session, for the commit")
    run = sub.add_parser("reconcile", help="make and archive what the registry says (the pipeline)")
    run.add_argument("--credentials", type=Path, default=Path("/etc/gitea-repo-factory"))
    a = ap.parse_args(argv)
    try:
        if a.do == "request":
            out = request(ROOT, a.op, a.name, a.tier, a.domain, a.purpose, a.who, a.reason, a.check)
            say(json.dumps(out, ensure_ascii=False))
            return 0 if out.get("ok", True) else 1
        g = Gitea((a.credentials / "username").read_text().strip(), (a.credentials / "password").read_text().strip())
        failed = reconcile(g, (ROOT / REGISTRY).read_text())
        for line in failed:
            print(f"repo-factory: {line}", file=sys.stderr)
        return 1 if failed else 0
    except (Refused, OSError) as e:
        print(f"repo-factory: {e}", file=sys.stderr)
        return 1


if __name__ == "__main__":
    sys.exit(main())
