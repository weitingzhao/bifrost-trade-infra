"""Tests for check_skills.py: the skill standard S1-S7 (agent-config/claude/skills/README.md)."""
import pathlib
import subprocess
import sys
import tempfile
import unittest

sys.path.insert(0, str(pathlib.Path(__file__).resolve().parent))
import check_skills as cs  # noqa: E402

GOOD = '''---
name: demo-skill
description: >-
  演示：怎么写一个 skill。
  Use when writing a skill, or 「怎么写 skill」. 版本 v2 12-07
---

# 演示

版本 v2 12-07。简介末尾的记号和这里不同，就重新调一次这个 Skill。

## 第三步：需要他吗
'''


def root_with(skills, claude_md=''):
    d = pathlib.Path(tempfile.mkdtemp())
    for name, text in skills.items():
        (d / '.claude/skills' / name).mkdir(parents=True)
        (d / '.claude/skills' / name / 'SKILL.md').write_text(text, encoding='utf-8')
    (d / 'CLAUDE.md').write_text(claude_md, encoding='utf-8')
    return d


TABLE = '| 话题 | skill |\n|---|---|\n| 演示 | `demo-skill` |\n'


class SkillTest(unittest.TestCase):
    def test_good_skill_passes(self):
        self.assertEqual(cs.skill_problems('demo-skill', GOOD), [])

    def test_name_must_match_folder(self):
        self.assertTrue(any(p.startswith('S1') for p in cs.skill_problems('other', GOOD)))

    def test_trigger_clause_and_length(self):
        no_trigger = GOOD.replace('Use when writing a skill, or', '写 skill 时')
        self.assertTrue(any(p.startswith('S2') and 'trigger' in p for p in cs.skill_problems('demo-skill', no_trigger)))
        long = GOOD.replace('演示：怎么写一个 skill。', '长' * 1100)
        self.assertTrue(any(p.startswith('S2') and 'over 1024' in p for p in cs.skill_problems('demo-skill', long)))

    def test_version_both_places_and_equal(self):
        no_body = GOOD.replace('版本 v2 12-07。简介', '简介')
        self.assertTrue(any('body has no line' in p for p in cs.skill_problems('demo-skill', no_body)))
        differ = GOOD.replace('版本 v2 12-07。', '版本 v1 12-06。')
        self.assertTrue(any('description says v2 12-07, body says v1 12-06' in p for p in cs.skill_problems('demo-skill', differ)))

    def test_a_skill_an_install_writes_carries_no_version_mark(self):
        # 2026-12-11, m_01M9JFG5B5: bifrost-widgets is bifrost-sdk's, word for word, and is written again as it changes.
        made = GOOD.replace('demo-skill', 'bifrost-widgets').replace(' 版本 v2 12-07\n---', '\n---').replace('版本 v2 12-07。简介', '简介')
        self.assertEqual(cs.skill_problems('bifrost-widgets', made), [])
        self.assertTrue(any(p.startswith('S2') for p in cs.skill_problems('bifrost-widgets', made.replace('Use when', 'For'))))

    def test_retired_name_reported_except_in_change_note(self):
        text = GOOD + '\n见 `trade-iv-radar`。\nv2：12-07 并入了 batch-execution。\n'
        root = root_with({'demo-skill': text}, TABLE)
        _, out = cs.problems(root, with_git=False)
        self.assertEqual([p for p in out if p.startswith('S5')], ['S5 demo-skill:14 names retired skill trade-iv-radar (infra f83c75d5)'])

    def test_section_reference_must_name_a_heading(self):
        other = GOOD.replace('demo-skill', 'other-skill') + '\n见 `demo-skill`「第三步」；`demo-skill`「五、对 Owner」。\n'
        root = root_with({'demo-skill': GOOD, 'other-skill': other}, TABLE + '| x | `other-skill` |\n')
        _, out = cs.problems(root, with_git=False)
        self.assertEqual([p for p in out if p.startswith('S4')],
                         ['S4 other-skill:14 points at demo-skill「五、对 Owner」, which has no such heading'])

    def test_topic_table_both_ways(self):
        root = root_with({'demo-skill': GOOD}, '| 话题 | skill |\n| 别的 | `gone-skill` |\n')
        _, out = cs.problems(root, with_git=False)
        self.assertIn('S6 topic table in CLAUDE.md does not list skill demo-skill', out)
        self.assertIn('S6 topic table lists gone-skill, which has no .claude/skills/gone-skill/SKILL.md', out)

    def test_last_change_must_raise_version(self):
        root = root_with({'demo-skill': GOOD}, TABLE)
        env = ['-c', 'user.name=t', '-c', 'user.email=t@t.invalid']
        run = lambda *a: subprocess.run(['git', '-C', str(root), *env, *a], check=True, capture_output=True)
        run('init', '-q')
        run('add', '.')
        run('commit', '-qm', 'add')
        self.assertEqual(cs.bump_problems(root / '.claude/skills'), [])
        f = root / '.claude/skills/demo-skill/SKILL.md'
        f.write_text(GOOD + '\n新的一句。\n', encoding='utf-8')
        run('commit', '-qam', 'edit, no bump')
        self.assertTrue(cs.bump_problems(root / '.claude/skills')[0].startswith('S3 demo-skill: last change'))
        f.write_text(GOOD.replace('v2 12-07', 'v3 12-08') + '\n新的一句。\n', encoding='utf-8')
        run('commit', '-qam', 'bump')
        self.assertEqual(cs.bump_problems(root / '.claude/skills'), [])
        gen = root / '.claude/skills/demo-skill/catalog.md'
        gen.write_text('<!-- generated: x -->\none\n', encoding='utf-8')
        run('add', '.')
        run('commit', '-qm', 'regenerate')
        self.assertEqual(cs.bump_problems(root / '.claude/skills'), [])

    def test_catalog_must_match_the_block_registry(self):
        root = root_with({'demo-skill': GOOD}, TABLE)
        plat = root / 'bifrost-platform'
        (plat / 'console').mkdir(parents=True)
        (plat / 'scripts/ui-blocks').mkdir(parents=True)
        (plat / 'console/ui-blocks.json').write_text('{"blocks": ["a"]}', encoding='utf-8')
        # A stand-in generator: a stamp line, then the registry as written.
        (plat / 'scripts/ui-blocks/gen_catalog.py').write_text(
            'import sys\na = sys.argv\nsrc, out = a[a.index("--from") + 1], a[a.index("--out") + 1]\n'
            'open(out, "w").write("<!-- stamp -->\\n" + open(src).read())\n', encoding='utf-8')
        env = ['-c', 'user.name=t', '-c', 'user.email=t@t.invalid']
        run = lambda *a: subprocess.run(['git', '-C', str(plat), *env, *a], check=True, capture_output=True)
        run('init', '-q')
        run('add', '.')
        run('commit', '-qm', 'registry')
        run('update-ref', 'refs/remotes/origin/main', 'HEAD')
        skills = root / '.claude/skills'
        (skills / 'progress-blocks').mkdir()
        cat = skills / 'progress-blocks/catalog.md'
        cat.write_text('<!-- old stamp -->\n{"blocks": ["a"]}', encoding='utf-8')
        self.assertEqual(cs.catalog_problems(root, skills), [])
        cat.write_text('<!-- old stamp -->\n{"blocks": []}', encoding='utf-8')
        self.assertTrue(cs.catalog_problems(root, skills)[0].startswith('S8 progress-blocks/catalog.md differs'))


if __name__ == '__main__':
    unittest.main()
