"""Origin: 2026-12-05, a progress question answered with paragraphs instead of the
progress page, by two lines the same day (UI chief's letter, 10-cockpit/S7).
Probe only (LAW-17 六 1).

python3 -m unittest discover -s agent-config/claude/hooks -p 'test_progress_ask_hint.py' -v
"""
import importlib.util
import io
import json
import os
import pathlib
import sys
import tempfile
import unittest

HERE = pathlib.Path(__file__).resolve().parent
spec = importlib.util.spec_from_file_location('progress_ask_hint', HERE / 'progress-ask-hint.py')
hint = importlib.util.module_from_spec(spec)
spec.loader.exec_module(hint)


class Card:
    def __init__(self):
        self.recorded = []

    def record_hint(self, kind, sid):
        self.recorded.append(kind)

    def seat_for(self, sid):
        return '11-station'


def entry(kind, text):
    if kind == 'user':
        return {'type': 'user', 'message': {'content': text}}
    if kind == 'tool':
        name, inp = text
        return {'type': 'assistant', 'message': {'content': [{'type': 'tool_use', 'name': name, 'input': inp}]}}
    return {'type': 'assistant', 'message': {'content': [{'type': 'text', 'text': text}]}}


class ProgressAskHint(unittest.TestCase):
    def run_hook(self, prompt, turns):
        card = Card()
        hint.load_card = lambda: card
        with tempfile.NamedTemporaryFile('w', suffix='.jsonl', delete=False) as f:
            for k, t in turns:
                f.write(json.dumps(entry(k, t)) + '\n')
        self.addCleanup(os.unlink, f.name)
        os.environ['CLAUDE_CODE_HOST_SESSION_ID'] = 'local_test'
        sys.stdin = io.StringIO(json.dumps({'prompt': prompt, 'transcript_path': f.name}))
        out = io.StringIO()
        saved, sys.stdout = sys.stdout, out
        try:
            hint.main()
        finally:
            sys.stdout, sys.stdin = saved, sys.__stdin__
        return out.getvalue(), card.recorded

    def test_owner_question_of_12_05_is_counted(self):
        out, rec = self.run_hook('怎么样？有什么进展没？', [])
        self.assertEqual(out, '')
        self.assertEqual(rec, ['progress-asked'])

    # 2026-12-10: the share of progress replies with no page read 92%; of the prompts counted most were letters and summaries.
    def test_a_long_text_that_says_the_word_is_no_question(self):
        long = '各线进度怎么样，见下。' + '字' * hint.PROGRESS_MAX
        self.assertEqual(self.run_hook(long, []), ('', []))
        self.assertEqual(self.run_hook('好的', [('user', long), ('assistant', '收到')])[1], [])
        self.assertEqual(self.run_hook('好的', [('user', long[:hint.PROGRESS_MAX]), ('assistant', '收到')])[1], ['progress-reply-no-brief'])

    # 2026-12-11: the host's reminder rides before what was typed, in the hook's own prompt too (sdk-audit).
    def test_a_question_after_a_long_reminder_is_counted(self):
        reminder = '<system-reminder>\n' + '注' * hint.PROGRESS_MAX + '\n</system-reminder>\n'
        self.assertEqual(self.run_hook(reminder + '怎么样了？', []), ('', ['progress-asked']))
        self.assertEqual(self.run_hook(reminder, []), ('', []))

    # 2026-12-05: a bare 「怎么样了？」 asked of the station line got no hint (the pattern wanted
    # 现在/目前/最近 before it), so the station-hints block counted 0 for a real progress question.
    def test_bare_how_is_it_going_is_counted(self):
        for q in ('怎么样了？', '怎么样了', '怎么样？'):
            out, rec = self.run_hook(q, [])
            self.assertEqual(out, '', q)
            self.assertEqual(rec, ['progress-asked'], q)

    # control for test_bare_how_is_it_going_is_counted: 怎么样 about a design inside a longer question is not progress.
    def test_control_how_about_a_design_gets_nothing(self):
        out, rec = self.run_hook('这个设计怎么样，要不要拆成两个文件？', [])
        self.assertEqual(out, '')
        self.assertEqual(rec, [])

    def test_control_a_question_about_a_change_gets_nothing(self):
        out, rec = self.run_hook('这样改 preflight 的规则行不行？', [])
        self.assertEqual(out, '')
        self.assertEqual(rec, [])

    def test_previous_progress_answer_without_brief_is_counted(self):
        _, rec = self.run_hook('好的', [('user', '有什么进展没？'), ('assistant', '做了九件事……')])
        self.assertEqual(rec, ['progress-reply-no-brief'])

    def test_control_previous_progress_answer_with_brief(self):
        _, rec = self.run_hook('好的', [('user', '计划呢'),
                                        ('assistant', '页面在右侧：https://ops.bifrost.lan/#brief?b=line-plan&line=11-station')])
        self.assertEqual(rec, ['progress-reply-brief'])

    def test_previous_non_progress_turn_is_not_measured(self):
        _, rec = self.run_hook('好的', [('user', '把这个文件改一下'), ('assistant', '改好了')])
        self.assertEqual(rec, [])

    def test_turn_that_loaded_the_skill_and_opened_the_page(self):
        _, rec = self.run_hook('好的', [('user', '到哪了'), ('tool', ('Skill', {'skill': 'progress-blocks'})),
                                        ('tool', ('mcp__Claude_Browser__navigate', {'url': 'https://ops.bifrost.lan/#brief?b=line-plan&line=x'})),
                                        ('assistant', '右边打开了。')])
        self.assertEqual(rec, ['progress-reply-brief', 'progress-reply-skill', 'progress-read-block-first'])

    # A host that has written the prompt being submitted before the hook runs must not make it the turn before.
    def test_prompt_being_submitted_is_not_the_turn_before(self):
        _, rec = self.run_hook('计划呢', [('user', '有什么进展没？'), ('assistant', '页面：https://ops.bifrost.lan/#brief?b=line-plan&line=x'), ('user', '计划呢')])
        self.assertEqual(rec, ['progress-reply-brief', 'progress-asked'])

    def test_reminder_in_the_prompt_is_not_the_question(self):
        _, rec = self.run_hook('好的', [('user', '<system-reminder>现在怎么样了</system-reminder>把这个文件改一下'), ('assistant', '改好了')])
        self.assertEqual(rec, [])


    # 2026-12-08, ledger sdk-widget-shell/I4 (Brief spec 1a, used): what a progress turn reached for first.
    def test_turn_that_read_a_block_before_scanning(self):
        _, rec = self.run_hook('好的', [('user', '计划呢'), ('tool', ('mcp__bifrost-platform__get_brief', {'b': 'line-plan'})),
                                        ('tool', ('Grep', {'pattern': 'x'})), ('assistant', '页面：https://ops.bifrost.lan/#brief?b=line-plan')])
        self.assertEqual(rec, ['progress-reply-brief', 'progress-read-block-first'])

    def test_turn_that_scanned_before_reading_a_block(self):
        _, rec = self.run_hook('好的', [('user', '有什么进展没？'), ('tool', ('Bash', {'command': 'git -C bifrost-platform log --oneline -5'})),
                                        ('tool', ('mcp__Claude_Browser__navigate', {'url': 'https://ops.bifrost.lan/#brief?b=line-plan'})),
                                        ('assistant', '右边打开了。')])
        self.assertEqual(rec, ['progress-reply-brief', 'progress-read-scan-first'])

    # control: a tool call that is neither (writing a ledger entry) records nothing of what came first.
    def test_control_a_turn_that_reads_neither(self):
        _, rec = self.run_hook('好的', [('user', '到哪了'), ('tool', ('Bash', {'command': 'ls'})), ('assistant', '做了九件事……')])
        self.assertEqual(rec, ['progress-reply-no-brief'])

    # 2026-12-09, m_01M9DXP87N52FRWJDPMV6GH8MG: how often CI is asked about, and whether a page answered, was only in
    # transcripts. Counted, with no line added.
    def test_a_question_about_ci_is_counted_and_gets_no_line(self):
        for q in ('昨天 CI 怎么样？', '这周 CI 有什么特别的问题？', '这周成功率的趋势怎么样？', 'CI 怎么样啊？'):
            out, rec = self.run_hook(q, [])
            self.assertEqual(out, '', q)
            self.assertEqual(rec, ['ci-asked'], q)

    # control: CI named in a request, a long text that mentions the question, and CI inside another word.
    def test_control_ci_named_but_not_asked_about(self):
        for q in ('算力线也需要和Station, CI/CD 一样的Summarize的页面', 'CI 怎么样' + '，这里是一段很长的说明' * 10, 'SPECIAL 怎么样的写法'):
            _, rec = self.run_hook(q, [])
            self.assertEqual(rec, [], q)

    def test_the_answer_about_ci_with_and_without_a_page(self):
        _, rec = self.run_hook('好的', [('user', '昨天 CI 怎么样？'), ('assistant', '右边：https://ops.bifrost.lan/#brief?preset=ci')])
        self.assertEqual(rec, ['ci-reply-brief'])
        _, rec = self.run_hook('好的', [('user', '昨天 CI 怎么样？'), ('assistant', '跑了 212 次，成功 89%')])
        self.assertEqual(rec, ['ci-reply-no-brief'])

    def test_a_question_that_is_both_is_counted_as_both(self):
        out, rec = self.run_hook('CI 现在怎么样了？', [])
        self.assertEqual(out, '')
        self.assertEqual(rec, ['ci-asked', 'progress-asked'])


if __name__ == '__main__':
    unittest.main()
