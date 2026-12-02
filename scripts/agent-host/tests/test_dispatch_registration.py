"""dispatch-codex.py registration body (Station, 2026-12-02).

Origin: 2026-12-02 a dispatch for TD-601 under a made-up node S11:TD-601 got HTTP 404; debts have no plan node,
so runs were hung on the unrelated R6:6.8. Platform fa14d4c1 accepts a work id instead.
"""
import importlib.util
import pathlib

spec = importlib.util.spec_from_file_location('dispatch_codex', pathlib.Path(__file__).parents[1] / 'dispatch-codex.py')
dc = importlib.util.module_from_spec(spec)
spec.loader.exec_module(dc)


def test_work_id_registers_without_a_plan_node():
    r = dc.registration_for('k', 'TD-601', 'TD-601', 'sha256:x')
    assert r['work_id'] == 'TD-601' and 'root' not in r and 'plan_node_id' not in r
    assert dc.registration_for('k', 'LANE-C', 'LANE-C', 'a')['work_id'] == 'LANE-C'


def test_plan_node_registers_as_before():
    r = dc.registration_for('k', 'R6', 'R6:6.8', 'sha256:x')
    assert (r['root'], r['plan_node_id']) == ('R6', 'R6:6.8') and 'work_id' not in r
