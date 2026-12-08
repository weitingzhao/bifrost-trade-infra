"""MCP tool hint contract: real commits in a temporary bifrost-platform repo, no host credentials.

Origin: SDK capability alignment §二 (SDK · Skill & 钩子, 2026-12-08): a new or
renamed MCP tool with no domain claim or a name the naming rules mark is
recorded, never refused (LAW-17 六 1).
"""
import json
import os
import pathlib
import subprocess
import sys
import tempfile
import unittest

HOOK = pathlib.Path(__file__).resolve().parent / 'mcp-tool-hint.py'


def tools(names, findings=()):
    return {'servers': [{'name': 'bifrost-platform', 'tools': list(names)}], 'tools': {},
            'naming': {'findings': [{'probe': p, 'tool': t} for t, p in findings]}}


def ownership(names):
    return {'domains': [{'id': 'plan', 'contracts': {'commands': [{'kind': 'mcp_tool', 'name': n} for n in names]}}]}


class McpToolHint(unittest.TestCase):
    def repo(self, remote='git@github.com:x/bifrost-platform.git'):
        d = tempfile.mkdtemp()
        run = lambda *a: subprocess.run(['git', *a], cwd=d, check=True, capture_output=True)
        run('init', '-q')
        run('config', 'user.email', 't@t')
        run('config', 'user.name', 't')
        run('remote', 'add', 'origin', remote)
        self.write(d, 'api/internal/mcp/tools.json', tools(['get_plan', 'list_tasks']))
        self.write(d, 'config/domain-ownership.json', ownership(['get_plan', 'list_tasks']))
        run('add', '.')
        run('commit', '-q', '-m', 'base')
        return d, run

    def write(self, d, rel, doc):
        p = pathlib.Path(d, rel)
        p.parent.mkdir(parents=True, exist_ok=True)
        p.write_text(json.dumps(doc))

    def hint(self, d):
        env = {k: v for k, v in os.environ.items() if k != 'CLAUDE_CODE_HOST_SESSION_ID'}
        r = subprocess.run([sys.executable, str(HOOK)], cwd=d, capture_output=True, text=True, env=env)
        self.assertEqual(r.returncode, 0)
        return [l for l in r.stderr.splitlines() if l.startswith('MCP 工具提示')]

    def test_new_unclaimed_and_marked_tool_is_named(self):
        d, run = self.repo()
        self.write(d, 'api/internal/mcp/tools.json',
                   tools(['get_plan', 'list_tasks', 'fetch_things'], [('fetch_things', 'verb')]))
        run('add', '.')
        out = self.hint(d)
        self.assertEqual(len(out), 2)
        self.assertIn('fetch_things 没有领域认领', out[0])
        self.assertIn('fetch_things（verb）', out[1])

    def test_claimed_conforming_tool_is_quiet(self):
        d, run = self.repo()
        self.write(d, 'api/internal/mcp/tools.json', tools(['get_plan', 'list_tasks', 'get_goal']))
        self.write(d, 'config/domain-ownership.json', ownership(['get_plan', 'list_tasks', 'get_goal']))
        run('add', '.')
        self.assertEqual(self.hint(d), [])

    def test_a_command_of_another_kind_is_no_claim(self):
        d, run = self.repo()
        self.write(d, 'api/internal/mcp/tools.json', tools(['get_plan', 'list_tasks', 'get_goal']))
        doc = ownership(['get_plan', 'list_tasks'])
        doc['domains'][0]['contracts']['commands'].append({'kind': 'action', 'name': 'get_goal'})
        self.write(d, 'config/domain-ownership.json', doc)
        run('add', '.')
        out = self.hint(d)
        self.assertEqual(len(out), 1)
        self.assertIn('get_goal 没有领域认领', out[0])

    def test_rename_names_the_old_tool(self):
        d, run = self.repo()
        self.write(d, 'api/internal/mcp/tools.json', tools(['get_plan', 'list_task_rows']))
        run('add', '.')
        out = self.hint(d)
        self.assertEqual(len(out), 1)
        self.assertIn('list_task_rows', out[0])
        self.assertIn('去掉了 list_tasks', out[0])

    def test_other_repo_and_untouched_tools_are_quiet(self):
        d, run = self.repo(remote='git@github.com:x/bifrost-trade-infra.git')
        self.write(d, 'api/internal/mcp/tools.json', tools(['get_plan', 'list_tasks', 'fetch_things']))
        run('add', '.')
        self.assertEqual(self.hint(d), [])
        d, run = self.repo()
        pathlib.Path(d, 'README').write_text('x')
        run('add', '.')
        self.assertEqual(self.hint(d), [])

    def test_malformed_staged_copy_is_silent(self):
        d, run = self.repo()
        pathlib.Path(d, 'api/internal/mcp/tools.json').write_text('{not json')
        run('add', '.')
        self.assertEqual(self.hint(d), [])


if __name__ == '__main__':
    unittest.main()
