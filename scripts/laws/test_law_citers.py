import pathlib
import sys

sys.path.insert(0, str(pathlib.Path(__file__).resolve().parent))
import law_citers  # noqa: E402

TABLE = sorted({"api/internal/approvals": "approvals", "api/internal/agentrt/lawstore": "plan",
                "api/internal/agentrt/lawstore/ownersaid.go": "plan"}.items(), key=lambda kv: -len(kv[0]))


# LAW-20 三, 2026-12-01: a file's domain is the longest matching path of the ownership table.
def test_domain_is_the_longest_prefix():
    assert law_citers.domain_of("api/internal/approvals/service.go", TABLE, "foundation") == "approvals"
    assert law_citers.domain_of("api/internal/agentrt/lawstore/lawtext.go", TABLE, "foundation") == "plan"


# Control for the case above: a path no row claims goes to the table's default.
def test_unclaimed_path_goes_to_the_default():
    assert law_citers.domain_of("mcp/platform/src/index.ts", TABLE, "foundation") == "foundation"
    assert law_citers.domain_of("api/internal/approvalsx/a.go", TABLE, "foundation") == "foundation"


def test_targets_read_laws_and_clauses():
    assert law_citers.wanted(["LAW-6.5", "LAW-6.3", "LAW-20"]) == {"LAW-6": {3, 5}, "LAW-20": None}


def _repo(root, name, files):
    import subprocess
    d = root / name
    for path, text in files.items():
        f = d / path
        f.parent.mkdir(parents=True, exist_ok=True)
        f.write_text(text)
    for cmd in (["init", "-q"], ["add", "."], ["-c", "user.name=t", "-c", "user.email=t@t", "commit", "-qm", "x"]):
        subprocess.run(["git", "-C", str(d), *cmd], check=True)


# LAW-20 三, 2026-12-01: the checkup posts one index of every law's citers; a clause citation is keyed
# by its clause, a law named without one by the law; LAW-1 is not LAW-10's citer.
def test_index_keys_clauses_and_bare_laws(tmp_path):
    import json
    import residual_scan as rs
    _repo(tmp_path, "bifrost-platform", {
        "config/domain-ownership.json": json.dumps({"paths": {"api/law": {"domains": ["plan"]}}, "default": {"domains": ["foundation"]}}),
        "api/law/a.go": "// see LAW-1 二\n// and LAW-10.1\n",
        "mcp/b.ts": "// LAW-1 as a whole\n",
    })
    _repo(tmp_path, "bifrost-trade-infra", {
        "k8s/cicd/repositories.yaml": "repositories:\n  - {name: bifrost-ui, tier: shared, domain: ui, public: true}\n",
    })
    _repo(tmp_path, "bifrost-ui", {"src/x.ts": "// LAW-1.3 here\n"})
    rs.ROOT, rs.REF = tmp_path, "HEAD"
    rs.NAMED[:] = ["bifrost-platform", "bifrost-trade-infra", "bifrost-ui"]
    try:
        ix = law_citers.index(["LAW-1"])
    finally:
        rs.NAMED[:] = []
    assert ix["LAW-1.2"] == [{"domain": "plan", "repo": "bifrost-platform", "file": "api/law/a.go", "line": 1}]
    assert ix["LAW-1"] == [{"domain": "foundation", "repo": "bifrost-platform", "file": "mcp/b.ts", "line": 1}]
    # A repository without its own table takes the registry's domain.
    assert ix["LAW-1.3"] == [{"domain": "ui", "repo": "bifrost-ui", "file": "src/x.ts", "line": 1}]
    assert not any(k.startswith("LAW-10") for k in ix)


# The checkup runs before the platform serves the route: a 404 is skipped and said, never fatal.
def test_post_citers_without_token_or_route(monkeypatch):
    import io
    import urllib.error
    import law_scan_records as lsr
    monkeypatch.delenv("PLATFORM_PROD_REPORTER_TOKEN", raising=False)
    assert "no reporter token" in lsr.post_citers({})
    monkeypatch.setenv("PLATFORM_PROD_REPORTER_TOKEN", "t")

    def missing(*a, **k):
        raise urllib.error.HTTPError("u", 404, "not found", {}, io.BytesIO(b""))
    monkeypatch.setattr(lsr.urllib.request, "urlopen", missing)
    assert "not served yet" in lsr.post_citers({})
