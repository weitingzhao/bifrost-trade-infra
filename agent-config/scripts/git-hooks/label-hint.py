#!/usr/bin/env python3
# not-a-wall: 提交时提示欠哪几个标签，只打印，退出码永远是 0
# lands: LAW-2.1 kind: prompt
# lands: LAW-2.2 kind: prompt
# lands: LAW-2.5 kind: prompt
# lands: LAW-2.7 kind: prompt
# lands: LAW-17.5 kind: prompt
"""Tell the committer which commit labels this commit owes (commit_labels.yaml), at commit time.

The judgement is label_scan.py's own (triggered, check_commit) on the staged diff and the
message being written, so the prompt and the reading never disagree. The rule file and
label_scan.py live in bifrost-trade-infra/scripts/laws/, two levels above this hooks
directory's agent-config. Without PyYAML, or without those files, it prints nothing.
"""
import os
import pathlib
import subprocess
import sys

def main(msg_file):
    laws = pathlib.Path(__file__).resolve().parents[3] / 'scripts' / 'laws'
    if not (laws / 'label_scan.py').is_file():
        return
    sys.path.insert(0, str(laws))
    try:
        import label_scan  # needs PyYAML
    except Exception:
        return
    message = pathlib.Path(msg_file).read_text(errors='replace')
    patch = subprocess.run(['git', 'diff', '--cached', '-U0', '--no-color'],
                           capture_output=True, text=True).stdout
    owed = label_scan.check_commit(label_scan.load_rule(), 'staged', message, label_scan.parse_patch(patch))
    for r in owed:
        if not r['missing']:  # since rule v4 a referee change with its card is kept as a record, not owed
            continue
        print(f"提交说明还欠：{'、'.join(r['missing'])}（{r['trigger']}，{' '.join(r['clauses'])}；"
              f"写法见 scripts/laws/commit_labels.yaml）", file=sys.stderr)

if __name__ == '__main__':
    try:
        if len(sys.argv) > 1 and not os.environ.get('BIFROST_NO_LABEL_HINT'):
            main(sys.argv[1])
    except Exception:
        pass
    sys.exit(0)
