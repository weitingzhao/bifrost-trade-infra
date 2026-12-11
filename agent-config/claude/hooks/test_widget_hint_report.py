"""Origin: 2026-12-11, m_01M9JFG5B5: what the hook of bifrost-widgets points to is counted (H8), and not what was asked.

python3 -m unittest discover -s agent-config/claude/hooks -p 'test_widget_hint_report.py' -v
"""
import importlib.util
import os
import pathlib
import unittest
from unittest import mock

HERE = pathlib.Path(__file__).resolve().parent
spec = importlib.util.spec_from_file_location('widget_hint_report', HERE / 'widget-hint-report.py')
report = importlib.util.module_from_spec(spec)
spec.loader.exec_module(report)


class WidgetHintReport(unittest.TestCase):
    def run_with(self, ids, sid='local_test'):
        card = mock.Mock()
        with mock.patch.object(report, 'load_card', lambda: card), mock.patch.dict(os.environ, {'CLAUDE_CODE_HOST_SESSION_ID': sid}):
            report.main(ids)
        return [c.args for c in card.record_hint.call_args_list]

    def test_one_a_widget(self):
        self.assertEqual(self.run_with(['ci-issues', 'ui.queue']), [('widget-hint-ci-issues', 'local_test'), ('widget-hint-ui-queue', 'local_test')])

    def test_control_what_is_no_id_and_no_session_is_not_counted(self):
        self.assertEqual(self.run_with(['怎么样', 'A b', 'x' * 60, '-x;rm']), [('widget-hint--x;rm', 'local_test')][:0])
        self.assertEqual(self.run_with(['ci-issues'], sid=''), [])

    def test_five_at_most(self):
        self.assertEqual(len(self.run_with([f'w{i}' for i in range(9)])), 5)


if __name__ == '__main__':
    unittest.main()
