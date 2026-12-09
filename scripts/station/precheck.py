#!/usr/bin/env python3
"""Before pushing to ready/: run the checks bifrost-land runs, and say what it would refuse (Station, 2026-11-22).

Usage: precheck.py <checkout> [<commit>]   (commit defaults to HEAD; compared with that checkout's origin/main,
fetched first). Exits 1 when the landing would refuse, 0 otherwise, and prints the push command to use.

The Change-Id and guard-path checks are not copies: they are the land script's own functions, read out of
k8s/cicd/tekton/pipeline-land.yaml of the infra this file sits in and executed here (the way test_land.py
loads them). The guard paths come from agent-config/release-policy/paths.json, the file the signed policy
is made from. For bifrost-platform it also runs the code-health ratchet (code_health below).
What this cannot run (the commit's CI in the cluster) it says so; see scripts/landing/admission.yaml.
"""
import json
import pathlib
import re
import subprocess
import sys
import tempfile

import yaml

INFRA = pathlib.Path(__file__).resolve().parents[2]


def land_step():
    spec = yaml.safe_load((INFRA / 'k8s/cicd/tekton/pipeline-land.yaml').read_text())['spec']
    (task,) = [t for t in spec['tasks'] if t['name'] == 'land']
    return task['taskSpec']['steps'][0]


def land_functions():
    scope = {'__name__': 'station_precheck'}
    exec(land_step()['script'], scope)  # noqa: S102 - infra's own pipeline file
    return scope


def landing_repos():
    (value,) = [e['value'] for e in land_step()['env'] if e['name'] == 'LANDING_REPOS']
    return sorted(json.loads(value))


def policy():
    return {'paths': json.loads((INFRA / 'agent-config/release-policy/paths.json').read_text())['paths']}


def git(checkout, *args, check=True):
    r = subprocess.run(['git', '-C', str(checkout), *args], capture_output=True, text=True)
    if check and r.returncode:
        raise SystemExit(f'git {" ".join(args)}: {r.stderr.strip()}')
    return r


def repo_name(checkout):
    url = git(checkout, 'remote', 'get-url', 'origin').stdout.strip()
    return re.sub(r'\.git$', '', url.rstrip('/').rsplit('/', 1)[-1])


CODE_HEALTH = 'agent-config/scripts/code-health'


def code_health(checkout, repo, sha, names):
    """What CI's code-health step says of the commit: [] when it passes, else one refuse (or a warn when it could not run).

    The scan and its baselines come from the infra commit that the commit's own bifrost.units.yaml pins, as in CI.
    Infra's main has lower baselines than the pin (2026-12-09: 130 against 131), so using them refuses what CI accepts.
    The hits it lists are those in names, the files the push changes. It scans a throwaway
    clone of the commit: the checkout's uncommitted files are not what lands.
    """
    def cannot(why):
        return [('warn', 'code-health', f'没查成（{why}），合入时 CI 照样会查')]

    units = git(checkout, 'show', f'{sha}:bifrost.units.yaml', check=False)
    try:
        pin = yaml.safe_load(units.stdout)['pins']['bifrost-trade-infra']['commit'] if not units.returncode else ''
    except (yaml.YAMLError, KeyError, TypeError):
        pin = ''
    if not pin:
        return cannot('bifrost.units.yaml 里读不到钉住的 infra 提交')
    with tempfile.TemporaryDirectory() as tmp:
        root = pathlib.Path(tmp)
        tar = subprocess.run(['git', '-C', str(INFRA), 'archive', pin, CODE_HEALTH], capture_output=True)
        if tar.returncode:
            return cannot(f'本地 infra 没有 {pin[:12]}')
        subprocess.run(['tar', '-x', '-C', tmp], input=tar.stdout, check=True)
        src = git(checkout, 'rev-parse', '--show-toplevel').stdout.strip()
        git(root, 'clone', '-q', '--shared', '--no-checkout', src, str(root / repo))
        git(root / repo, 'checkout', '-q', '--detach', sha)
        r = subprocess.run(['bash', str(root / CODE_HEALTH / 'scan.sh'), '--root', tmp, '--repo', repo],
                           capture_output=True, text=True)
    if r.returncode == 0:
        return []
    lines = r.stderr.splitlines()
    over = [line for line in lines if line.startswith('code-health: ') and ' increased (' in line]
    if not over:
        return cannot((lines or ['scan.sh 没有输出'])[-1])
    hits = [f'  {line}' for line in lines if line.split(':', 1)[0] in names]
    return [('refuse', 'code-health', '\n'.join(over + hits))]


def check(checkout, commit='HEAD', fetch=True):
    """[(level, requirement id, sentence)] for the commits origin/main..commit; level is refuse or warn."""
    fn = land_functions()
    out = []
    if fetch:
        git(checkout, 'fetch', '-q', 'origin', 'main')
    sha = git(checkout, 'rev-parse', commit).stdout.strip()
    repo = repo_name(checkout)
    if repo not in landing_repos():
        # Not a refusal: this check is only about landing through ready/. Origin: 2026-12-02, a dispatched Codex
        # read "会被拒 landing-repo" on a bifrost-ui agent branch as a block and stopped without committing.
        return sha, [('na', 'landing-repo', f'{repo} 不走 ready/ 合入（LANDING_REPOS 是 {", ".join(landing_repos())}），这份检查不适用：'
                      '推 main 用 scripts/release/push-main.sh；推别的分支照任务书推，不用这份检查')]
    commits = git(checkout, 'rev-list', '--reverse', f'origin/main..{sha}').stdout.split()
    if not commits:
        out.append(('refuse', 'ready-branch', f'{sha[:12]} 相对 origin/main 没有新提交'))
    names = set()
    for c in commits:
        if not fn['change_id'](git(checkout, 'log', '-1', '--format=%B', c).stdout):
            out.append(('refuse', 'trailers', f'提交 {c[:12]} 的最后一段没有 Change-Id 尾注（或尾注段里混了别的行、被空行隔开）'))
        names.update(git(checkout, 'show', '--no-renames', '--name-only', '--format=', c).stdout.split())
    hit = fn['guarded'](policy(), repo, names)
    if hit:
        out.append(('refuse', 'no-d10-paths', f'{hit} 是交易执行守卫路径（no_d10_paths），这条路不收'))
    if commits and git(checkout, 'merge-tree', '--write-tree', 'origin/main', sha, check=False).returncode:
        out.append(('refuse', 'no-overlap', '和最新 origin/main 有冲突，合入时 Gitea rebase 不过去：在最新 main 上重做'))
    if commits and repo == 'bifrost-platform':
        out.extend(code_health(checkout, repo, sha, names))
    if repo == 'bifrost-trade-infra' and any(n.startswith('agent-config/') for n in names):
        out.append(('warn', 'agent-config-auto-mode', '推 agent-config/ 时 auto mode 有时会拦：照常推 ready/，被拦就停下报给主统筹，不绕'))
    return sha, out


def main(argv):
    if not 1 <= len(argv) <= 2:
        raise SystemExit(__doc__)
    checkout = pathlib.Path(argv[0]).resolve()
    sha, found = check(checkout, argv[1] if len(argv) > 1 else 'HEAD')
    for level, rid, text in found:
        print(f'[{ {"refuse": "会被拒", "na": "不适用"}.get(level, "提醒") }] {rid}: {text}')
    if any(level == 'na' for level, _, _ in found):
        return 0
    print('[没查] ci-green-on-current-main: CI 的其余检查这里跑不了，推之前本地跑改动目录的测试（howto.py land 的 ci_red）')
    refused = any(level == 'refuse' for level, _, _ in found)
    if not refused:
        print(f'推：git -C {checkout} push origin {sha}:refs/heads/ready/<名字>')
    return 1 if refused else 0


if __name__ == '__main__':
    sys.exit(main(sys.argv[1:]))
