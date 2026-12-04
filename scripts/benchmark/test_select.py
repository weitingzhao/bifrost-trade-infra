"""select.py: the diverse deterministic question set it builds from verified
candidates, and the --quota language=count text it accepts.

Origin: 2026-12-04, scripts/benchmark/select.py had no tests (local 4090 trial, 11-station/I43).
"""
import argparse
import contextlib
import importlib.util
import io
import json
from pathlib import Path
import sys
import tempfile
import unittest

HERE = Path(__file__).parent
sys.path.insert(0, str(HERE))
# Do not shadow the standard library's select module used by subprocess.
spec = importlib.util.spec_from_file_location('benchmark_select', HERE / 'select.py')
select = importlib.util.module_from_spec(spec)
spec.loader.exec_module(select)


def candidate(repo='repo-a', fix_commit='c' * 40, language='go', status='verified',
              parent='p' * 40, test_files=(), non_test_files=(), task_text='fix it',
              fails_by=None, **extra):
    c = {'status': status, 'language': language, 'repo': repo, 'fix_commit': fix_commit,
         'parent': parent, 'test_files': list(test_files), 'non_test_files': list(non_test_files),
         'tests_to_run': [{'cwd': '.', 'argv': ['pytest', '-q']}], 'task_text': task_text}
    if fails_by is not None:
        c['fails_by'] = fails_by
    c.update(extra)
    return c


def ids(questions):
    return [q['id'] for q in questions]


class SelectTest(unittest.TestCase):
    def pool_for(self, language, extra=0):
        return [candidate(repo=f'{language}-{i}', fix_commit=f'{language}{i:037d}', language=language)
                for i in range(select.QUOTAS[language] + extra)]

    def test_default_quotas_give_the_design_counts(self):
        pool = (self.pool_for('go') + self.pool_for('python')
                + self.pool_for('ts') + self.pool_for('shell'))
        questions, missing = select.select(pool, describe=lambda c: ([], []))
        self.assertEqual(missing, {})
        self.assertEqual(len(questions), sum(select.QUOTAS.values()))
        self.assertEqual(ids(questions), [f'Q{n:02d}' for n in range(1, len(questions) + 1)])
        counts = {}
        for question in questions:
            counts[question['language']] = counts.get(question['language'], 0) + 1
        self.assertEqual(counts, select.QUOTAS)
        self.assertEqual([q['language'] for q in questions[:8]],
                         ['go'] * select.QUOTAS['go'] + ['python'] * 2)

    def test_custom_quotas(self):
        pool = (self.pool_for('go', extra=1) + self.pool_for('python', extra=1) + self.pool_for('ts'))
        questions, missing = select.select(pool, quotas={'go': 1, 'python': 2, 'ts': 0, 'shell': 0},
                                           describe=lambda c: ([], []))
        self.assertEqual(missing, {})
        self.assertEqual([q['language'] for q in questions], ['go', 'python', 'python'])
        self.assertEqual(ids(questions), ['Q01', 'Q02', 'Q03'])

    def test_short_pool_reports_missing_and_keeps_the_partial_set(self):
        pool = self.pool_for('go')[:1] + self.pool_for('python') + self.pool_for('ts')
        questions, missing = select.select(pool, quotas={'go': 2, 'python': 1, 'ts': 1, 'shell': 1},
                                           describe=lambda c: ([], []))
        self.assertEqual(missing, {'go': 1, 'shell': 1})
        self.assertEqual([q['language'] for q in questions], ['go', 'python', 'ts'])

    def test_only_verified_candidates_of_quotabled_languages(self):
        pool = [candidate(language='go', status='unverified'),
                candidate(repo='repo-r', fix_commit='r' * 40, language='rust'),
                candidate(repo='repo-b', fix_commit='d' * 40)]
        questions, missing = select.select(pool, quotas={'go': 1, 'python': 1, 'ts': 1, 'shell': 1},
                                           describe=lambda c: ([], []))
        self.assertEqual([q['repo'] for q in questions], ['repo-b'])
        self.assertEqual(missing, {'python': 1, 'ts': 1, 'shell': 1})

    def test_one_question_per_repo_and_fix_commit(self):
        pool = [candidate(repo='repo-x', fix_commit='e' * 40, language='go'),
                candidate(repo='repo-x', fix_commit='e' * 40, language='python')]
        questions, missing = select.select(pool, quotas={'go': 1, 'python': 1, 'ts': 0, 'shell': 0},
                                           describe=lambda c: ([], []))
        self.assertEqual([(q['repo'], q['language']) for q in questions], [('repo-x', 'go')])
        self.assertEqual(missing, {'python': 1})

    def test_equal_candidates_collapse_in_the_pool(self):
        pool = [candidate(repo='repo-y', fix_commit='f' * 40)] * 3
        questions, missing = select.select(pool, quotas={'go': 2, 'python': 0, 'ts': 0, 'shell': 0},
                                           describe=lambda c: ([], []))
        self.assertEqual(len(questions), 1)
        self.assertEqual(missing, {'go': 1})

    def test_diverse_picks_do_not_reuse_the_selected_files(self):
        pool = [candidate(repo='alpha', fix_commit='1' * 40, test_files=['t1'], non_test_files=['n1']),
                candidate(repo='alpha', fix_commit='2' * 40, test_files=['t1'], non_test_files=['n1']),
                candidate(repo='alpha', fix_commit='3' * 40, test_files=['t2'])]
        questions, missing = select.select(pool, quotas={'go': 3, 'python': 0, 'ts': 0, 'shell': 0},
                                           describe=lambda c: ([], []))
        self.assertEqual(missing, {})
        self.assertEqual([q['fix_commit'] for q in questions], ['1' * 40, '3' * 40, '2' * 40])

    def test_question_fields_and_fails_by(self):
        questions, _ = select.select([candidate()], quotas={'go': 1}, describe=lambda c: ([], []))
        self.assertEqual(questions, [{'id': 'Q01', 'repo': 'repo-a', 'language': 'go',
                                      'base_commit': 'p' * 40, 'fix_commit': 'c' * 40,
                                      'test_files': [], 'check_command': [{'cwd': '.', 'argv': ['pytest', '-q']}],
                                      'fails_by': 'assertion', 'task_text': 'fix it'}])
        asked, _ = select.select([candidate(fails_by='exception')], quotas={'go': 1}, describe=lambda c: ([], []))
        self.assertEqual(asked[0]['fails_by'], 'exception')

    def test_describe_adds_interface_and_siblings_only_when_nonempty(self):
        declared, beside = ['func Added() int'], [{'repo': 'bifrost-ui', 'commit': 'a' * 40}]
        with_what, _ = select.select([candidate()], quotas={'go': 1}, describe=lambda c: (declared, beside))
        self.assertEqual(with_what[0]['interface'], declared)
        self.assertEqual(with_what[0]['siblings'], beside)
        without, _ = select.select([candidate()], quotas={'go': 1}, describe=lambda c: ([], []))
        self.assertNotIn('interface', without[0])
        self.assertNotIn('siblings', without[0])


class ParseQuotaTest(unittest.TestCase):
    def test_valid_text(self):
        self.assertEqual(select.parse_quota('go=7,python=4,ts=7,shell=2'),
                         {'go': 7, 'python': 4, 'ts': 7, 'shell': 2})

    def test_zero_counts_are_valid(self):
        self.assertEqual(select.parse_quota('go=0,python=0,ts=0,shell=0'),
                         {'go': 0, 'python': 0, 'ts': 0, 'shell': 0})

    def assert_rejected(self, text):
        with self.assertRaises(argparse.ArgumentTypeError):
            select.parse_quota(text)

    def test_missing_language_is_rejected(self):
        self.assert_rejected('go=7,python=4,ts=7')

    def test_unknown_language_is_rejected(self):
        self.assert_rejected('go=7,python=4,ts=7,shell=2,rust=1')

    def test_count_not_a_number_is_rejected(self):
        self.assert_rejected('go=lots,python=4,ts=7,shell=2')

    def test_negative_count_is_rejected(self):
        self.assert_rejected('go=-1,python=4,ts=7,shell=2')

    def test_part_without_equals_is_rejected(self):
        self.assert_rejected('go,python=4,ts=7,shell=2')


class MainTest(unittest.TestCase):
    def setUp(self):
        self.tmp = tempfile.TemporaryDirectory()
        self.addCleanup(self.tmp.cleanup)
        self.root = Path(self.tmp.name)

    def run_main(self, *args):
        old, out, err = sys.argv, io.StringIO(), io.StringIO()
        sys.argv = ['select.py', *args]
        try:
            with contextlib.redirect_stdout(out), contextlib.redirect_stderr(err):
                code = select.main()
        finally:
            sys.argv = old
        return code, out.getvalue(), err.getvalue()

    def jsonl(self, candidates):
        path = self.root / 'verified.jsonl'
        path.write_text('\n'.join(json.dumps(c) for c in candidates) + '\n\n')
        return path

    def test_full_pool_writes_questions(self):
        pool = (SelectTest.pool_for(self, 'go', extra=1) + SelectTest.pool_for(self, 'python', extra=1)
                + SelectTest.pool_for(self, 'ts') + SelectTest.pool_for(self, 'shell'))
        output = self.root / 'questions.json'
        code, out, _ = self.run_main(str(self.jsonl(pool)), '--output', str(output))
        self.assertEqual(code, 0)
        self.assertEqual(json.loads(out), {'status': 'selected', 'count': sum(select.QUOTAS.values()),
                                          'output': str(output)})
        self.assertEqual(len(json.loads(output.read_text())), sum(select.QUOTAS.values()))

    def test_short_pool_reports_and_publishes_nothing(self):
        output = self.root / 'questions.json'
        code, _, err = self.run_main(str(self.jsonl([candidate()])), '--output', str(output))
        self.assertEqual(code, 1)
        self.assertEqual(json.loads(err)['status'], 'short_pool')
        self.assertFalse(output.exists())


if __name__ == '__main__':
    unittest.main()
