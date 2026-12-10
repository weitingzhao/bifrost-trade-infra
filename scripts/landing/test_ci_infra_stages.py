"""Offline stage integration. Real Git snapshots; injected executables only at OS edges."""
import importlib.util
import runpy
import subprocess
import sys
from pathlib import Path
from types import SimpleNamespace

import pytest
import yaml

HERE = Path(__file__).parent
ROOT = HERE.parents[1]
S = runpy.run_path(str(HERE / 'test_doc_policy.py'))
put, commit, git = S['put'], S['commit_fixture'], S['command']
spec = importlib.util.spec_from_file_location('ci_coverage', HERE / 'coverage_infra.py')
C = importlib.util.module_from_spec(spec)
spec.loader.exec_module(C)


@pytest.fixture
def ci_workspace(tmp_path):
    cand, base = tmp_path / 'cand', tmp_path / 'base'
    infra, platform = cand / 'bifrost-trade-infra', cand / 'bifrost-platform'
    for p in (infra, platform, base):
        p.mkdir(parents=True)
    for p in (infra, platform):
        git(p, 'init', '-q')
    put(platform, 'README', 'pinned platform\n')
    psha = commit(platform)
    for name in ('doc_policy.py', 'doc_consumers.py', 'coverage_infra.py', 'ci-infra.sh'):
        put(infra, 'scripts/landing/' + name, (HERE / name).read_bytes())
    for name in ('scan.sh', 'baselines.env'):
        put(infra, 'agent-config/scripts/code-health/' + name,
            (ROOT / 'agent-config/scripts/code-health' / name).read_bytes())
    put(infra, S['DOC'], 'Old\n')
    pre_registry = commit(infra)
    found = S['D']['discover'](infra, pre_registry)
    rows = [dict(file=name, **{'class': 'constraint'}, hits=S['D']['fingerprint'](hits),
                 why='Fixture', effect='test', checked_by='fixture review #1') for name, hits in found.items()]
    put(infra, C.P['REGISTRY'], yaml.safe_dump(rows))
    m0 = commit(infra)
    git(infra, 'worktree', 'add', '--detach', str(base / 'bifrost-trade-infra'), m0)
    put(infra, S['DOC'], 'New\n')
    rev = commit(infra)
    return SimpleNamespace(cand=cand, base=base, revision=rev, base_sha=m0, platform_revision=psha,
                           purpose='landing', generation='1', results_dir=None), infra, platform


def test_workspace_identity_and_dirty(ci_workspace):
    args, infra, platform = ci_workspace
    assert C.check_workspace(args) == (infra, platform)
    (infra / S['DOC']).write_text('not committed\n')
    with pytest.raises(C.Error, match='checkout_dirty'):
        C.check_workspace(args)


def test_baseline_entry_export(ci_workspace):
    args, infra, _platform = ci_workspace
    # A floor candidate may change the checker, but only the baseline copy
    # executes. CI success does not grant permission to land that change.
    put(infra, 'scripts/landing/doc_policy.py', 'raise SystemExit("POISON_EXECUTED")\n')
    rev = commit(infra)
    args.base_sha = args.revision
    args.revision = rev
    git(args.base / 'bifrost-trade-infra', 'checkout', '--detach', args.base_sha)
    result = subprocess.run(['bash', str(HERE / 'ci-infra.sh'), '--stage', 'doc-policy', '--cand', str(args.cand),
                             '--base', str(args.base), '--base-sha', args.base_sha, '--revision', rev,
                             '--platform-revision', args.platform_revision], capture_output=True, check=False, text=True)
    assert result.returncode == 0, result.stderr
    assert 'POISON_EXECUTED' not in result.stderr


def test_all_stops_at_doc_policy(ci_workspace, monkeypatch):
    args, infra, _platform = ci_workspace
    put(infra, 'scripts/tool.py', b'binary\0')
    args.revision = commit(infra)
    args.base_sha = git(infra, 'rev-parse', 'HEAD^')
    git(args.base / 'bifrost-trade-infra', 'checkout', '--detach', args.base_sha)
    seen = []
    real_stage = C.stage
    def record_stage(a, name, i, p):
        seen.append(name)
        if name != 'tools':
            real_stage(a, name, i, p)
    monkeypatch.setattr(C, 'stage', record_stage)
    monkeypatch.setattr(sys, 'argv', ['ci', '--stage', 'all', '--cand', str(args.cand), '--base', str(args.base),
                                    '--revision', args.revision, '--base-sha', args.base_sha,
                                    '--platform-revision', args.platform_revision])
    assert C.main() == 1
    assert seen == ['tools', 'consumers', 'doc-policy']


def test_scope_stage_is_retired(ci_workspace, capsys):
    args, infra, platform = ci_workspace
    assert 'scope' not in C.STAGES and 'scope' in C.RETIRED
    C.stage(args, 'scope', infra, platform)
    assert 'scope: retired' in capsys.readouterr().out


def test_each_policy_stage_rejects_missing_baseline_input(ci_workspace):
    args, infra, platform = ci_workspace
    C.stage(args, 'doc-policy', infra, platform)
    C.stage(args, 'consumers', infra, platform)
    git(infra, 'rm', C.P['REGISTRY'])
    args.base_sha = commit(infra)
    put(infra, S['DOC'], 'Third\n')
    args.revision = commit(infra)
    # Until 2026-11-16 a registry absent at M0 failed this stage; the registry check is
    # retired and the stage no longer reads it. The base is still checked.
    C.stage(args, 'consumers', infra, platform)
    command = ['bash', str(HERE / 'ci-infra.sh'), '--stage', 'consumers', '--cand', str(args.cand),
               '--base', str(args.base), '--revision', args.revision, '--base-sha', 'bad',
               '--platform-revision', args.platform_revision]
    assert subprocess.run(command, capture_output=True, check=False).returncode != 0


def test_tools_exact_version_and_missing(tmp_path, monkeypatch):
    answers = ['Python 3.12.16\n', 'git version 2.39.5\n', '5.2.15(1)-release',
               '{"clientVersion":{"gitVersion":"v1.31.4"}}', 'go version go1.25.3 linux/amd64\n']
    expected = tmp_path / 'expected'
    expected.write_bytes((ROOT / 'docker/ci-infra/TOOLS.expected').read_bytes())
    def setup():
        it = iter(answers)
        monkeypatch.setattr(C, 'run', lambda *a, **k: next(it))
    setup()
    C.tools_check(expected)
    expected.write_text('wrong\n')
    setup()
    with pytest.raises(C.Error, match='tools_version_mismatch'):
        C.tools_check(expected)
    expected.unlink()
    setup()
    with pytest.raises(OSError):
        C.tools_check(expected)


def test_quick_generator_only_and_failures(ci_workspace, monkeypatch, tmp_path):
    args, infra, platform = ci_workspace
    with pytest.raises(C.Error, match='platform_infracheck_missing'):
        C.quick(args, infra, platform)
    (platform / 'api/cmd/infracheck').mkdir(parents=True)
    marker = tmp_path / 'generated-was-run'
    calls = []
    real_run = C.run
    def generator(argv, **kwargs):
        if argv[0] == 'go':
            calls.append(argv)
            assert kwargs['env']['GOPROXY'] == 'off'
            return 'exit 0' if '--print-setup' in argv else f'printf ok > "{marker}"'
        return real_run(argv, **kwargs)
    monkeypatch.setattr(C, 'run', generator)
    C.quick(args, infra, platform)
    assert marker.read_text() == 'ok'
    assert calls[0][-3:] == ['--print-setup', '--wheelhouse', '/opt/wheels']
    assert calls[1][-1] == '--print-check'
    monkeypatch.setattr(C, 'run', lambda *a, **kw: '')
    with pytest.raises(C.Error, match='quick_setup_empty'):
        C.quick(args, infra, platform)


# Test source: 3-4-verify-release-ci/I64 (2026-12-07): infra check's failures in the evidence
# ledger said "check" and no more, and the Pods that knew are kept one day.
def test_quick_failure_names_its_tests(ci_workspace, monkeypatch, tmp_path, capsys):
    args, infra, platform = ci_workspace
    put(platform, 'api/cmd/infracheck/main.go', 'package main\n')
    args.platform_revision = commit(platform)
    summary = tmp_path / 'out'
    summary.write_text('== scripts/a/test_a.py\nFAILED scripts/a/test_a.py::test_x[a,b/c] - AssertionError: no\n'
                       'ERROR scripts/b/test_b.py - ImportError\nFAILED scripts/a/test_a.py::test_x[d] - again\nFAILED to open\n')
    real_run = C.run
    codes = {'exit': 1}
    def generator(argv, **kwargs):
        if argv[0] == 'go':
            return 'exit 0' if '--print-setup' in argv else f'cat "{summary}"; exit {codes["exit"]}'
        return real_run(argv, **kwargs)
    monkeypatch.setattr(C, 'run', generator)
    results = tmp_path / 'results'
    argv = ['x', '--stage', 'quick', '--cand', str(args.cand), '--base', str(args.base), '--revision', args.revision,
            '--base-sha', args.base_sha, '--platform-revision', args.platform_revision, '--results-dir', str(results)]
    monkeypatch.setattr(sys, 'argv', argv)
    assert C.main() == 1
    assert 'ImportError' in capsys.readouterr().out
    assert (results / 'failed-tests').read_text() == 'scripts/a/test_a.py::test_x,scripts/b/test_b.py'
    (results / 'failed-tests').unlink()
    codes['exit'] = 0
    assert C.main() == 0
    assert not (results / 'failed-tests').exists()
    codes['exit'] = 1
    summary.write_text('it died\n')
    assert C.main() == 1
    assert not (results / 'failed-tests').exists()


def test_failed_tests_value_keeps_whole_names():
    names = [f'scripts/t/test_{i}.py::test_{"n" * 60}' for i in range(40)]
    value = C.failed_tests_value(names)
    assert len(value.encode()) <= C.FAILED_TESTS_BYTES and value.split(',') == names[:len(value.split(','))]


def test_statics_success_missing_and_failure(tmp_path):
    infra, platform = tmp_path / 'infra', tmp_path / 'platform'
    scripts = infra / 'scripts'
    scripts.mkdir(parents=True)
    platform.mkdir()
    names = ('check_admission_guards.py', 'check_agent_access.py', 'check_platform_maintenance.py',
             'check_alert_routing.py', 'check-release-chain.py', 'check_owner_exec.py',
             'check_repo_registry.py')
    for n in names:
        (scripts / n).write_text('import sys\nassert "--live" not in sys.argv\n')
    # The ops-context comparison reads the platform checkout this run resolved.
    (scripts / 'check_ops_context_parity.py').write_text(
        'import os, sys\n'
        f'assert sys.argv[1:] == ["--self-test"] or os.environ["PLATFORM_ROOT"] == {str(platform)!r}\n')
    hp = infra / 'agent-config/scripts/check_hardcoded_paths.py'
    hp.parent.mkdir(parents=True)
    hp.write_text('import sys\nassert sys.argv[1:] == ["--ref", "HEAD", "--new-only"]\n')
    secrets = scripts / 'check-no-k8s-secrets.sh'
    secrets.write_text('exit 0\n')
    C.statics(infra, platform)
    secrets.write_text('exit 1\n')  # a committed Secret manifest stops the stage
    with pytest.raises(C.Error, match='command_failed bash'):
        C.statics(infra, platform)
    secrets.write_text('exit 0\n')
    for name in (names[0], 'check_ops_context_parity.py'):
        good = (scripts / name).read_text()
        (scripts / name).write_text('raise SystemExit(7)\n')
        with pytest.raises(C.Error, match='command_failed'):
            C.statics(infra, platform)
        (scripts / name).write_text(good)
    (scripts / names[0]).unlink()
    with pytest.raises(C.Error, match='command_failed'):
        C.statics(infra, platform)


def test_kustomize_only_local_render(tmp_path, monkeypatch):
    with pytest.raises(C.Error, match='overlays_missing'):
        C.kustomize(tmp_path)
    overlay = tmp_path / 'k8s/overlays/test'
    overlay.mkdir(parents=True)
    calls = []
    monkeypatch.setattr(C, 'run', lambda cmd, **kw: calls.append(cmd))
    C.kustomize(tmp_path)
    assert calls == [['kubectl', 'kustomize', overlay]]
    monkeypatch.setattr(C, 'run', lambda *a, **kw: (_ for _ in ()).throw(C.Error('render_failed')))
    with pytest.raises(C.Error, match='render_failed'):
        C.kustomize(tmp_path)


def test_release_runs_every_test_file_of_the_two_trees_side_by_side(tmp_path, monkeypatch, capsys):
    for tree in C.RELEASE_TREES:
        (tmp_path / tree).mkdir(parents=True)
    with pytest.raises(C.Error, match='release_tests_missing'):
        C.release(tmp_path)
    (tmp_path / 'scripts/release/test_big.py').write_text('def test_a():\n    assert True\n' + '# pad\n' * 50)
    (tmp_path / 'scripts/release/test_small.py').write_text('def test_b():\n    assert True\n')
    (tmp_path / 'scripts/release/helper.py').write_text('raise SystemExit(9)\n')
    (tmp_path / 'scripts/gitea/test_other.py').write_text('def test_c():\n    assert True\n')
    assert C.release_files(tmp_path) == ['scripts/release/test_big.py', 'scripts/gitea/test_other.py',
                                         'scripts/release/test_small.py']
    monkeypatch.setenv('CI_INFRA_RELEASE_WORKERS', '3')
    C.release(tmp_path)
    out = capsys.readouterr().out
    assert out.count('1 passed') == 3 and 'files=3 workers=3' in out
    (tmp_path / 'scripts/gitea/test_other.py').write_text('def test_c():\n    assert 1 == 2, "the reason"\n')
    with pytest.raises(C.Error, match='release_tests_failed scripts/gitea/test_other.py$'):
        C.release(tmp_path)
    out = capsys.readouterr().out
    assert 'the reason' in out and out.count('1 passed') == 2


def test_parity_static_pass_reject_and_no_host(tmp_path):
    # Real entry point, no .git, refs, hooks or installed Codex in this fixture.
    (tmp_path / '.claude/skills').mkdir(parents=True)
    (tmp_path / 'bifrost-platform/config').mkdir(parents=True)
    (tmp_path / 'CLAUDE.md').write_text('D10 BLOCKED\n')
    (tmp_path / 'AGENT_FACTS.md').write_text('D10 BLOCKED\n')
    (tmp_path / 'bifrost-platform/config/d10.yaml').write_text('decisions:\n  - id: D10\n    status: BLOCKED\n')
    script = ROOT / 'agent-config/scripts/check-governance-consistency.sh'
    cmd = ['bash', str(script), '--static-tree', str(tmp_path)]
    assert subprocess.run(cmd, capture_output=True, check=False).returncode == 0
    # The old name stays a thin wrapper while the base coverage_infra.py and the
    # Makefile still call it; base copies check that it names --static-tree.
    old = ROOT / 'agent-config/scripts/check-agent-config-parity.sh'
    assert '--static-tree' in old.read_text()
    assert subprocess.run(['bash', str(old), '--static-tree', str(tmp_path)], capture_output=True, check=False).returncode == 0
    # A retired repository named as live, in either spelling, is drift.
    for line in ('Trade repos: `bifrost-trade-{core,socket,api}`\n', 'start bifrost-trade-socket\n', 'run the Celery worker\n'):
        (tmp_path / 'CLAUDE.md').write_text('D10 BLOCKED\n' + line)
        assert subprocess.run(cmd, capture_output=True, check=False).returncode == 1, line
    (tmp_path / 'CLAUDE.md').write_text('D10 BLOCKED\nbifrost-trade-socket 已归档\n')
    assert subprocess.run(cmd, capture_output=True, check=False).returncode == 0


def test_no_base_push_explicit_skip(ci_workspace, capsys):
    args, infra, platform = ci_workspace
    args.base_sha, args.purpose = '', 'push'
    C.stage(args, 'doc-policy', infra, platform)
    assert 'skipped(no_base)' in capsys.readouterr().out
    args.purpose = 'landing'
    with pytest.raises(C.Error, match='base_missing'):
        C.check_workspace(args)


def test_a_landing_runs_only_the_release_files_its_change_reaches():
    # 2026-11-19: the whole suite took 200-550 s a landing and was dropped from it.
    # 2026-12-07 (I65): with none of it on a landing, a709912a landed with
    # test_platform_digest red. A ready/ ref now sets CI_INFRA_RELEASE_RELATED;
    # positive control: main leaves it unset and runs everything.
    task = yaml.safe_load((ROOT / "k8s/cicd/tekton/task-ci-infra-check.yaml").read_text())
    (step,) = [s for s in task["spec"]["steps"] if s["name"] == "release"]
    script = step["script"].replace("$(workspaces.source.path)", "/nonexistent")
    script = script.replace('bash "$entry"', 'echo "related=${CI_INFRA_RELEASE_RELATED:-}"')
    for ref, related in (("refs/heads/ready/x", "1"), ("refs/heads/main", ""), ("", "")):
        done = subprocess.run(["bash", "-c", script], env={"PURPOSE": "push", "REF": ref, "BASE": "", "PATH": "/usr/bin:/bin", "REVISION": "r",
                                                           "PLATFORM_REVISION": "p", "GENERATION": "g"},
                              capture_output=True, text=True)
        assert done.returncode == 0, (ref, done.stderr)
        assert done.stdout.startswith(f"related={related} --stage release"), (ref, done.stdout)


def test_related_release_files_follow_the_changed_names(tmp_path, monkeypatch, capsys):
    for tree in C.RELEASE_TREES:
        (tmp_path / tree).mkdir(parents=True)
    (tmp_path / "k8s").mkdir()
    (tmp_path / "scripts/release/test_pins.py").write_text('TASK = "task-kaniko-platform-api-stg.yaml"\ndef test_a():\n    assert True\n')
    (tmp_path / "scripts/release/test_other.py").write_text("def test_b():\n    assert True\n")
    (tmp_path / "scripts/gitea/test_g.py").write_text("def test_c():\n    assert True\n")
    (tmp_path / "k8s/task-kaniko-platform-api-stg.yaml").write_text("a: 1\n")
    git(tmp_path, "init", "-q")
    git(tmp_path, "add", "-A")
    first = commit(tmp_path)
    (tmp_path / "k8s/task-kaniko-platform-api-stg.yaml").write_text("a: 2\n")
    (tmp_path / "scripts/gitea/test_g.py").write_text("def test_c():\n    assert 1\n")
    git(tmp_path, "add", "-A")
    second = commit(tmp_path)
    changed = C.changed_files(tmp_path, second, "")
    assert sorted(changed) == ["k8s/task-kaniko-platform-api-stg.yaml", "scripts/gitea/test_g.py"]
    assert C.changed_files(tmp_path, second, first) == changed
    assert sorted(C.related_release_files(tmp_path, changed)) == ["scripts/gitea/test_g.py", "scripts/release/test_pins.py"]
    assert C.related_release_files(tmp_path, ["README.md"]) == []
    # A revision whose parent is not in the clone: None, and the caller runs everything.
    assert C.changed_files(tmp_path, first, "") is None
    args = SimpleNamespace(revision=second, base_sha="")
    monkeypatch.setenv("CI_INFRA_RELEASE_RELATED", "1")
    C.stage(args, "release", tmp_path, None)
    out = capsys.readouterr().out
    assert "release: 2 files the change reaches" in out and "files=2" in out
    monkeypatch.delenv("CI_INFRA_RELEASE_RELATED")
    C.stage(args, "release", tmp_path, None)
    assert "files=3" in capsys.readouterr().out
