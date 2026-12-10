"""The repository factory against real git repositories and a Gitea of dictionaries.

Origin: 2026-12-10, m_01M9GD24SY9FMWG3C3CR3JYT1Z (a repository in one call).
"""
import json
import subprocess
import sys
from pathlib import Path

import pytest

sys.path.insert(0, str(Path(__file__).parent))
import repo_factory as rf  # noqa: E402

ROOT = Path(__file__).resolve().parents[2]
FACTS = (ROOT / rf.FACTS).read_text()
# main's registry without the repositories already made this way: the tests make their own.
REG = "".join(l for l in (ROOT / rf.REGISTRY).read_text().splitlines(keepends=True) if f", ci: {rf.CI}," not in l)
ARGS = ("bifrost-sample", "a sample of the factory")
ROW = ("bifrost-sample", "shared", "ui", "a sample of the factory")
LISTED = rf.registry_with(REG, *ROW)
RETIRED = rf.registry_retired(LISTED, "bifrost-sample")


class Fake(rf.Gitea):
    """call() answers from self.repos; git and file() use bare repositories under dir. A wait lands
    every ready/ branch, as bifrost-land would."""

    def __init__(self, dir):
        super().__init__("bifrost-repo-factory", "t" * 40, sleep=self.land, polls=3, pause=1)
        self.dir, self.repos, self.lands, self.writes = dir, {}, True, []

    def bare(self, name):
        subprocess.run(["git", "init", "-q", "--bare", "-b", "main", str(self.dir / name)], check=True)

    def url(self, repo):
        return "file://" + str(self.dir / repo)

    def out(self, repo, *args):
        done = subprocess.run(["git", "-C", str(self.dir / repo), *args], capture_output=True, text=True)
        return done.stdout if done.returncode == 0 else None

    def branch(self, repo, name):
        got = self.out(repo, "rev-parse", "-q", "--verify", "refs/heads/" + name)
        return got.strip() if got else None

    def file(self, repo, path):
        return self.out(repo, "show", "main:" + path)

    def land(self, _):
        if not self.lands:
            return
        for bare in list(self.repos):
            for ref in (self.out(bare, "for-each-ref", "--format=%(refname)", "refs/heads/ready/") or "").split():
                subprocess.run(["git", "-C", str(self.dir / bare), "update-ref", "refs/heads/main", ref], check=True)
                subprocess.run(["git", "-C", str(self.dir / bare), "update-ref", "-d", ref], check=True)

    def call(self, method, path, body=None, ok=(), missing=False):
        if method != "GET":
            self.writes.append((method, path))
        parts = path.split("/")
        if method == "POST" and path == "/orgs/bifrost/repos":
            self.bare(body["name"])
            self.repos[body["name"]] = {**body, "permissions": {"admin": True}, "rules": [], "hooks": []}
            return {}
        repo, what = self.repos.get(parts[3]), parts[4] if len(parts) > 4 else ""
        if repo is None:
            assert missing, path
            return None
        key = {"branch_protections": "rules", "hooks": "hooks"}.get(what)
        if what.startswith("commits"):
            return (self.out(parts[3], "rev-list", "main") or "").split()
        if key and method == "POST":
            repo[key].append(body)
        if key:
            return list(repo[key])
        if method == "PATCH":
            repo.update(body)
        return json.loads(json.dumps(repo))


@pytest.fixture
def gitea(tmp_path):
    return Fake(tmp_path)


def test_a_listed_repository_is_made_and_lands(gitea):
    assert rf.reconcile(gitea, LISTED) == []
    repo = gitea.repos["bifrost-sample"]
    assert repo["private"] is True and [r["rule_name"] for r in repo["rules"]] == ["main"]
    assert [h["config"]["url"] for h in repo["hooks"]] == [rf.HOOK_URL]
    assert gitea.out("bifrost-sample", "rev-list", "--count", "main").strip() == "2"
    assert "first change that landed" in gitea.file("bifrost-sample", "README.md")
    json.loads(gitea.file("bifrost-sample", "package-lock.json"))


def test_a_made_repository_is_left_alone(gitea):
    rf.reconcile(gitea, LISTED)
    head = gitea.branch("bifrost-sample", "main")
    gitea.writes.clear()
    assert rf.reconcile(gitea, LISTED) == []
    assert gitea.branch("bifrost-sample", "main") == head and gitea.writes == []


def test_one_that_did_not_land_is_finished_by_the_next_run(gitea):
    gitea.lands = False
    (failure,) = rf.reconcile(gitea, LISTED)
    assert "again once it is through" in failure
    gitea.lands = True
    assert rf.reconcile(gitea, LISTED) == []
    assert gitea.out("bifrost-sample", "rev-list", "--count", "main").strip() == "2"


def test_a_retired_row_archives(gitea):
    rf.reconcile(gitea, LISTED)
    assert rf.reconcile(gitea, RETIRED) == []
    assert gitea.repos["bifrost-sample"]["archived"] is True
    assert not any(m == "DELETE" for m, _ in gitea.writes)
    gitea.writes.clear()
    assert rf.reconcile(gitea, RETIRED) == [] and gitea.writes == []
    assert rf.reconcile(gitea, LISTED) == [] and gitea.repos["bifrost-sample"]["archived"] is False


def test_another_repository_is_left_alone(gitea):
    for repo in ({"permissions": {"admin": False}, "description": rf.MARK}, {"permissions": {"admin": True}, "description": "x"}):
        gitea.repos["bifrost-sample"] = repo
        assert len(rf.reconcile(gitea, LISTED)) == len(rf.reconcile(gitea, RETIRED)) == 1
    assert gitea.writes == []
    with pytest.raises(rf.Refused, match="not a repository"):
        rf.registry_retired(REG, "bifrost-platform")


def test_one_failure_does_not_stop_the_others(gitea):
    gitea.repos["bifrost-sample"] = {"permissions": {"admin": False}}
    both = rf.registry_with(LISTED, "bifrost-second", *ROW[1:])
    assert len(rf.reconcile(gitea, both)) == 1 and "bifrost-second" in gitea.repos


@pytest.fixture
def infra(tmp_path):
    """(a checkout of infra, git in it, its origin)."""
    bare, root = tmp_path / "bare", tmp_path / "infra"

    def git(*args, cwd=root):
        return subprocess.run(["git", "-c", "user.name=t", "-c", "user.email=t@x", *args], cwd=cwd, check=True,
                              capture_output=True, text=True).stdout
    root.mkdir()
    git("init", "-q", "--bare", "-b", "main", str(bare))
    git("init", "-q", "-b", "main")
    git("remote", "add", "origin", str(bare))
    for key, value in (("user.name", "t"), ("user.email", "t@x")):
        git("config", key, value)
    for path, text in ((rf.REGISTRY, REG), (rf.FACTS, FACTS), (rf.SEATS, (ROOT / rf.SEATS).read_text())):
        (root / path).parent.mkdir(parents=True, exist_ok=True)
        (root / path).write_text(text)
    git("add", ".")
    git("commit", "-q", "-m", "seed")
    git("push", "-q", "origin", "HEAD:refs/heads/main")
    return root, git, bare


def land(git, bare, branch):
    """A request's branch, by its name without the commit's, on main."""
    branch = git("for-each-ref", "--format=%(refname:short)", f"refs/heads/{branch}-*", cwd=bare).strip()
    git("update-ref", "refs/heads/main", f"refs/heads/{branch}", cwd=bare)
    git("update-ref", "-d", f"refs/heads/{branch}", cwd=bare)


# Origin: 2026-12-10, m_01M9GN499GQ6GD0DKVAQK6J6HX (agents make, change and retire repositories by a tool).
def test_a_row_is_added_changed_retired_and_brought_back(infra):
    root, git, bare = infra
    who = "thread:local_51a4cfcc-2dbc-4b85-b74e-0112d7351053"
    row = lambda ref: rf.rows(git("show", f"{ref}:{rf.REGISTRY}", cwd=bare))["bifrost-sample"]  # noqa: E731
    got = rf.request(root, "add", *ROW, who, "a tool for X")
    assert got["ok"] and got["done"].startswith("pushed ready/repo-add-bifrost-sample-"), got
    said = git("log", "-1", "--format=%B", got["commit"], cwd=bare)
    assert "Claude-Session: 51a4cfcc" in said and "Asked for: a tool for X" in said and "To take it back: retire it" in said
    assert row(got["commit"]) == {
        "name": "bifrost-sample", "tier": "shared", "domain": "ui", "public": False, "ready": True,
        "ci": "repo", "purpose": "a sample of the factory"}
    assert git("status", "--porcelain") == "" and len(git("worktree", "list").splitlines()) == 1
    waits = rf.request(root, "add", "bifrost-other", *ROW[1:])
    assert not waits["ok"] and "one lands at a time" in waits["against"][0] and "0 minutes ago" in waits["against"][0]
    checked = rf.request(root, "add", "bifrost-other", *ROW[1:], check=True)
    assert checked["ok"] and "ready/repo-add-bifrost-sample-" in checked["first"]
    assert "domain" in rf.request(root, "add", "bifrost-other", "shared", "lobby", ROW[3])["against"][0]
    assert rf.request(root, None, "bifrost-sample")["state"] == "a request for it is landing"
    land(git, bare, "ready/repo-add-bifrost-sample")
    assert "taken" in rf.request(root, "add", *ROW)["against"][0]
    assert rf.request(root, "change", "bifrost-sample", purpose="another line for it")["ok"]
    land(git, bare, "ready/repo-change-bifrost-sample")
    assert row("main")["purpose"] == "another line for it" and "| another line for it；私有 |" in git("show", f"main:{rf.FACTS}", cwd=bare)
    assert "already" in rf.request(root, "change", "bifrost-sample", purpose="another line for it")["done"]
    rf.request(root, "retire", "bifrost-sample")
    land(git, bare, "ready/repo-retire-bifrost-sample")
    assert (row("main")["tier"], row("main")["ready"]) == ("retired", False)
    assert rf.request(root, None, "bifrost-sample")["state"] == "archived"
    assert "archived repository has it" in rf.request(root, "add", *ROW)["against"][0]
    assert "give a tier" in rf.request(root, "change", "bifrost-sample", purpose="a third line")["against"][0]
    before = git("rev-parse", "main", cwd=bare)
    assert rf.request(root, "change", "bifrost-sample", tier="experiment", check=True)["ok"]
    assert git("for-each-ref", "refs/heads/ready/", cwd=bare) == "" and git("rev-parse", "main", cwd=bare) == before
    rf.request(root, "change", "bifrost-sample", tier="experiment")
    land(git, bare, "ready/repo-change-bifrost-sample")
    assert (row("main")["tier"], row("main")["ready"]) == ("experiment", True)
    assert rf.SECTION.search(git("show", f"main:{rf.FACTS}", cwd=bare)).groups() == rf.SECTION.search(
        rf.facts_with(FACTS, "bifrost-sample", "shared", "x")).groups()


# Origin: 2026-12-10, m_01M9GS1PSFRD1H933394T61BZA (a request on main was said to be landing while its branch was left).
def test_a_request_on_main_is_not_landing_though_its_branch_is_there(infra):
    root, git, bare = infra
    got = rf.request(root, "add", *ROW)
    other = git("commit-tree", f"{got['commit']}^{{tree}}", "-p", "main", "-m", git("log", "-1", "--format=%B", got["commit"], cwd=bare), cwd=bare).strip()
    git("update-ref", "refs/heads/main", other, cwd=bare)
    assert "bifrost-sample" in git("for-each-ref", "refs/heads/ready/", cwd=bare)
    assert rf.request(root, None, "bifrost-sample")["state"] != "a request for it is landing"
    assert rf.request(root, "retire", "bifrost-sample", check=True).get("first") is None


def test_a_fetch_that_met_a_lock_is_tried_again(infra, monkeypatch):
    real, met = rf.git_in, []

    def git_in(root, *args):
        if args[0] == "fetch" and len(met) < 2:
            met.append(args)
            raise rf.Refused("git fetch: cannot lock ref 'refs/remotes/origin/main'")
        return real(root, *args)
    monkeypatch.setattr(rf, "git_in", git_in)
    monkeypatch.setattr(rf.time, "sleep", lambda _: None)
    assert rf.request(infra[0], "add", *ROW, check=True)["ok"] and len(met) == 2


def test_a_request_that_never_landed_holds_up_nobody(infra):
    root, git, bare = infra
    old = rf.subprocess.run(["git", "commit-tree", "main^{tree}", "-m", "old"], cwd=root, capture_output=True, text=True, check=True,
                            env={**rf.os.environ, "GIT_COMMITTER_DATE": "2026-12-01T00:00:00Z"}).stdout.strip()
    for ref in ("repo-add-bifrost-old-12345678", "repo-factory-3"):
        git("push", "-q", "origin", f"{old}:refs/heads/ready/{ref}")
    assert rf.request(root, "add", *ROW, check=True)["ok"]


def test_a_request_says_all_that_is_wrong_and_what_would_be_right(infra):
    got = rf.request(infra[0], "add", "My Charts", "big", "charts", "short", check=True)
    said = " / ".join(got["against"])
    assert not got["ok"] and len(got["against"]) == 4, said
    for right in ("bifrost-price-charts", "experiment", "foundation", "10 to 200"):
        assert right in said
    assert "by hand" in rf.request(infra[0], "retire", "bifrost-platform")["against"][0]
    assert "no such repository" in rf.request(infra[0], "retire", "bifrost-nothing")["against"][0]
    assert infra[1]("for-each-ref", "refs/heads/ready/", cwd=infra[2]) == ""


@pytest.mark.parametrize("bad", [
    {"name": "platform"}, {"name": "bifrost-a/../b"}, {"tier": "foundation"},
    {"domain": "UI"}, {"purpose": "short"}, {"purpose": 'a "quoted" purpose'}, {"purpose": "two\nlines here"}])
def test_a_bad_request_is_refused(bad):
    good = {"name": "bifrost-sample", "tier": "shared", "domain": "ui", "purpose": "a sample of it"}
    rf.checked(**good)
    with pytest.raises(rf.Refused):
        rf.checked(**{**good, **bad})


def test_the_fact_table_follows(gitea):
    with_row = rf.facts_with(FACTS, "bifrost-sample", "shared", "a sample")
    n, gone = rf.SECTION.search(FACTS).group(2, 4)
    assert rf.SECTION.search(with_row).group(2, 4) == (str(int(n) + 1), gone)
    assert rf.SECTION.search(rf.facts_retired(with_row, "bifrost-sample")).group(2, 4) == (n, str(int(gone) + 1))


def test_main_rule_is_the_policys_plus_the_lander():
    """protection_policy.py's baseline, with the account that lands ready/."""
    sys.path.insert(0, str(ROOT / "scripts/gitea"))
    import protection_policy
    (base,) = protection_policy.baseline("bifrost-sample", rf.OWNER)
    mine = rf.main_rule()
    for key in ("push_whitelist_usernames", "merge_whitelist_usernames"):
        assert mine.pop(key) == base.pop(key) + [rf.MERGER]
    assert mine == base


def test_the_template_passes_its_own_steps(tmp_path):
    for path, text in rf.template("node", {"repo": "bifrost-sample", "purpose": "x"}).items():
        (tmp_path / path).parent.mkdir(parents=True, exist_ok=True)
        (tmp_path / path).write_text(text)
    pkg = json.loads((tmp_path / "package.json").read_text())
    assert set(pkg["scripts"]) == {"typecheck", "test", "build"}
    assert ".gitignore" in rf.template("node", {"repo": "r", "purpose": "x"})
