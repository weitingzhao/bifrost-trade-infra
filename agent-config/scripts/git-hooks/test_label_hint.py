"""label-hint.py: commit-time prompt of the labels a commit owes (commit_labels.yaml).
Origin: 2026-12-01 legislation ask m_01M8R27S, only the after-the-fact reading (label_scan.py) existed.

    python3 -m unittest agent-config/scripts/git-hooks/test_label_hint.py   (needs PyYAML)
"""
import pathlib
import subprocess
import sys
import tempfile
import unittest

HOOK = pathlib.Path(__file__).resolve().with_name('label-hint.py')


def commit_in_tmp(path, message):
    d = pathlib.Path(tempfile.mkdtemp())
    subprocess.run(['git', 'init', '-q', str(d)], check=True)
    f = d / path
    f.parent.mkdir(parents=True, exist_ok=True)
    f.write_text('x\n')
    subprocess.run(['git', '-C', str(d), 'add', path], check=True)
    (d / 'MSG').write_text(message)
    return subprocess.run([sys.executable, str(HOOK), str(d / 'MSG')], cwd=d, capture_output=True, text=True)


class LabelHint(unittest.TestCase):
    def test_referee_change_without_card_is_told(self):
        r = commit_in_tmp('scripts/landing/admission.yaml', 'change admission\n')
        self.assertEqual(r.returncode, 0)
        self.assertIn('卡', r.stderr)

    def test_label_present_is_quiet(self):  # control for test_referee_change_without_card_is_told
        r = commit_in_tmp('scripts/landing/admission.yaml', 'change admission\n\n卡：#829\n')
        self.assertEqual((r.returncode, r.stderr), (0, ''))

    def test_ordinary_change_is_quiet(self):
        r = commit_in_tmp('docs/a.md', 'docs\n')
        self.assertEqual((r.returncode, r.stderr), (0, ''))


if __name__ == '__main__':
    unittest.main()
