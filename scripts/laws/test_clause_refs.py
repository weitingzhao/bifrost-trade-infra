import importlib.util
import pathlib
import sys

sys.path.insert(0, str(pathlib.Path(__file__).resolve().parent))
spec = importlib.util.spec_from_file_location("clause_refs", pathlib.Path(__file__).with_name("clause_refs.py"))
c = importlib.util.module_from_spec(spec)
spec.loader.exec_module(c)


# 2026-12-01: the baseline for the LAW-1 amendment draft (broken clause references, audit's
# definition): a citation of a clause the register does not have.
def test_cited_reads_the_three_forms():
    assert c.cited("见 LAW-1.10 和 LAW-6 三") == [("LAW-1", 10, "LAW-1.10"), ("LAW-6", 3, "LAW-6 三")]
    assert c.cited("law: CORE-1 三、四 guards") == [("CORE-1", 3, "CORE-1 三"), ("CORE-1", 4, "CORE-1 四")]
    assert c.cited("LAW-1 十二") == [("LAW-1", 12, "LAW-1 十二")]


def test_a_missing_clause_and_a_missing_law_are_broken():
    reg = {"LAW-6": {1, 2, 3}}
    recs = c.check(reg, "law", "LAW-9", "照 LAW-6 三，LAW-6 九，LAW-77 一")
    assert [(r["ref"], r["why"]) for r in recs] == [("LAW-6 九", "no such clause"), ("LAW-77 一", "no such law in force")]


# Control for the test above: a law cited without a clause is not a clause reference.
def test_a_bare_law_code_is_not_checked():
    assert c.cited("LAW-6 applies") == []


def test_clause_numbers_follow_the_register_cut():
    assert c.clause_numbers("头。\n一、甲\n二、乙\n十、丙") == {1, 2, 10}
    assert c.clause_numbers("1. a\n2. b") == {1, 2}
    assert c.clause_numbers("一段话") == set()
