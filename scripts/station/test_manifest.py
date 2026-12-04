"""2026-12-04, UI line's letter (services: has a new service reached the running lines): there was no list of
main's hooks and skills to compare a session's heartbeat with; the digest must equal the heartbeat's."""
import importlib.util
import json
import pathlib
import subprocess
import unittest

spec = importlib.util.spec_from_file_location('manifest', pathlib.Path(__file__).with_name('manifest.py'))
m = importlib.util.module_from_spec(spec)
spec.loader.exec_module(m)
HB = pathlib.Path(__file__).resolve().parents[2] / 'agent-config/scripts/thread-heartbeat.js'


class Manifest(unittest.TestCase):
    def test_names_are_cleaned_like_the_heartbeat(self):
        s = {'hooks': {'Stop': [{'hooks': [{'command': 'python3 "$X/.claude/hooks/Doorbell-Guard.py"'}, {'command': 'echo none'}]}],
                       'PreToolUse': [{'hooks': [{'command': 'node "$X/scripts/agent-guard/preflight.js"'}]}]},
             'permissions': {'allow': ['Bash(node x.js)']}}
        self.assertEqual(m.hook_names(s), ['doorbell-guard', 'preflight'])
        root = 'agent-config/claude/skills/'
        files = [root + 'Phase-Execution/SKILL.md', root + 'x/notes.md', root + 'y/sub/SKILL.md']
        self.assertEqual(m.skill_names(files, root), ['phase-execution'])

    def test_digest_matches_the_heartbeat(self):
        code = ("const c=require('node:crypto');process.stdout.write(c.createHash('sha256')"
                ".update(JSON.stringify([['a','b'],['s']])).digest('hex').slice(0,16))")
        js = subprocess.run(['node', '-e', code], capture_output=True, text=True, check=True).stdout
        self.assertEqual(m.digest(['a', 'b'], ['s']), js)
        self.assertTrue(HB.exists())

    def test_reads_this_repository_head(self):
        out = m.manifest('HEAD')
        self.assertIn('phase-execution', out['claude']['skills'])
        self.assertIn('preflight', out['claude']['hooks'])
        self.assertEqual(len(out['claude']['digest']), 16)
        json.dumps(out)

    # 2026-12-04, the compute line (standing in for lineage) asked for when each item reached main, to measure how
    # long a new service takes to reach the lines.
    def test_since_dates_every_item(self):
        out = m.manifest('HEAD', since=True)
        since = out['claude']['since']
        self.assertEqual(set(since['skills']), set(out['claude']['skills']))
        self.assertEqual(set(since['hooks']), set(out['claude']['hooks']))
        self.assertTrue(all(v and v[:2] == '20' for v in list(since['skills'].values()) + list(since['hooks'].values())))
        self.assertIn('codex-pretooluse', out['codex']['since']['hooks'])
        # 2026-12-04: Codex gets the same skills through sync-skills.py, so its expected list is Claude's.
        self.assertEqual(out['codex']['skills'], out['claude']['skills'])


if __name__ == '__main__':
    unittest.main()
