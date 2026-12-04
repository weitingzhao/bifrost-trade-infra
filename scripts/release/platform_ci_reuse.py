"""Select an original green platform run; API failures deliberately mean fresh CI."""
import json
import os
import re
import ssl
import urllib.request
from datetime import datetime
from pathlib import Path

FIELDS = ('api-scope', 'api-packages', 'api-store-run', 'api-scope-why', 'failed-tests')


def values(rows):
    result = {}
    for row in rows:
        if row['name'] in result or not isinstance(row['value'], str):
            raise ValueError('ambiguous values')
        result[row['name']] = row['value']
    return result


def stamp(run):
    value = datetime.fromisoformat(run['metadata']['creationTimestamp'].replace('Z', '+00:00'))
    if value.tzinfo is None:
        raise ValueError('missing timezone')
    return value


def claims_reuse(results):
    # TD-533: a run claims a reuse only with a tested-by naming a run; every run
    # writes tested-by, empty when it tested fresh (Tekton needs the result).
    return results.get('tested-by', '').strip() != ''


def same_increment(current):
    # 2026-11-21 (CI line, under LAW-5; replaces 决定 2026-11-16 that an incremental run is
    # never reused): a run of the same platform tree, ui commit and infra commit stands on
    # an incremental original, unless it asks for the whole suite. The push to main after a
    # landing is such a run: 58 of them ran every test again on 2026-11-20 and found 0
    # failures. The full pass PROD is released on (ci_gate --require-full, the ledger's
    # strict reading) comes from the daily full CI, which sends api-scope-request=full and
    # so never reuses an increment; STG rests on the incremental chain (evidenceread
    # maxVerdictChain). Revert: return False here.
    # Only a run Gitea's push started (bifrost.io/trigger=gitea-webhook) stands on an
    # increment: a run someone starts by hand (the platform's start_pipeline_run, which
    # cannot send api-scope-request) is how a commit gets its full pass before the daily
    # one, to go to PROD the same day (2026-11-21: a manual run of ac07e84b reused
    # ci-platform-l7948 in 22 s and gave PROD nothing).
    try:
        labels = current.get('metadata', {}).get('labels') or {}
        if labels.get('bifrost.io/trigger') != 'gitea-webhook':
            return False
        # TD-587 (2026-11-22, CI line): a ready/ push (trigger platform-ci-ready) is
        # judged against main's head as it is now, and the landing counts the run only
        # while its base-commit is that head (pipeline-land.yaml). An original's
        # increment names the base main had then; once main moved, a reused result could
        # never land, and a push of the same tree again reused it again (land-fl8dp,
        # land-l2nzp, land-c87zn). A ready push runs its own increment (about 1-2
        # minutes); the push to main still stands on the landing's run.
        if labels.get('triggers.tekton.dev/trigger') == 'platform-ci-ready':
            return False
        params = values(current.get('spec', {}).get('params', []))
    except (TypeError, ValueError, AttributeError):
        return False
    return params.get('api-scope-request', '') != 'full'


def judged_on_old_main(current, results):
    # 2026-12-04 (land-48vfh, land-b4rm5): a ready/ push reused ci-platform-7dp9x, a
    # console-scope run that named main 477eadefe as its base; main had moved, the landing
    # counted the run stale, and a push of the same commit again reused it again. Any
    # original naming a base commit was judged against main as it was then, whatever its
    # scope, so a ready push runs fresh rather than inherit that base. A whole-suite run
    # with no base ('none' or absent) still counts on any main and is still reused.
    try:
        labels = current.get('metadata', {}).get('labels') or {}
    except AttributeError:
        return True
    if labels.get('triggers.tekton.dev/trigger') != 'platform-ci-ready':
        return False
    return re.fullmatch(r'[0-9a-f]{40}', results.get('base-commit', '')) is not None


def select(runs, current, identities, repo, base):
    matches = []
    for run in runs:
        try:
            results = values(run.get('status', {}).get('results', []))
            params = values(run['spec'].get('params', []))
            conditions = run.get('status', {}).get('conditions', [])
            if (run['spec'].get('pipelineRef', {}).get('name') != 'bifrost-ci-platform'
                    or [c['status'] for c in conditions if c['type'] == 'Succeeded'] != ['True']
                    or claims_reuse(results) or stamp(run) >= stamp(current)
                    or params.get('repo-url') != repo
                    or any(results.get(k) != v for k, v in identities.items())
                    or results.get('api-scope') not in ('full', 'console', 'incremental')
                    or any(k not in results for k in FIELDS)
                    or (results['api-scope'] == 'incremental' and not same_increment(current))
                    or judged_on_old_main(current, results)):
                continue
            matches.append(run)
        except (KeyError, TypeError, ValueError):
            continue
    return max(matches, key=lambda r: (stamp(r), r['metadata']['name'])) if matches else None


def lookup(read, current_name, identities, repo, base):
    try:
        current = read('/' + current_name)
        listing = read('?labelSelector=tekton.dev%2Fpipeline%3Dbifrost-ci-platform')
        if listing.get('metadata', {}).get('continue'):
            return None
        return select(listing['items'], current, identities, repo, base)
    except Exception:
        return None


def main():
    root = Path('/tekton/results')
    token = Path('/var/run/secrets/kubernetes.io/serviceaccount/token')

    def read(suffix):
        url = 'https://kubernetes.default.svc/apis/tekton.dev/v1/namespaces/cicd/pipelineruns' + suffix
        req = urllib.request.Request(url, headers={'Authorization': 'Bearer ' + token.read_text().strip()})
        ctx = ssl.create_default_context(cafile='/var/run/secrets/kubernetes.io/serviceaccount/ca.crt')
        with urllib.request.urlopen(req, context=ctx, timeout=15) as response:
            return json.load(response)

    hit = lookup(read, os.environ['RUN'], {k: os.environ[v] for k, v in
                 [('platform-tree', 'TREE'), ('ui-commit', 'UI'), ('infra-commit', 'INFRA')]},
                 os.environ['REPO'], os.environ['BASE'])
    (root / 'reuse').write_text('yes' if hit else 'no')
    (root / 'tested-by').write_text(hit['metadata']['name'] if hit else '')
    if hit:
        results = values(hit['status']['results'])
        shared = Path(os.environ['RESULTS_DIR'])
        shared.mkdir(parents=True, exist_ok=True)
        for name in FIELDS:
            (shared / name).write_text(results[name])
        # Not in FIELDS: a run from before 2026-11-15 has none and is still an original.
        (shared / 'base-commit').write_text(results.get('base-commit') or 'none')


if __name__ == '__main__':
    main()
