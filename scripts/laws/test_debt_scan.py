import pathlib
import sys

sys.path.insert(0, str(pathlib.Path(__file__).resolve().parent))
import debt_scan  # noqa: E402

LEDGER = """# Debt

## 待你签收

- **TD-1** — a sign-off line, not an entry.

### 第 1 波

### TD-10

- **状态**：开。
- **证据**：a.py:3
- **修法**：do x
- **防线**：test y

### TD-11

- **Evidence**: b.go:9
- **Fix**: do z

### TD-12

- **状态**：开。 The word 防线 in prose is not the field.
"""


# LAW-9 七, audit's cross-line measure plan 2026-12-01: an entry missing a part counts 1.
def test_counts_entries_missing_a_part():
    n, recs = debt_scan.scan(LEDGER)
    assert n == 3
    assert recs == [
        {"td": "TD-11", "missing": ["ratchet"]},
        {"td": "TD-12", "missing": ["evidence", "fix", "ratchet"]},
    ]


# Control for the case above: a complete entry in either language is not counted.
def test_complete_entries_in_both_languages_pass():
    text = "### TD-2\n\n- **Evidence**: x\n- **Fix**: y\n- **Ratchet**: z\n\n### TD-3\n\n- **证据**：x\n- **修法**：y\n- **防线**：z\n"
    assert debt_scan.scan(text) == (2, [])


# 2026-12-01 first run read 16 where a looser count read 5: labels that run on were missed.
def test_labels_that_run_on_count():
    text = "### TD-4\n\n- **证据（2026-11-13 复核）**：x\n- **修法方向**：y\n- **防线 / 验收**：z\n"
    assert debt_scan.scan(text) == (1, [])


# Audit rerun 2026-12-01: TD-92 and TD-94 carry their fix as 「Original Fix」; it is the fix part.
def test_original_fix_is_the_fix_part():
    text = "### TD-5\n\n- **Evidence**: x\n- **Original Fix**: y\n- **Ratchet**: z\n"
    assert debt_scan.scan(text) == (1, [])


# TECH_DEBT.md item 6 (2026-12-04): approvals' ledger could not count a line's
# debts because the entries name no domain id; TD-11 is the control (none).
def test_reads_the_domain_each_entry_names():
    text = LEDGER.replace("- **状态**：开。\n- **证据**", "- **状态**：开。\n- **领域**：`plan`\n- **证据**", 1)
    assert debt_scan.domains(text) == {"TD-10": "plan", "TD-11": None, "TD-12": None}


# TECH_DEBT.md item 1 (2026-12-04): a line's progress page counts debts by
# state, and entries write states in free words; TD-11 (no 状态 line) and the
# 「开。」 of TD-10 are the controls that do not count as a state.
def test_reads_the_state_an_entry_starts_with():
    text = LEDGER.replace("- **状态**：开。 The word", "- **状态**：在做（2026-12-01，ci）。 The word", 1)
    assert debt_scan.statuses(text) == {"TD-10": None, "TD-11": None, "TD-12": "在做"}
