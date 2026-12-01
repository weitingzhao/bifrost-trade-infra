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
